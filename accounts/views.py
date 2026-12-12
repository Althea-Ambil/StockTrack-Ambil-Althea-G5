from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from dashboard.models import ActivityLog, log_activity
from .forms import (
    AdminUserCreateForm,
    AdminUserUpdateForm,
    FarmerRegistrationForm,
    ProfileUpdateForm,
)
from .models import CustomUser


def _require_admin(user):
    if user.role != CustomUser.Role.ADMIN:
        raise PermissionDenied("Only administrators can manage users.")


def register(request):

    if request.method == "POST":
        form = FarmerRegistrationForm(request.POST)

        if form.is_valid():
            with transaction.atomic():
                user = form.save()
                log_activity(
                    user,
                    ActivityLog.Action.CREATE,
                    ActivityLog.Module.USERS,
                    user.username,
                    "New farmer self-registered.",
                )

            messages.success(
                request,
                "Your StockTrack account has been created successfully!",
            )

            return redirect("login")

    else:
        form = FarmerRegistrationForm()

    return render(
        request,
        "accounts/register.html",
        {"form": form},
    )


@login_required
def profile(request):

    if request.method == "POST":

        form = ProfileUpdateForm(
            request.POST,
            instance=request.user,
        )

        if form.is_valid():
            with transaction.atomic():
                updated_user = form.save()
                log_activity(
                    request.user,
                    ActivityLog.Action.UPDATE,
                    ActivityLog.Module.PROFILE,
                    updated_user.username,
                    "Updated personal profile details.",
                )

            messages.success(
                request,
                "Your profile has been updated successfully!",
            )

            return redirect("profile")

        else:

            messages.error(
                request,
                "Please correct the errors below.",
            )

    else:

        form = ProfileUpdateForm(
            instance=request.user,
        )

    return render(
        request,
        "accounts/profile.html",
        {"form": form},
    )


@login_required
def user_list(request):
    _require_admin(request.user)

    base_users = CustomUser.objects.annotate(
        livestock_count=Count("livestock_records")
    ).order_by("-date_joined")
    users = base_users

    search_query = request.GET.get("search", "").strip()
    role_filter = request.GET.get("role", "").strip().upper()
    status_filter = request.GET.get("status", "").strip().lower()

    if search_query:
        users = users.filter(
            Q(username__icontains=search_query)
            | Q(email__icontains=search_query)
            | Q(first_name__icontains=search_query)
            | Q(last_name__icontains=search_query)
            | Q(contact_number__icontains=search_query)
        )

    if role_filter in CustomUser.Role.values:
        users = users.filter(role=role_filter)
    else:
        role_filter = ""

    if status_filter == "active":
        users = users.filter(is_active=True)
    elif status_filter == "inactive":
        users = users.filter(is_active=False)
    else:
        status_filter = ""

    summary = {
        "total": base_users.count(),
        "admins": base_users.filter(role=CustomUser.Role.ADMIN).count(),
        "farmers": base_users.filter(role=CustomUser.Role.FARMER).count(),
        "inactive": base_users.filter(is_active=False).count(),
    }

    return render(
        request,
        "accounts/user_list.html",
        {
            "users": users,
            "search_query": search_query,
            "role_filter": role_filter,
            "status_filter": status_filter,
            "role_choices": CustomUser.Role.choices,
            "summary": summary,
        },
    )


@login_required
def user_create(request):
    _require_admin(request.user)

    if request.method == "POST":
        form = AdminUserCreateForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                new_user = form.save()
                log_activity(
                    request.user,
                    ActivityLog.Action.USER_MANAGEMENT,
                    ActivityLog.Module.USERS,
                    new_user.username,
                    f"Created user with role {new_user.get_role_display()}.",
                )
            messages.success(
                request,
                f"User '{new_user.username}' has been created successfully!",
            )
            return redirect("user_list")
    else:
        form = AdminUserCreateForm()

    return render(
        request,
        "accounts/user_form.html",
        {
            "form": form,
            "page_title": "Add New User",
            "button_text": "Create User",
        },
    )


@login_required
def user_update(request, pk):
    _require_admin(request.user)
    target_user = get_object_or_404(CustomUser, pk=pk)

    if request.method == "POST":
        form = AdminUserUpdateForm(
            request.POST,
            instance=target_user,
            actor=request.user,
        )
        if form.is_valid():
            with transaction.atomic():
                updated = form.save()
                log_activity(
                    request.user,
                    ActivityLog.Action.USER_MANAGEMENT,
                    ActivityLog.Module.USERS,
                    updated.username,
                    f"Updated user (role: {updated.get_role_display()}, active: {updated.is_active}).",
                )
            messages.success(
                request,
                f"User '{updated.username}' has been updated successfully!",
            )
            return redirect("user_list")
    else:
        form = AdminUserUpdateForm(instance=target_user, actor=request.user)

    return render(
        request,
        "accounts/user_form.html",
        {
            "form": form,
            "target_user": target_user,
            "page_title": f"Edit User: {target_user.username}",
            "button_text": "Save Changes",
        },
    )


@login_required
@require_POST
def user_toggle_active(request, pk):
    _require_admin(request.user)
    target_user = get_object_or_404(CustomUser, pk=pk)

    if target_user.pk == request.user.pk:
        messages.error(request, "You cannot deactivate your own account.")
        return redirect("user_list")

    if target_user.role == CustomUser.Role.ADMIN and target_user.is_active:
        other_admins = (
            CustomUser.objects.filter(
                role=CustomUser.Role.ADMIN,
                is_active=True,
            )
            .exclude(pk=target_user.pk)
            .exists()
        )
        if not other_admins:
            messages.error(
                request,
                "Cannot deactivate the last active administrator.",
            )
            return redirect("user_list")

    with transaction.atomic():
        target_user.is_active = not target_user.is_active
        target_user.save(update_fields=["is_active"])
        state_label = "activated" if target_user.is_active else "deactivated"
        log_activity(
            request.user,
            ActivityLog.Action.STATUS_CHANGE,
            ActivityLog.Module.USERS,
            target_user.username,
            f"Account {state_label} by administrator.",
        )

    messages.success(
        request,
        f"User '{target_user.username}' has been {state_label}.",
    )
    return redirect("user_list")


@login_required
def user_delete(request, pk):
    _require_admin(request.user)
    target_user = get_object_or_404(CustomUser, pk=pk)

    if target_user.pk == request.user.pk:
        messages.error(request, "You cannot delete your own account.")
        return redirect("user_list")

    if target_user.role == CustomUser.Role.ADMIN:
        other_admins = (
            CustomUser.objects.filter(
                role=CustomUser.Role.ADMIN,
                is_active=True,
            )
            .exclude(pk=target_user.pk)
            .exists()
        )
        if not other_admins:
            messages.error(
                request,
                "Cannot delete the last active administrator.",
            )
            return redirect("user_list")

    if request.method == "POST":
        with transaction.atomic():
            username = target_user.username
            target_user.delete()
            log_activity(
                request.user,
                ActivityLog.Action.DELETE,
                ActivityLog.Module.USERS,
                username,
                "Deleted user account.",
            )
        messages.success(
            request,
            f"User '{username}' has been permanently deleted.",
        )
        return redirect("user_list")

    livestock_count = target_user.livestock_records.count()
    return render(
        request,
        "accounts/user_confirm_delete.html",
        {
            "target_user": target_user,
            "livestock_count": livestock_count,
        },
    )
