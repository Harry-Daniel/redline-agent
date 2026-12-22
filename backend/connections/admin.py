from django.contrib import admin
from .models import PlatformConnection


@admin.register(PlatformConnection)
class PlatformConnectionAdmin(admin.ModelAdmin):
    list_display = ("platform", "expires_at", "updated_at")