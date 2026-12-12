from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.models import CustomUser
from dashboard.models import ActivityLog, log_activity
from .forms import BreedingRecordForm
from .models import BreedingRecord, Livestock
from .views import get_user_livestock


def get_user_breedings(user):
    if user.role == CustomUser.Role.ADMIN:
        return BreedingRecord.objects.select_related(
            "sow", "sow__owner", "boar", "recorded_by"
        ).all()

    if user.role == CustomUser.Role.FARMER:
        return BreedingRecord.objects.select_related(
            "sow", "sow__owner", "boar", "recorded_by"
        ).filter(sow__owner=user)

    raise PermissionDenied("You are not allowed to access breeding records.")


@login_required
def breeding_list(request):
    base_records = get_user_breedings(request.user)
    records = base_records

    search_query = request.GET.get("search", "").strip()
    status_filter = request.GET.get("status", "").strip().upper()

    if search_query:
        records = records.filter(
            Q(sow__tag_number__icontains=search_query)
            | Q(sow__name__icontains=search_query)
            | Q(boar__tag_number__icontains=search_query)
            | Q(boar__name__icontains=search_query)
            | Q(notes__icontains=search_query)
        )

    if status_filter in BreedingRecord.Status.values:
        records = records.filter(status=status_filter)
    else:
        status_filter = ""

    today = timezone.localdate()
    upcoming_cutoff = today + timedelta(days=30)

    summary = {
        "total": base_records.count(),
        "active_pregnancies": base_records.filter(
            status__in=[
                BreedingRecord.Status.PENDING,
                BreedingRecord.Status.CONFIRMED,
            ]
        ).count(),
        "upcoming_30_days": base_records.filter(
            status__in=[
                BreedingRecord.Status.PENDING,
                BreedingRecord.Status.CONFIRMED,
            ],
            expected_farrowing_date__gte=today,
            expected_farrowing_date__lte=upcoming_cutoff,
        ).count(),
        "total_piglets_alive": (
            base_records.aggregate(total=Sum("piglets_alive"))["total"] or 0
        ),
    }

    return render(
        request,
        "livestock/breeding_list.html",
        {
            "records": records,
            "search_query": search_query,
            "status_filter": status_filter,
            "status_choices": BreedingRecord.Status.choices,
            "summary": summary,
        },
    )


@login_required
def breeding_create(request):
    get_user_breedings(request.user)

    initial = {}
    sow_id = request.GET.get("sow")
    if sow_id and sow_id.isdigit():
        sow = get_user_livestock(request.user).filter(
            pk=int(sow_id),
            sex=Livestock.Sex.FEMALE,
            status=Livestock.Status.ACTIVE,
        ).first()
        if sow:
            initial["sow"] = sow

    if request.method == "POST":
        form = BreedingRecordForm(request.POST, user=request.user)
        if form.is_valid():
            with transaction.atomic():
                record = form.save(commit=False)
                record.recorded_by = request.user
                record.save()
                log_activity(
                    request.user,
                    ActivityLog.Action.CREATE,
                    ActivityLog.Module.BREEDING,
                    str(record),
                    f"Recorded breeding ({record.get_status_display()}), expected farrowing {record.expected_farrowing_date}.",
                )
            messages.success(
                request,
                "Breeding record successfully added!",
            )
            return redirect("breeding_list")
    else:
        form = BreedingRecordForm(user=request.user, initial=initial)

    return render(
        request,
        "livestock/breeding_form.html",
        {
            "form": form,
            "page_title": "Add Breeding Record",
            "button_text": "Save Breeding Record",
        },
    )


@login_required
def breeding_update(request, pk):
    record = get_object_or_404(get_user_breedings(request.user), pk=pk)

    if request.method == "POST":
        form = BreedingRecordForm(
            request.POST,
            instance=record,
            user=request.user,
        )
        if form.is_valid():
            with transaction.atomic():
                updated = form.save()
                log_activity(
                    request.user,
                    ActivityLog.Action.UPDATE,
                    ActivityLog.Module.BREEDING,
                    str(updated),
                    f"Updated breeding status to {updated.get_status_display()}.",
                )
            messages.success(
                request,
                "Breeding record successfully updated!",
            )
            return redirect("breeding_list")
    else:
        form = BreedingRecordForm(instance=record, user=request.user)

    return render(
        request,
        "livestock/breeding_form.html",
        {
            "form": form,
            "page_title": "Update Breeding Record",
            "button_text": "Save Changes",
        },
    )


@login_required
def breeding_delete(request, pk):
    record = get_object_or_404(get_user_breedings(request.user), pk=pk)

    if request.method == "POST":
        with transaction.atomic():
            label = str(record)
            record.delete()
            log_activity(
                request.user,
                ActivityLog.Action.DELETE,
                ActivityLog.Module.BREEDING,
                label,
                "Deleted breeding record.",
            )
        messages.success(
            request,
            "Breeding record successfully deleted!",
        )
        return redirect("breeding_list")

    return render(
        request,
        "livestock/breeding_confirm_delete.html",
        {"record": record},
    )
