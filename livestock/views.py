from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404, redirect, render

from accounts.models import CustomUser
from dashboard.models import ActivityLog, log_activity
from .forms import LivestockForm
from .models import BreedingRecord, Livestock


def get_user_livestock(user):
    """
    Admin can access all livestock.
    Farmers can access only their own livestock.
    Other roles are not allowed.
    """
    if user.role == CustomUser.Role.ADMIN:
        return Livestock.objects.select_related("owner").all()

    if user.role == CustomUser.Role.FARMER:
        return Livestock.objects.select_related("owner").filter(owner=user)

    raise PermissionDenied("You are not allowed to access livestock records.")


@login_required
def livestock_list(request):
    livestock_records = get_user_livestock(request.user)

    search_query = request.GET.get("search", "").strip()
    status_filter = request.GET.get("status", "").strip().upper()

    if search_query:
        livestock_records = livestock_records.filter(
            Q(tag_number__icontains=search_query)
            | Q(name__icontains=search_query)
            | Q(breed__icontains=search_query)
        )

    if status_filter in Livestock.Status.values:
        livestock_records = livestock_records.filter(status=status_filter)
    else:
        status_filter = ""

    return render(
        request,
        "livestock/livestock_list.html",
        {
            "livestock_records": livestock_records,
            "search_query": search_query,
            "status_filter": status_filter,
            "status_choices": Livestock.Status.choices,
        },
    )


@login_required
def livestock_detail(request, pk):
    livestock = get_object_or_404(
        get_user_livestock(request.user),
        pk=pk,
    )

    breedings = (
        BreedingRecord.objects.select_related("sow", "boar")
        .filter(Q(sow=livestock) | Q(boar=livestock))
        .order_by("-breeding_date")
    )
    health_records = livestock.health_records.all().order_by("-record_date")
    feeding_records = livestock.feeding_records.all().order_by("-feeding_date")
    sale_record = getattr(livestock, "sale_record", None)

    feed_totals = feeding_records.aggregate(
        total_kg=Sum("quantity_kg"),
        total_cost=Sum("cost"),
    )
    health_totals = health_records.aggregate(total_cost=Sum("cost"))

    total_feed_kg = feed_totals["total_kg"] or Decimal("0.00")
    total_feed_cost = feed_totals["total_cost"] or Decimal("0.00")
    total_health_cost = health_totals["total_cost"] or Decimal("0.00")

    feed_conversion_ratio = None
    if total_feed_kg > 0 and livestock.weight > 0:
        feed_conversion_ratio = (total_feed_kg / livestock.weight).quantize(
            Decimal("0.01")
        )

    return render(
        request,
        "livestock/livestock_detail.html",
        {
            "livestock": livestock,
            "breedings": breedings,
            "health_records": health_records,
            "feeding_records": feeding_records,
            "sale_record": sale_record,
            "total_feed_kg": total_feed_kg,
            "total_feed_cost": total_feed_cost,
            "total_health_cost": total_health_cost,
            "feed_conversion_ratio": feed_conversion_ratio,
        },
    )


@login_required
def livestock_create(request):
    get_user_livestock(request.user)

    if request.method == "POST":
        form = LivestockForm(request.POST)

        if form.is_valid():
            with transaction.atomic():
                livestock = form.save(commit=False)
                livestock.owner = request.user
                livestock.save()
                log_activity(
                    request.user,
                    ActivityLog.Action.CREATE,
                    ActivityLog.Module.LIVESTOCK,
                    str(livestock),
                    f"Registered {livestock.breed} ({livestock.get_sex_display()}, {livestock.weight} kg).",
                )

            messages.success(
                request,
                "Livestock record successfully registered!",
            )
            return redirect("livestock_list")

    else:
        form = LivestockForm()

    return render(
        request,
        "livestock/livestock_form.html",
        {
            "form": form,
            "page_title": "Register Livestock",
            "button_text": "Register Livestock",
        },
    )


@login_required
def livestock_update(request, pk):
    livestock = get_object_or_404(
        get_user_livestock(request.user),
        pk=pk,
    )

    if request.method == "POST":
        form = LivestockForm(request.POST, instance=livestock)

        if form.is_valid():
            with transaction.atomic():
                updated = form.save()
                log_activity(
                    request.user,
                    ActivityLog.Action.UPDATE,
                    ActivityLog.Module.LIVESTOCK,
                    str(updated),
                    f"Updated livestock profile (status: {updated.get_status_display()}, weight: {updated.weight} kg).",
                )

            messages.success(
                request,
                "Livestock record successfully updated!",
            )
            return redirect("livestock_list")

    else:
        form = LivestockForm(instance=livestock)

    return render(
        request,
        "livestock/livestock_form.html",
        {
            "form": form,
            "page_title": "Update Livestock",
            "button_text": "Save Changes",
        },
    )


@login_required
def livestock_delete(request, pk):
    livestock = get_object_or_404(
        get_user_livestock(request.user),
        pk=pk,
    )

    if request.method == "POST":
        with transaction.atomic():
            label = str(livestock)
            livestock.delete()
            log_activity(
                request.user,
                ActivityLog.Action.DELETE,
                ActivityLog.Module.LIVESTOCK,
                label,
                "Deleted livestock record.",
            )

        messages.success(
            request,
            "Livestock record successfully deleted!",
        )
        return redirect("livestock_list")

    return render(
        request,
        "livestock/livestock_confirm_delete.html",
        {"livestock": livestock},
    )
