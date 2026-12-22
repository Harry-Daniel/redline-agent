from django.db import models
from django.db.models import Q

from .post_urls import POST_URL_MAX_LENGTH, normalize_post_url

# Create your models here.
class Post(models.Model):
    STATUS_CHOICES=[
        ("draft","Draft"),
        ("scheduled","Scheduled"),
        ("posted","Posted"),
        ("failed","Failed"),
        ("publishing","Publishing"),
        ("unconfirmed","Unconfirmed"),
    ]

    original_text= models.TextField()
    current_text= models.TextField(blank=True)
    target_platforms= models.JSONField(default=list)
    status=models.CharField(max_length=20,choices=STATUS_CHOICES, default="draft")
    # Evidence for a "posted" status: how it was confirmed, and what proves it.
    post_url = models.URLField(max_length=POST_URL_MAX_LENGTH, blank=True, default="")
    external_id = models.CharField(max_length=255, blank=True, default="")
    confirmation = models.CharField(
        max_length=10,
        choices=[("api", "API"), ("manual", "Manual")],
        blank=True,
        default="",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at=models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            # One post per LinkedIn URL. Blank (no evidence yet) is exempt.
            models.UniqueConstraint(
                fields=["post_url"],
                condition=~Q(post_url=""),
                name="unique_nonblank_post_url",
            ),
        ]

    def save(self, *args, **kwargs):
            if not self.pk:
                self.current_text = self.original_text
            # Store only the canonical form, so the unique constraint compares
            # like with like. Raises ValueError for a non-LinkedIn URL.
            if self.post_url:
                self.post_url = normalize_post_url(self.post_url)
            super().save(*args, **kwargs)

    def __str__(self):
        return f"[{self.status}] {self.current_text[:40]}"

    