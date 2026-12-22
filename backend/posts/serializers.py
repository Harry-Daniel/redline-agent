from rest_framework import serializers
from .models import Post

class PostSerializer(serializers.ModelSerializer):
    class Meta:
        model = Post
        fields=[
            "id",
            "original_text",
            "current_text",
            "target_platforms",
            "status",
            "post_url",
            "external_id",
            "confirmation",
            "created_at",
            "updated_at",
        ]
        read_only_fields= [
            "id",
            "current_text",
            # Status changes only through publish/resolve (and the agent), never
            # a generic PATCH: "posted" must come with evidence. New posts
            # still get the model default, "draft".
            "status",
            "post_url",
            "external_id",
            "confirmation",
            "created_at",
            "updated_at",
        ]


class TweakRequestSerializer(serializers.Serializer):
    id = serializers.IntegerField(required=False)
    original_text = serializers.CharField(required=False, allow_blank=False)
    instruction = serializers.CharField(required=True, allow_blank=False)
    target_platforms = serializers.ListField(
        child=serializers.CharField(), required=False, default=list
    )

    def validate(self, data):
        if not data.get("id") and not data.get("original_text"):
            raise serializers.ValidationError(
                "Either 'id' (existing post) or 'original_text' (new post) is required."
            )
        return data


class AgentRequestSerializer(serializers.Serializer):
    message = serializers.CharField(max_length=1000)
    post_id = serializers.IntegerField(required=False)
    draft = serializers.CharField(required=False, allow_blank=False)

class GoalRequestSerializer(serializers.Serializer):
    goal = serializers.CharField(max_length=1000)
    post_id = serializers.IntegerField(required=False)
    draft = serializers.CharField(required=False, allow_blank=False)
