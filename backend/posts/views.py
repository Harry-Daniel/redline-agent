import logging

import requests

from publishing.errors import PublishBlocked
from publishing.service import attempt_publish
from django.db import IntegrityError, transaction
from rest_framework import viewsets,status
from rest_framework.decorators import action
from rest_framework.response import Response
from .models import Post
from .post_urls import normalize_post_url
from .serializers import (
    AgentRequestSerializer,
    GoalRequestSerializer,
    PostSerializer,
    TweakRequestSerializer,
)
from .checks import parse_constraints
from .editing import EditBlocked, ensure_editable, save_edit
from .goal import run_goal
from .ai import tweak_post
from .agent import run_agent, is_dry_run

logger = logging.getLogger(__name__)


def post_url_taken(url, exclude_pk):
    """True if another post already holds this (normalized) URL."""
    return Post.objects.filter(post_url=url).exclude(pk=exclude_pk).exists()


DUPLICATE_URL_ERROR = "Another post is already linked to this LinkedIn URL."


class PostViewSet(viewsets.ModelViewSet):
    queryset = Post.objects.all().order_by("-created_at")
    serializer_class = PostSerializer

    @action(detail=False, methods=["post"])
    def tweak(self, request):
        request_serializer = TweakRequestSerializer(data=request.data)
        request_serializer.is_valid(raise_exception=True)
        data = request_serializer.validated_data

        post_id = data.get("id")

        if post_id:
            post = self.get_queryset().filter(pk=post_id).first()
            if post is None:
                return Response({"error": "Post not found"}, status=status.HTTP_404_NOT_FOUND)
        else:
            post = Post.objects.create(
                original_text=data["original_text"],
                target_platforms=data.get("target_platforms", []),
            )

        try:
            ensure_editable(post)  # don't make the user wait for an edit we'd refuse
            save_edit(post, tweak_post(post.current_text, data["instruction"]))
        except EditBlocked as e:
            return Response({"error": f"Not edited: {e}."}, status=409)

        return Response(self.get_serializer(post).data)

    def perform_update(self, serializer):
        # PUT/PATCH: save onto a freshly locked row, so an old status can't be
        # written back over one a publish has just set.
        with transaction.atomic():
            serializer.instance = Post.objects.select_for_update().get(
                pk=serializer.instance.pk
            )
            serializer.save()


    @action(detail=True, methods=["post"])
    def publish(self, request, pk=None):
        post = self.get_object()
        platform = request.data.get("platform")

        try:
            outcome, detail = attempt_publish(post, platform)
        except ValueError:
            return Response({"error": f"Unsupported platform: {platform}"}, status=400)
        except PublishBlocked as e:
            return Response({"error": f"Not sent: {e}."}, status=409)

        if outcome == "posted":
            return Response(self.get_serializer(post).data)
        if outcome == "unconfirmed":
            data = dict(self.get_serializer(post).data)
            data["detail"] = detail
            return Response(data, status=202)
        return Response({"error": detail}, status=502)

    @action(detail=True, methods=["post"])
    def resolve(self, request, pk=None):
        """The human reports what they saw on LinkedIn.

        Body: {"result": "posted" | "not_posted", "url": str, "confirm": bool}.
        - "posted" works from any status except "posted" and needs the post's
          LinkedIn URL as evidence (stored normalized, confirmation="manual").
        - "not_posted" settles an "unconfirmed" or "publishing" attempt as
          "failed", which allows another publish. It needs "confirm": true and
          is logged; any url is ignored.
        A post that is already "posted" can't be resolved again (409).
        """
        post = self.get_object()
        result = request.data.get("result")
        if result not in ("posted", "not_posted"):
            return Response(
                {"error": "result must be 'posted' or 'not_posted'."}, status=400
            )

        with transaction.atomic():
            # Lock the row so a concurrent publish/resolve sees a settled status.
            post = Post.objects.select_for_update().get(pk=post.pk)
            if post.status == "posted":
                return Response(
                    {"error": "Nothing to resolve: this post is already posted."},
                    status=409,
                )

            if result == "not_posted":
                if post.status not in ("unconfirmed", "publishing"):
                    return Response(
                        {"error": f"Nothing to resolve: post status is '{post.status}'."},
                        status=409,
                    )
                if request.data.get("confirm") is not True:
                    return Response(
                        {
                            "error": "Check LinkedIn first, then send \"confirm\": true. "
                            "Marking this as not posted allows it to be published again."
                        },
                        status=400,
                    )
                # WARNING, so it shows on the console with Django's default logging.
                logger.warning(
                    "Post %s marked NOT POSTED by the user (was %s); it can be published again.",
                    post.pk,
                    post.status,
                )
                post.status = "failed"
                post.save(update_fields=["status", "updated_at"])
                return Response(self.get_serializer(post).data)

            try:
                url = normalize_post_url(request.data.get("url"))
            except ValueError as e:
                return Response({"error": str(e)}, status=400)
            if post_url_taken(url, post.pk):
                return Response({"error": DUPLICATE_URL_ERROR}, status=409)

            post.status = "posted"
            post.post_url = url
            post.confirmation = "manual"
            try:
                # Savepoint: the unique constraint can still fire if another
                # request stored the same URL after the check above.
                with transaction.atomic():
                    post.save(
                        update_fields=["status", "post_url", "confirmation", "updated_at"]
                    )
            except IntegrityError:
                return Response({"error": DUPLICATE_URL_ERROR}, status=409)

        return Response(self.get_serializer(post).data)

    @action(detail=False, methods=["post"])
    def agent(self, request):
        s = AgentRequestSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        data = s.validated_data

        post = None
        if data.get("post_id"):
            post = self.get_queryset().filter(pk=data["post_id"]).first()
            if post is None:
                return Response({"error": "Post not found"}, status=status.HTTP_404_NOT_FOUND)
        elif data.get("draft"):
            post = Post.objects.create(original_text=data["draft"])

        dry_run = is_dry_run()

        try:
            reply, steps, post = run_agent(post, data["message"], dry_run)
        except requests.RequestException as e:
            return Response({"error": f"Could not reach the model: {e}"}, status=502)

        if post is not None:
            post.refresh_from_db()

        return Response({
            "reply": reply,
            "steps": steps,
            "dry_run": dry_run,
            "post": self.get_serializer(post).data if post is not None else None,
        })

    @action(detail=False, methods=["post"])
    def goal(self, request):
        """Draft toward a goal, check it in code, and edit until it passes.

        Never publishes: the result always comes back for human review.
        """
        s = GoalRequestSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        data = s.validated_data

        try:
            constraints = parse_constraints(data["goal"])
        except ValueError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        post = None
        if data.get("post_id"):
            post = self.get_queryset().filter(pk=data["post_id"]).first()
            if post is None:
                return Response({"error": "Post not found"}, status=status.HTTP_404_NOT_FOUND)
        elif data.get("draft"):
            post = Post.objects.create(original_text=data["draft"])

        try:
            if post is not None:
                ensure_editable(post)
            reply, steps, post, outcome = run_goal(post, data["goal"], constraints)
        except EditBlocked as e:
            return Response({"error": f"Not edited: {e}."}, status=409)
        except requests.RequestException as e:
            return Response({"error": f"Could not reach the model: {e}"}, status=502)

        if post is not None:
            post.refresh_from_db()

        return Response({
            "reply": reply,
            "outcome": outcome,
            "constraints": constraints,
            "steps": steps,
            "post": self.get_serializer(post).data if post is not None else None,
        })

    @action(detail=False, methods=["get"], url_path="agent-config")
    def agent_config(self, request):
        return Response({"dry_run": is_dry_run()})