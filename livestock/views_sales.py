from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Avg, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render

from accounts.models import CustomUser
from dashboard.models import ActivityLog, log_activity
from .forms import SaleRecordForm
from .models import Livestock, SaleRecord
from .views import get_user_livestock


def get_user_sales(user):
    if user.role == CustomUser.Role.ADMIN:
        return SaleRecord.objects.select_related(
            "livestock", "livestock__owner", "recorded_by"
        ).all()

    if user.role == CustomUser.Role.FARMER:
        return SaleRecord.objects.select_related(
            "livestock", "livestock__owner", "recorded_by"
        ).filter(livestock__owner=user)

    raise PermissionDenied("You are not allowed to access sales records.")


@login_required
def sale_list(request):
    base_sales = get_user_sales(request.user)
    sales = base_sales

    search_query = request.GET.get("search", "").strip()
    payment_filter = request.GET.get("payment_status", "").strip().upper()

    if search_query:
        sales = sales.filter(
            Q(livestock__tag_number__icontains=search_query)
            | Q(livestock__name__icontains=search_query)
            | Q(buyer_name__icontains=search_query)
            | Q(buyer_contact__icontains=search_query)
        )

    if payment_filter in SaleRecord.PaymentStatus.values:
        sales = sales.filter(payment_status=payment_filter)
    else:
        payment_filter = ""

    totals = base_sales.aggregate(
        gross_revenue=Sum("sale_price"),
        avg_price=Avg("sale_price"),
    )
    paid_revenue = (
        base_sales.filter(payment_status=SaleRecord.PaymentStatus.PAID)
        .aggregate(total=Sum("sale_price"))["total"]
        or Decimal("0.00")
    )
    unpaid_count = base_sales.exclude(
        payment_status=SaleRecord.PaymentStatus.PAID
    ).count()

    summary = {
        "total_sales": base_sales.count(),
        "gross_revenue": totals["gross_revenue"] or Decimal("0.00"),
        "paid_revenue": paid_revenue,
        "avg_price": (
            totals["avg_price"].quantize(Decimal("0.01"))
            if totals["avg_price"]
            else Decimal("0.00")
        ),
        "unpaid_count": unpaid_count,
    }

    return render(
        request,
        "livestock/sale_list.html",
        {
            "sales": sales,
            "search_query": search_query,
            "payment_filter": payment_filter,
            "payment_choices": SaleRecord.PaymentStatus.choices,
            "summary": summary,
        },
    )


@login_required
def sale_create(request):
    get_user_sales(request.user)

    initial = {}
    livestock_id = request.GET.get("livestock")
    if livestock_id and livestock_id.isdigit():
        pig = get_user_livestock(request.user).filter(
            pk=int(livestock_id),
            status=Livestock.Status.ACTIVE,
            sale_record__isnull=True,
        ).first()
        if pig:
            initial["livestock"] = pig
            initial["sale_weight"] = pig.weight

    if request.method == "POST":
        form = SaleRecordForm(request.POST, user=request.user)
        if form.is_valid():
            with transaction.atomic():
                sale = form.save(commit=False)
                sale.recorded_by = request.user
                sale.save()

                pig = sale.livestock
                pig.status = Livestock.Status.SOLD
                pig.save(update_fields=["status", "updated_at"])

                log_activity(
                    request.user,
                    ActivityLog.Action.CREATE,
                    ActivityLog.Module.SALES,
                    str(sale),
                    f"Sold {pig.tag_number} for PHP {sale.sale_price} ({sale.get_payment_status_display()}); livestock status updated to Sold.",
                )

            messages.success(
                request,
                f"Sale recorded for {sale.livestock.tag_number} and livestock status updated to Sold!",
            )
            return redirect("sale_list")
    else:
        form = SaleRecordForm(user=request.user, initial=initial)

    return render(
        request,
        "livestock/sale_form.html",
        {
            "form": form,
            "page_title": "Record Livestock Sale",
            "button_text": "Record Sale",
        },
    )


@login_required
def sale_update(request, pk):
    sale = get_object_or_404(get_user_sales(request.user), pk=pk)

    if request.method == "POST":
        form = SaleRecordForm(
            request.POST,
            instance=sale,
            user=request.user,
        )
        if form.is_valid():
            with transaction.atomic():
                updated = form.save()
                log_activity(
                    request.user,
                    ActivityLog.Action.UPDATE,
                    ActivityLog.Module.SALES,
                    str(updated),
                    f"Updated sale for {updated.livestock.tag_number}: PHP {updated.sale_price} ({updated.get_payment_status_display()}).",
                )
            messages.success(
                request,
                "Sale record successfully updated!",
            )
            return redirect("sale_list")
    else:
        form = SaleRecordForm(instance=sale, user=request.user)

    return render(
        request,
        "livestock/sale_form.html",
        {
            "form": form,
            "page_title": "Update Sale Record",
            "button_text": "Save Changes",
        },
    )


@login_required
def sale_delete(request, pk):
    sale = get_object_or_404(get_user_sales(request.user), pk=pk)

    if request.method == "POST":
        with transaction.atomic():
            pig = sale.livestock
            label = str(sale)
            sale.delete()
            if pig.status == Livestock.Status.SOLD:
                pig.status = Livestock.Status.ACTIVE
                pig.save(update_fields=["status", "updated_at"])
            log_activity(
                request.user,
                ActivityLog.Action.DELETE,
                ActivityLog.Module.SALES,
                label,
                f"Deleted sale record and restored {pig.tag_number} status to Active.",
            )
        messages.success(
            request,
            f"Sale record deleted and {pig.tag_number} restored to Active status!",
        )
        return redirect("sale_list")

    return render(
        request,
        "livestock/sale_confirm_delete.html",
        {"sale": sale},
    )
