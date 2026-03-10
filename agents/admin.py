from django.contrib import admin

from agents.models import Conversation


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "thread_id", "title", "updated_at", "created_at")
    search_fields = ("title", "thread_id", "user__email")
    readonly_fields = ("thread_id", "created_at", "updated_at")
