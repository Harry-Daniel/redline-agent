import os
import secrets
from datetime import timedelta
from urllib.parse import urlencode

import requests
from django.http import HttpResponseBadRequest, HttpResponseRedirect, JsonResponse
from django.utils import timezone
from django.views import View

from .models import PlatformConnection

LINKEDIN_AUTH_URL = "https://www.linkedin.com/oauth/v2/authorization"
LINKEDIN_TOKEN_URL = "https://www.linkedin.com/oauth/v2/accessToken"
LINKEDIN_USERINFO_URL = "https://api.linkedin.com/v2/userinfo"


class LinkedInConnectView(View):
    def get(self, request):
        state = secrets.token_urlsafe(16)
        request.session["linkedin_oauth_state"] = state

        params = {
            "response_type": "code",
            "client_id": os.environ["LINKEDIN_CLIENT_ID"],
            "redirect_uri": os.environ["LINKEDIN_REDIRECT_URI"],
            "state": state,
            "scope": "openid profile w_member_social",
        }

        return HttpResponseRedirect(f"{LINKEDIN_AUTH_URL}?{urlencode(params)}")


class LinkedInCallbackView(View):
    def get(self, request):
        if request.GET.get("error"):
            return HttpResponseBadRequest(
                f"LinkedIn error: {request.GET.get('error_description', 'unknown')}"
            )

        state = request.GET.get("state")
        expected_state = request.session.pop("linkedin_oauth_state", None)
        if not state or state != expected_state:
            return HttpResponseBadRequest("Invalid OAuth state. Start again from the connect URL.")

        token_res = requests.post(
            LINKEDIN_TOKEN_URL,
            data={
                "grant_type": "authorization_code",
                "code": request.GET.get("code"),
                "client_id": os.environ["LINKEDIN_CLIENT_ID"],
                "client_secret": os.environ["LINKEDIN_CLIENT_SECRET"],
                "redirect_uri": os.environ["LINKEDIN_REDIRECT_URI"],
            },
            timeout=30,
        )
        if not token_res.ok:
            return HttpResponseBadRequest(f"Token exchange failed: {token_res.text}")
        token = token_res.json()

        info_res = requests.get(
            LINKEDIN_USERINFO_URL,
            headers={"Authorization": f"Bearer {token['access_token']}"},
            timeout=30,
        )
        if not info_res.ok:
            return HttpResponseBadRequest(f"Could not fetch LinkedIn profile: {info_res.text}")
        member_id = info_res.json()["sub"]

        PlatformConnection.objects.update_or_create(
            platform="linkedin",
            defaults={
                "access_token": token["access_token"],
                "refresh_token": token.get("refresh_token", ""),
                "expires_at": timezone.now() + timedelta(seconds=token["expires_in"]),
                "linkedin_member_urn": f"urn:li:person:{member_id}",
            },
        )

        return HttpResponseRedirect(os.environ.get("FRONTEND_URL", "http://localhost:3000"))


class LinkedInStatusView(View):
    def get(self, request):
        conn = PlatformConnection.objects.filter(platform="linkedin").first()
        connected = bool(conn and (not conn.expires_at or conn.expires_at > timezone.now()))
        return JsonResponse({
            "connected": connected,
            "expires_at": conn.expires_at if conn else None,
        })