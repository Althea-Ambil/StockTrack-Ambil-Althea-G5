from django.conf import settings
from django.db import models


class ActivityLog(models.Model):

    class Action(models.TextChoices):
        CREATE = "CREATE", "Created"
        UPDATE = "UPDATE", "Updated"
        DELETE = "DELETE", "Deleted"
        STATUS_CHANGE = "STATUS_CHANGE", "Status Changed"
        USER_MANAGEMENT = "USER_MANAGEMENT", "User Management"

    class Module(models.TextChoices):
        LIVESTOCK = "LIVESTOCK", "Livestock Profiling"
        BREEDING = "BREEDING", "Breeding Management"
        SALES = "SALES", "Livestock Selling"
        HEALTH = "HEALTH", "Health & Vaccination"
        FEEDING = "FEEDING", "Feeding Records"
        USERS = "USERS", "User Management"
        PROFILE = "PROFILE", "User Profile"

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="activity_logs",
    )

    action = models.CharField(
        max_length=20,
        choices=Action.choices,
    )

    module = models.CharField(
        max_length=30,
        choices=Module.choices,
    )

    object_repr = models.CharField(max_length=200)
    details = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    action__in=[
                        "CREATE",
                        "UPDATE",
                        "DELETE",
                        "STATUS_CHANGE",
                        "USER_MANAGEMENT",
                    ]
                ),
                name="activitylog_valid_action",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    module__in=[
                        "LIVESTOCK",
                        "BREEDING",
                        "SALES",
                        "HEALTH",
                        "FEEDING",
                        "USERS",
                        "PROFILE",
                    ]
                ),
                name="activitylog_valid_module",
            ),
        ]

    def __str__(self):
        actor_name = self.actor.username if self.actor else "System"
        return f"[{self.module}] {actor_name} {self.action} {self.object_repr}"


def log_activity(actor, action, module, object_repr, details=""):
    """
    Create a structured audit log entry for system monitoring.
    """
    user = actor if getattr(actor, "is_authenticated", False) else None
    return ActivityLog.objects.create(
        actor=user,
        action=action,
        module=module,
        object_repr=str(object_repr)[:200],
        details=details,
    )
