from django.contrib import admin
from .models import (
    BreedingRecord,
    FeedingRecord,
    HealthRecord,
    Livestock,
    SaleRecord,
)


@admin.register(Livestock)
class LivestockAdmin(admin.ModelAdmin):

    list_display = (
        "tag_number",
        "name",
        "breed",
        "sex",
        "weight",
        "status",
        "owner",
        "created_at",
    )

    list_filter = (
        "breed",
        "sex",
        "status",
    )

    search_fields = (
        "tag_number",
        "name",
        "breed",
        "owner__username",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )


@admin.register(BreedingRecord)
class BreedingRecordAdmin(admin.ModelAdmin):

    list_display = (
        "sow",
        "boar",
        "breeding_date",
        "expected_farrowing_date",
        "actual_farrowing_date",
        "status",
        "litter_size",
        "piglets_alive",
    )

    list_filter = (
        "status",
        "breeding_date",
    )

    search_fields = (
        "sow__tag_number",
        "sow__name",
        "boar__tag_number",
        "boar__name",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )


@admin.register(SaleRecord)
class SaleRecordAdmin(admin.ModelAdmin):

    list_display = (
        "livestock",
        "buyer_name",
        "sale_date",
        "sale_weight",
        "sale_price",
        "payment_status",
    )

    list_filter = (
        "payment_status",
        "sale_date",
    )

    search_fields = (
        "livestock__tag_number",
        "livestock__name",
        "buyer_name",
        "buyer_contact",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )


@admin.register(HealthRecord)
class HealthRecordAdmin(admin.ModelAdmin):

    list_display = (
        "livestock",
        "record_type",
        "title",
        "record_date",
        "next_due_date",
        "status",
        "cost",
    )

    list_filter = (
        "record_type",
        "status",
        "record_date",
    )

    search_fields = (
        "livestock__tag_number",
        "livestock__name",
        "title",
        "medication",
        "veterinarian",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )


@admin.register(FeedingRecord)
class FeedingRecordAdmin(admin.ModelAdmin):

    list_display = (
        "livestock",
        "feeding_date",
        "feeding_time",
        "feed_type",
        "quantity_kg",
        "cost",
    )

    list_filter = (
        "feeding_time",
        "feeding_date",
    )

    search_fields = (
        "livestock__tag_number",
        "livestock__name",
        "feed_type",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )
