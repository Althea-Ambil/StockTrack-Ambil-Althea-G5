from datetime import timedelta
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.models import CustomUser
from dashboard.models import ActivityLog, log_activity
from .forms import HealthRecordForm
from .models import HealthRecord
from .views import get_user_livestock


def get_user_health_records(user):
    if user.role == CustomUser.Role.ADMIN:
        return HealthRecord.objects.select_related(
            "livestock", "livestock__owner", "recorded_by"
        ).all()

    if user.role == CustomUser.Role.FARMER:
        return HealthRecord.objects.select_related(
            "livestock", "livestock__owner", "recorded_by"
        ).filter(livestock__owner=user)

    raise PermissionDenied("You are not allowed to access health records.")


@login_required
def health_list(request):
    base_records = get_user_health_records(request.user)
    records = base_records

    search_query = request.GET.get("search", "").strip()
    type_filter = request.GET.get("record_type", "").strip().upper()
    status_filter = request.GET.get("status", "").strip().upper()

    if search_query:
        records = records.filter(
            Q(livestock__tag_number__icontains=search_query)
            | Q(livestock__name__icontains=search_query)
            | Q(title__icontains=search_query)
            | Q(medication__icontains=search_query)
            | Q(veterinarian__icontains=search_query)
        )

    if type_filter in HealthRecord.RecordType.values:
        records = records.filter(record_type=type_filter)
    else:
        type_filter = ""

    if status_filter in HealthRecord.HealthStatus.values:
        records = records.filter(status=status_filter)
    else:
        status_filter = ""

    today = timezone.localdate()
    upcoming_cutoff = today + timedelta(days=14)

    summary = {
        "total": base_records.count(),
        "vaccinations": base_records.filter(
            record_type=HealthRecord.RecordType.VACCINATION
        ).count(),
        "due_soon_or_overdue": base_records.filter(
            next_due_date__isnull=False,
            next_due_date__lte=upcoming_cutoff,
        ).count(),
        "total_cost": (
            base_records.aggregate(total=Sum("cost"))["total"] or Decimal("0.00")
        ),
    }

    return render(
        request,
        "livestock/health_list.html",
        {
            "records": records,
            "search_query": search_query,
            "type_filter": type_filter,
            "status_filter": status_filter,
            "type_choices": HealthRecord.RecordType.choices,
            "status_choices": HealthRecord.HealthStatus.choices,
            "summary": summary,
            "today": today,
        },
    )


@login_required
def health_create(request):
    get_user_health_records(request.user)

    initial = {}
    livestock_id = request.GET.get("livestock")
    if livestock_id and livestock_id.isdigit():
        pig = get_user_livestock(request.user).filter(pk=int(livestock_id)).first()
        if pig:
            initial["livestock"] = pig

    if request.method == "POST":
        form = HealthRecordForm(request.POST, user=request.user)
        if form.is_valid():
            with transaction.atomic():
                record = form.save(commit=False)
                record.recorded_by = request.user
                record.save()
                log_activity(
                    request.user,
                    ActivityLog.Action.CREATE,
                    ActivityLog.Module.HEALTH,
                    str(record),
                    f"Logged {record.get_record_type_display()}: {record.title} (PHP {record.cost}).",
                )
            messages.success(
                request,
                "Health record successfully added!",
            )
            return redirect("health_list")
    else:
        form = HealthRecordForm(user=request.user, initial=initial)

    return render(
        request,
        "livestock/health_form.html",
        {
            "form": form,
            "page_title": "Add Health / Vaccination Record",
            "button_text": "Save Health Record",
        },
    )


@login_required
def health_update(request, pk):
    record = get_object_or_404(get_user_health_records(request.user), pk=pk)

    if request.method == "POST":
        form = HealthRecordForm(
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
                    ActivityLog.Module.HEALTH,
                    str(updated),
                    f"Updated {updated.get_record_type_display()} ({updated.get_status_display()}).",
                )
            messages.success(
                request,
                "Health record successfully updated!",
            )
            return redirect("health_list")
    else:
        form = HealthRecordForm(instance=record, user=request.user)

    return render(
        request,
        "livestock/health_form.html",
        {
            "form": form,
            "page_title": "Update Health / Vaccination Record",
            "button_text": "Save Changes",
        },
    )


@login_required
def health_delete(request, pk):
    record = get_object_or_404(get_user_health_records(request.user), pk=pk)

    if request.method == "POST":
        with transaction.atomic():
            label = str(record)
            record.delete()
            log_activity(
                request.user,
                ActivityLog.Action.DELETE,
                ActivityLog.Module.HEALTH,
                label,
                "Deleted health record.",
            )
        messages.success(
            request,
            "Health record successfully deleted!",
        )
        return redirect("health_list")

    return render(
        request,
        "livestock/health_confirm_delete.html",
        {"record": record},
    )
