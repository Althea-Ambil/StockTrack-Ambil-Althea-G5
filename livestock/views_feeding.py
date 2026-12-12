from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Avg, Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render

from accounts.models import CustomUser
from dashboard.models import ActivityLog, log_activity
from .forms import FeedingRecordForm
from .models import FeedingRecord
from .views import get_user_livestock


def get_user_feeding_records(user):
    if user.role == CustomUser.Role.ADMIN:
        return FeedingRecord.objects.select_related(
            "livestock", "livestock__owner", "recorded_by"
        ).all()

    if user.role == CustomUser.Role.FARMER:
        return FeedingRecord.objects.select_related(
            "livestock", "livestock__owner", "recorded_by"
        ).filter(livestock__owner=user)

    raise PermissionDenied("You are not allowed to access feeding records.")


@login_required
def feeding_list(request):
    base_records = get_user_feeding_records(request.user)
    records = base_records

    search_query = request.GET.get("search", "").strip()
    time_filter = request.GET.get("feeding_time", "").strip().upper()

    if search_query:
        records = records.filter(
            Q(livestock__tag_number__icontains=search_query)
            | Q(livestock__name__icontains=search_query)
            | Q(feed_type__icontains=search_query)
            | Q(notes__icontains=search_query)
        )

    if time_filter in FeedingRecord.FeedingTime.values:
        records = records.filter(feeding_time=time_filter)
    else:
        time_filter = ""

    totals = base_records.aggregate(
        total_kg=Sum("quantity_kg"),
        total_cost=Sum("cost"),
        avg_kg=Avg("quantity_kg"),
    )

    summary = {
        "total_logs": base_records.count(),
        "total_kg": totals["total_kg"] or Decimal("0.00"),
        "total_cost": totals["total_cost"] or Decimal("0.00"),
        "avg_kg": (
            totals["avg_kg"].quantize(Decimal("0.01"))
            if totals["avg_kg"]
            else Decimal("0.00")
        ),
    }

    # Per-animal feed conversion metrics (feed consumed vs current recorded weight)
    per_animal_raw = (
        base_records.values(
            "livestock__id",
            "livestock__tag_number",
            "livestock__name",
            "livestock__weight",
        )
        .annotate(
            total_feed_kg=Sum("quantity_kg"),
            total_feed_cost=Sum("cost"),
            log_count=Count("id"),
        )
        .order_by("-total_feed_kg")[:10]
    )

    fcr_rows = []
    for row in per_animal_raw:
        weight = row["livestock__weight"] or Decimal("0.00")
        feed_kg = row["total_feed_kg"] or Decimal("0.00")
        fcr = (
            (feed_kg / weight).quantize(Decimal("0.01"))
            if weight > 0
            else None
        )
        fcr_rows.append({
            "livestock_id": row["livestock__id"],
            "tag_number": row["livestock__tag_number"],
            "name": row["livestock__name"],
            "weight": weight,
            "total_feed_kg": feed_kg,
            "total_feed_cost": row["total_feed_cost"] or Decimal("0.00"),
            "log_count": row["log_count"],
            "fcr": fcr,
        })

    return render(
        request,
        "livestock/feeding_list.html",
        {
            "records": records,
            "search_query": search_query,
            "time_filter": time_filter,
            "time_choices": FeedingRecord.FeedingTime.choices,
            "summary": summary,
            "fcr_rows": fcr_rows,
        },
    )


@login_required
def feeding_create(request):
    get_user_feeding_records(request.user)

    initial = {}
    livestock_id = request.GET.get("livestock")
    if livestock_id and livestock_id.isdigit():
        pig = get_user_livestock(request.user).filter(pk=int(livestock_id)).first()
        if pig:
            initial["livestock"] = pig

    if request.method == "POST":
        form = FeedingRecordForm(request.POST, user=request.user)
        if form.is_valid():
            with transaction.atomic():
                record = form.save(commit=False)
                record.recorded_by = request.user
                record.save()
                log_activity(
                    request.user,
                    ActivityLog.Action.CREATE,
                    ActivityLog.Module.FEEDING,
                    str(record),
                    f"Logged {record.quantity_kg} kg of {record.feed_type} (PHP {record.cost}).",
                )
            messages.success(
                request,
                "Feeding record successfully added!",
            )
            return redirect("feeding_list")
    else:
        form = FeedingRecordForm(user=request.user, initial=initial)

    return render(
        request,
        "livestock/feeding_form.html",
        {
            "form": form,
            "page_title": "Add Feeding Record",
            "button_text": "Save Feeding Record",
        },
    )


@login_required
def feeding_update(request, pk):
    record = get_object_or_404(get_user_feeding_records(request.user), pk=pk)

    if request.method == "POST":
        form = FeedingRecordForm(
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
                    ActivityLog.Module.FEEDING,
                    str(updated),
                    f"Updated feeding log: {updated.quantity_kg} kg of {updated.feed_type}.",
                )
            messages.success(
                request,
                "Feeding record successfully updated!",
            )
            return redirect("feeding_list")
    else:
        form = FeedingRecordForm(instance=record, user=request.user)

    return render(
        request,
        "livestock/feeding_form.html",
        {
            "form": form,
            "page_title": "Update Feeding Record",
            "button_text": "Save Changes",
        },
    )


@login_required
def feeding_delete(request, pk):
    record = get_object_or_404(get_user_feeding_records(request.user), pk=pk)

    if request.method == "POST":
        with transaction.atomic():
            label = str(record)
            record.delete()
            log_activity(
                request.user,
                ActivityLog.Action.DELETE,
                ActivityLog.Module.FEEDING,
                label,
                "Deleted feeding record.",
            )
        messages.success(
            request,
            "Feeding record successfully deleted!",
        )
        return redirect("feeding_list")

    return render(
        request,
        "livestock/feeding_confirm_delete.html",
        {"record": record},
    )
