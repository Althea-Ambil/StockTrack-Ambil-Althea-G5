import csv
from datetime import date, timedelta
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Avg, Count, Q, Sum
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone

from accounts.models import CustomUser
from livestock.models import (
    BreedingRecord,
    FeedingRecord,
    HealthRecord,
    Livestock,
    SaleRecord,
)
from livestock.views import get_user_livestock
from livestock.views_breeding import get_user_breedings
from livestock.views_feeding import get_user_feeding_records
from livestock.views_health import get_user_health_records
from livestock.views_sales import get_user_sales
from .models import ActivityLog


def _parse_iso_date(raw_value):
    if not raw_value:
        return None
    try:
        return date.fromisoformat(raw_value.strip())
    except ValueError:
        return None


def _csv_safe(value):
    text = "" if value is None else str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{text}"
    return text


@login_required
def dashboard_redirect(request):
    """
    Redirect users to their appropriate dashboard.
    """
    if request.user.role == CustomUser.Role.ADMIN:
        return redirect("admin_dashboard")

    if request.user.role == CustomUser.Role.FARMER:
        return redirect("farmer_dashboard")

    messages.error(request, "Your account has an invalid role.")
    raise PermissionDenied("Your account does not have a valid role.")


@login_required
def admin_dashboard(request):
    """
    Admin-only dashboard with live system-wide KPIs.
    """
    if request.user.role != CustomUser.Role.ADMIN:
        messages.error(
            request,
            "You are not authorized to access that page.",
        )
        raise PermissionDenied(
            "Only administrators can access this dashboard."
        )

    today = timezone.localdate()
    upcoming_farrowing_cutoff = today + timedelta(days=30)
    due_health_cutoff = today + timedelta(days=14)

    stats = {
        "total_users": CustomUser.objects.count(),
        "farmer_count": CustomUser.objects.filter(
            role=CustomUser.Role.FARMER
        ).count(),
        "total_livestock": Livestock.objects.count(),
        "active_livestock": Livestock.objects.filter(
            status=Livestock.Status.ACTIVE
        ).count(),
        "gross_revenue": (
            SaleRecord.objects.aggregate(total=Sum("sale_price"))["total"]
            or Decimal("0.00")
        ),
        "upcoming_farrowings": BreedingRecord.objects.filter(
            status__in=[
                BreedingRecord.Status.PENDING,
                BreedingRecord.Status.CONFIRMED,
            ],
            expected_farrowing_date__gte=today,
            expected_farrowing_date__lte=upcoming_farrowing_cutoff,
        ).count(),
        "due_health_count": HealthRecord.objects.filter(
            next_due_date__isnull=False,
            next_due_date__lte=due_health_cutoff,
        ).count(),
        "activity_count": ActivityLog.objects.count(),
    }

    return render(
        request,
        "dashboard/admin_dashboard.html",
        {"stats": stats},
    )


@login_required
def farmer_dashboard(request):
    """
    Farmer-only dashboard with owner-scoped KPIs.
    """
    if request.user.role != CustomUser.Role.FARMER:
        messages.error(
            request,
            "You are not authorized to access that page.",
        )
        raise PermissionDenied(
            "Only farmers can access this dashboard."
        )

    today = timezone.localdate()
    upcoming_farrowing_cutoff = today + timedelta(days=30)
    due_health_cutoff = today + timedelta(days=14)

    my_livestock = get_user_livestock(request.user)
    my_breedings = get_user_breedings(request.user)
    my_sales = get_user_sales(request.user)
    my_health = get_user_health_records(request.user)
    my_feeding = get_user_feeding_records(request.user)

    stats = {
        "total_livestock": my_livestock.count(),
        "active_livestock": my_livestock.filter(
            status=Livestock.Status.ACTIVE
        ).count(),
        "upcoming_farrowings": my_breedings.filter(
            status__in=[
                BreedingRecord.Status.PENDING,
                BreedingRecord.Status.CONFIRMED,
            ],
            expected_farrowing_date__gte=today,
            expected_farrowing_date__lte=upcoming_farrowing_cutoff,
        ).count(),
        "due_health_count": my_health.filter(
            next_due_date__isnull=False,
            next_due_date__lte=due_health_cutoff,
        ).count(),
        "gross_revenue": (
            my_sales.aggregate(total=Sum("sale_price"))["total"]
            or Decimal("0.00")
        ),
        "total_feed_kg": (
            my_feeding.aggregate(total=Sum("quantity_kg"))["total"]
            or Decimal("0.00")
        ),
    }

    return render(
        request,
        "dashboard/farmer_dashboard.html",
        {"stats": stats},
    )


@login_required
def system_monitoring(request):
    """
    Admin-only System Monitoring dashboard with system-wide metrics,
    per-farmer summaries, and searchable activity audit log.
    """
    if request.user.role != CustomUser.Role.ADMIN:
        messages.error(
            request,
            "You are not authorized to access system monitoring.",
        )
        raise PermissionDenied(
            "Only administrators can access system monitoring."
        )

    today = timezone.localdate()

    metrics = {
        "total_users": CustomUser.objects.count(),
        "active_users": CustomUser.objects.filter(is_active=True).count(),
        "farmers": CustomUser.objects.filter(role=CustomUser.Role.FARMER).count(),
        "admins": CustomUser.objects.filter(role=CustomUser.Role.ADMIN).count(),
        "total_livestock": Livestock.objects.count(),
        "active_livestock": Livestock.objects.filter(
            status=Livestock.Status.ACTIVE
        ).count(),
        "sold_livestock": Livestock.objects.filter(
            status=Livestock.Status.SOLD
        ).count(),
        "deceased_livestock": Livestock.objects.filter(
            status=Livestock.Status.DECEASED
        ).count(),
        "breeding_total": BreedingRecord.objects.count(),
        "breeding_active": BreedingRecord.objects.filter(
            status__in=[
                BreedingRecord.Status.PENDING,
                BreedingRecord.Status.CONFIRMED,
            ]
        ).count(),
        "sales_total": SaleRecord.objects.count(),
        "gross_revenue": (
            SaleRecord.objects.aggregate(total=Sum("sale_price"))["total"]
            or Decimal("0.00")
        ),
        "health_total": HealthRecord.objects.count(),
        "health_overdue": HealthRecord.objects.filter(
            next_due_date__isnull=False,
            next_due_date__lt=today,
        ).count(),
        "feeding_total": FeedingRecord.objects.count(),
        "feed_kg_total": (
            FeedingRecord.objects.aggregate(total=Sum("quantity_kg"))["total"]
            or Decimal("0.00")
        ),
    }

    # Separate grouped queries per table to avoid multi-join count/sum inflation
    livestock_by_owner = {
        row["owner_id"]: row
        for row in Livestock.objects.values("owner_id").annotate(
            total=Count("id"),
            active=Count("id", filter=Q(status=Livestock.Status.ACTIVE)),
            sold=Count("id", filter=Q(status=Livestock.Status.SOLD)),
        )
    }
    sales_by_owner = {
        row["livestock__owner_id"]: row["revenue"] or Decimal("0.00")
        for row in SaleRecord.objects.values("livestock__owner_id").annotate(
            revenue=Sum("sale_price")
        )
    }
    health_by_owner = {
        row["livestock__owner_id"]: row["count"]
        for row in HealthRecord.objects.values("livestock__owner_id").annotate(
            count=Count("id")
        )
    }
    feeding_by_owner = {
        row["livestock__owner_id"]: row["total_kg"] or Decimal("0.00")
        for row in FeedingRecord.objects.values("livestock__owner_id").annotate(
            total_kg=Sum("quantity_kg")
        )
    }

    farmer_overview = []
    for farmer in CustomUser.objects.filter(
        role=CustomUser.Role.FARMER
    ).order_by("username"):
        lv = livestock_by_owner.get(farmer.pk, {})
        farmer_overview.append({
            "user": farmer,
            "total_livestock": lv.get("total", 0),
            "active_livestock": lv.get("active", 0),
            "sold_livestock": lv.get("sold", 0),
            "revenue": sales_by_owner.get(farmer.pk, Decimal("0.00")),
            "health_count": health_by_owner.get(farmer.pk, 0),
            "feed_kg": feeding_by_owner.get(farmer.pk, Decimal("0.00")),
        })

    logs = ActivityLog.objects.select_related("actor").all()
    search_query = request.GET.get("search", "").strip()
    module_filter = request.GET.get("module", "").strip().upper()
    action_filter = request.GET.get("action", "").strip().upper()

    if search_query:
        logs = logs.filter(
            Q(actor__username__icontains=search_query)
            | Q(object_repr__icontains=search_query)
            | Q(details__icontains=search_query)
        )
    if module_filter in ActivityLog.Module.values:
        logs = logs.filter(module=module_filter)
    else:
        module_filter = ""
    if action_filter in ActivityLog.Action.values:
        logs = logs.filter(action=action_filter)
    else:
        action_filter = ""

    recent_logs = logs[:100]

    return render(
        request,
        "dashboard/system_monitoring.html",
        {
            "metrics": metrics,
            "farmer_overview": farmer_overview,
            "recent_logs": recent_logs,
            "search_query": search_query,
            "module_filter": module_filter,
            "action_filter": action_filter,
            "module_choices": ActivityLog.Module.choices,
            "action_choices": ActivityLog.Action.choices,
        },
    )


@login_required
def reports_summary(request):
    """
    Role-scoped analytics and summary reports across Livestock, Breeding,
    Selling, Health & Vaccination, and Feeding modules.
    """
    livestock_qs = get_user_livestock(request.user)
    breeding_qs = get_user_breedings(request.user)
    sales_qs = get_user_sales(request.user)
    health_qs = get_user_health_records(request.user)
    feeding_qs = get_user_feeding_records(request.user)

    selected_farmer = None
    farmers = []
    if request.user.role == CustomUser.Role.ADMIN:
        farmers = CustomUser.objects.filter(
            role=CustomUser.Role.FARMER
        ).order_by("username")
        farmer_param = request.GET.get("farmer", "").strip()
        if farmer_param.isdigit():
            selected_farmer = farmers.filter(pk=int(farmer_param)).first()
            if selected_farmer:
                livestock_qs = livestock_qs.filter(owner=selected_farmer)
                breeding_qs = breeding_qs.filter(sow__owner=selected_farmer)
                sales_qs = sales_qs.filter(livestock__owner=selected_farmer)
                health_qs = health_qs.filter(livestock__owner=selected_farmer)
                feeding_qs = feeding_qs.filter(livestock__owner=selected_farmer)

    start_raw = request.GET.get("start_date", "").strip()
    end_raw = request.GET.get("end_date", "").strip()
    start_date = _parse_iso_date(start_raw)
    end_date = _parse_iso_date(end_raw)

    if (start_raw and not start_date) or (end_raw and not end_date):
        messages.warning(
            request,
            "Invalid date filter ignored. Use YYYY-MM-DD format.",
        )

    if start_date and end_date and end_date < start_date:
        messages.warning(
            request,
            "End date cannot be earlier than start date. Date filter ignored.",
        )
        start_date = None
        end_date = None

    if start_date:
        breeding_qs = breeding_qs.filter(breeding_date__gte=start_date)
        sales_qs = sales_qs.filter(sale_date__gte=start_date)
        health_qs = health_qs.filter(record_date__gte=start_date)
        feeding_qs = feeding_qs.filter(feeding_date__gte=start_date)

    if end_date:
        breeding_qs = breeding_qs.filter(breeding_date__lte=end_date)
        sales_qs = sales_qs.filter(sale_date__lte=end_date)
        health_qs = health_qs.filter(record_date__lte=end_date)
        feeding_qs = feeding_qs.filter(feeding_date__lte=end_date)

    # 1. Herd Summary
    avg_weight = livestock_qs.aggregate(avg=Avg("weight"))["avg"]
    herd_summary = {
        "total": livestock_qs.count(),
        "active": livestock_qs.filter(status=Livestock.Status.ACTIVE).count(),
        "sold": livestock_qs.filter(status=Livestock.Status.SOLD).count(),
        "deceased": livestock_qs.filter(status=Livestock.Status.DECEASED).count(),
        "male": livestock_qs.filter(sex=Livestock.Sex.MALE).count(),
        "female": livestock_qs.filter(sex=Livestock.Sex.FEMALE).count(),
        "avg_weight": (
            avg_weight.quantize(Decimal("0.01"))
            if avg_weight
            else Decimal("0.00")
        ),
    }
    breed_breakdown = (
        livestock_qs.values("breed")
        .annotate(count=Count("id"), avg_weight=Avg("weight"))
        .order_by("-count", "breed")
    )

    # 2. Breeding Summary
    litter_totals = breeding_qs.aggregate(
        total_born=Sum("litter_size"),
        total_alive=Sum("piglets_alive"),
    )
    total_born = litter_totals["total_born"] or 0
    total_alive = litter_totals["total_alive"] or 0
    survival_rate = (
        round((total_alive / total_born) * 100, 1) if total_born > 0 else None
    )
    breeding_summary = {
        "total": breeding_qs.count(),
        "active": breeding_qs.filter(
            status__in=[
                BreedingRecord.Status.PENDING,
                BreedingRecord.Status.CONFIRMED,
            ]
        ).count(),
        "farrowed": breeding_qs.filter(
            status=BreedingRecord.Status.FARROWED
        ).count(),
        "failed": breeding_qs.filter(
            status=BreedingRecord.Status.FAILED
        ).count(),
        "total_born": total_born,
        "total_alive": total_alive,
        "survival_rate": survival_rate,
    }

    # 3. Financial Summary
    sales_agg = sales_qs.aggregate(
        gross=Sum("sale_price"),
        avg_price=Avg("sale_price"),
        total_weight=Sum("sale_weight"),
    )
    gross_revenue = sales_agg["gross"] or Decimal("0.00")
    paid_revenue = (
        sales_qs.filter(payment_status=SaleRecord.PaymentStatus.PAID)
        .aggregate(total=Sum("sale_price"))["total"]
        or Decimal("0.00")
    )
    unpaid_revenue = gross_revenue - paid_revenue
    health_cost = (
        health_qs.aggregate(total=Sum("cost"))["total"] or Decimal("0.00")
    )
    feeding_agg = feeding_qs.aggregate(
        total_kg=Sum("quantity_kg"),
        total_cost=Sum("cost"),
    )
    feed_cost = feeding_agg["total_cost"] or Decimal("0.00")
    feed_kg = feeding_agg["total_kg"] or Decimal("0.00")
    net_margin = gross_revenue - health_cost - feed_cost

    financial_summary = {
        "sales_count": sales_qs.count(),
        "gross_revenue": gross_revenue,
        "paid_revenue": paid_revenue,
        "unpaid_revenue": unpaid_revenue,
        "avg_sale_price": (
            sales_agg["avg_price"].quantize(Decimal("0.01"))
            if sales_agg["avg_price"]
            else Decimal("0.00")
        ),
        "health_cost": health_cost,
        "feed_cost": feed_cost,
        "total_expenses": health_cost + feed_cost,
        "net_margin": net_margin,
    }

    # 4. Health & Feeding Breakdowns
    health_type_labels = dict(HealthRecord.RecordType.choices)
    health_breakdown = [
        {
            "label": health_type_labels.get(row["record_type"], row["record_type"]),
            "count": row["count"],
            "total_cost": row["total_cost"] or Decimal("0.00"),
        }
        for row in health_qs.values("record_type")
        .annotate(count=Count("id"), total_cost=Sum("cost"))
        .order_by("-count")
    ]

    today = timezone.localdate()
    upcoming_health = health_qs.filter(
        next_due_date__isnull=False,
        next_due_date__lte=today + timedelta(days=30),
    ).order_by("next_due_date")[:10]

    feed_breakdown = (
        feeding_qs.values("feed_type")
        .annotate(
            entries=Count("id"),
            total_kg=Sum("quantity_kg"),
            total_cost=Sum("cost"),
        )
        .order_by("-total_kg")
    )

    return render(
        request,
        "dashboard/reports_summary.html",
        {
            "herd_summary": herd_summary,
            "breed_breakdown": breed_breakdown,
            "breeding_summary": breeding_summary,
            "financial_summary": financial_summary,
            "health_breakdown": health_breakdown,
            "upcoming_health": upcoming_health,
            "feed_kg": feed_kg,
            "feed_breakdown": feed_breakdown,
            "farmers": farmers,
            "selected_farmer": selected_farmer,
            "start_date": start_date.isoformat() if start_date else "",
            "end_date": end_date.isoformat() if end_date else "",
        },
    )


@login_required
def reports_export_csv(request):
    """
    Role-scoped CSV export for Livestock, Breeding, Sales, Health, or Feeding records.
    """
    dataset = request.GET.get("dataset", "livestock").strip().lower()
    valid_datasets = {"livestock", "breeding", "sales", "health", "feeding"}
    if dataset not in valid_datasets:
        messages.error(request, "Invalid export dataset requested.")
        return redirect("reports_summary")

    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = (
        f'attachment; filename="stocktrack_{dataset}.csv"'
    )
    writer = csv.writer(response)

    if dataset == "livestock":
        writer.writerow([
            "Tag Number",
            "Name",
            "Breed",
            "Sex",
            "Birth Date",
            "Weight (kg)",
            "Acquisition Date",
            "Status",
            "Owner",
        ])
        for rec in get_user_livestock(request.user):
            writer.writerow([
                _csv_safe(rec.tag_number),
                _csv_safe(rec.name),
                _csv_safe(rec.breed),
                _csv_safe(rec.get_sex_display()),
                rec.birth_date.isoformat(),
                str(rec.weight),
                rec.acquisition_date.isoformat(),
                _csv_safe(rec.get_status_display()),
                _csv_safe(rec.owner.username),
            ])

    elif dataset == "breeding":
        writer.writerow([
            "Sow Tag",
            "Boar Tag",
            "Breeding Date",
            "Expected Farrowing",
            "Actual Farrowing",
            "Status",
            "Litter Size",
            "Piglets Alive",
            "Owner",
        ])
        for rec in get_user_breedings(request.user):
            writer.writerow([
                _csv_safe(rec.sow.tag_number),
                _csv_safe(rec.boar.tag_number if rec.boar else "External/AI"),
                rec.breeding_date.isoformat(),
                rec.expected_farrowing_date.isoformat(),
                rec.actual_farrowing_date.isoformat()
                if rec.actual_farrowing_date
                else "",
                _csv_safe(rec.get_status_display()),
                "" if rec.litter_size is None else rec.litter_size,
                "" if rec.piglets_alive is None else rec.piglets_alive,
                _csv_safe(rec.sow.owner.username),
            ])

    elif dataset == "sales":
        writer.writerow([
            "Tag Number",
            "Name",
            "Buyer Name",
            "Buyer Contact",
            "Sale Date",
            "Sale Weight (kg)",
            "Sale Price (PHP)",
            "Price per kg",
            "Payment Status",
            "Owner",
        ])
        for rec in get_user_sales(request.user):
            writer.writerow([
                _csv_safe(rec.livestock.tag_number),
                _csv_safe(rec.livestock.name),
                _csv_safe(rec.buyer_name),
                _csv_safe(rec.buyer_contact),
                rec.sale_date.isoformat(),
                str(rec.sale_weight),
                str(rec.sale_price),
                str(rec.price_per_kg),
                _csv_safe(rec.get_payment_status_display()),
                _csv_safe(rec.livestock.owner.username),
            ])

    elif dataset == "health":
        writer.writerow([
            "Tag Number",
            "Record Type",
            "Title",
            "Medication",
            "Veterinarian",
            "Record Date",
            "Next Due Date",
            "Cost (PHP)",
            "Status",
            "Owner",
        ])
        for rec in get_user_health_records(request.user):
            writer.writerow([
                _csv_safe(rec.livestock.tag_number),
                _csv_safe(rec.get_record_type_display()),
                _csv_safe(rec.title),
                _csv_safe(rec.medication),
                _csv_safe(rec.veterinarian),
                rec.record_date.isoformat(),
                rec.next_due_date.isoformat() if rec.next_due_date else "",
                str(rec.cost),
                _csv_safe(rec.get_status_display()),
                _csv_safe(rec.livestock.owner.username),
            ])

    elif dataset == "feeding":
        writer.writerow([
            "Tag Number",
            "Feeding Date",
            "Feeding Time",
            "Feed Type",
            "Quantity (kg)",
            "Cost (PHP)",
            "Owner",
        ])
        for rec in get_user_feeding_records(request.user):
            writer.writerow([
                _csv_safe(rec.livestock.tag_number),
                rec.feeding_date.isoformat(),
                _csv_safe(rec.get_feeding_time_display()),
                _csv_safe(rec.feed_type),
                str(rec.quantity_kg),
                str(rec.cost),
                _csv_safe(rec.livestock.owner.username),
            ])

    return response
