from django.contrib import admin
from .models import ActivityLog


@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):

    list_display = (
        "created_at",
        "actor",
        "module",
        "action",
        "object_repr",
    )

    list_filter = (
        "module",
        "action",
        "created_at",
    )

    search_fields = (
        "actor__username",
        "object_repr",
        "details",
    )

    readonly_fields = (
        "actor",
        "action",
        "module",
        "object_repr",
        "details",
        "created_at",
    )
