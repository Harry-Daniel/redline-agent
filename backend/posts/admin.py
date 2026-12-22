from django.contrib import admin
from . import models
# Register your models here.

@admin.register(models.Post)
class PostAdmin(admin.ModelAdmin):
    list_display=("id","status","current_text","created_at")
    list_filter=("status",)
    search_fields=("current_text","original_text")