from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class Livestock(models.Model):

    class Sex(models.TextChoices):
        MALE = "MALE", "Male"
        FEMALE = "FEMALE", "Female"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        SOLD = "SOLD", "Sold"
        DECEASED = "DECEASED", "Deceased"

    tag_number = models.CharField(
        max_length=30,
        unique=True
    )

    name = models.CharField(
        max_length=100
    )

    breed = models.CharField(
        max_length=100
    )

    sex = models.CharField(
        max_length=10,
        choices=Sex.choices
    )

    birth_date = models.DateField()

    weight = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(0.01)]
    )

    acquisition_date = models.DateField()

    status = models.CharField(
        max_length=15,
        choices=Status.choices,
        default=Status.ACTIVE
    )

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="livestock_records"
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(weight__gt=0),
                name="livestock_weight_positive"
            ),
            models.CheckConstraint(
                condition=models.Q(sex__in=["MALE", "FEMALE"]),
                name="livestock_valid_sex"
            ),
            models.CheckConstraint(
                condition=models.Q(
                    status__in=["ACTIVE", "SOLD", "DECEASED"]
                ),
                name="livestock_valid_status"
            ),
        ]

    def __str__(self):
        return f"{self.tag_number} - {self.name}"


class BreedingRecord(models.Model):

    GESTATION_DAYS = 114

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        CONFIRMED = "CONFIRMED", "Confirmed Pregnant"
        FARROWED = "FARROWED", "Farrowed"
        FAILED = "FAILED", "Failed / Unsuccessful"

    sow = models.ForeignKey(
        Livestock,
        on_delete=models.CASCADE,
        related_name="sow_breedings",
    )

    boar = models.ForeignKey(
        Livestock,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="boar_breedings",
    )

    breeding_date = models.DateField()
    expected_farrowing_date = models.DateField()
    actual_farrowing_date = models.DateField(null=True, blank=True)

    status = models.CharField(
        max_length=15,
        choices=Status.choices,
        default=Status.PENDING,
    )

    litter_size = models.PositiveIntegerField(null=True, blank=True)
    piglets_alive = models.PositiveIntegerField(null=True, blank=True)
    notes = models.TextField(blank=True)

    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recorded_breedings",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-breeding_date", "-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    status__in=["PENDING", "CONFIRMED", "FARROWED", "FAILED"]
                ),
                name="breeding_valid_status",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    expected_farrowing_date__gte=models.F("breeding_date")
                ),
                name="breeding_expected_after_date",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(actual_farrowing_date__isnull=True)
                    | models.Q(
                        actual_farrowing_date__gte=models.F("breeding_date")
                    )
                ),
                name="breeding_actual_after_date",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(piglets_alive__isnull=True)
                    | models.Q(litter_size__isnull=True)
                    | models.Q(piglets_alive__lte=models.F("litter_size"))
                ),
                name="breeding_alive_lte_litter",
            ),
        ]

    @property
    def days_until_farrowing(self):
        if self.status not in (self.Status.PENDING, self.Status.CONFIRMED):
            return None
        return (self.expected_farrowing_date - timezone.localdate()).days

    def __str__(self):
        boar_label = self.boar.tag_number if self.boar else "External/AI"
        return f"{self.sow.tag_number} x {boar_label} ({self.breeding_date})"


class SaleRecord(models.Model):

    class PaymentStatus(models.TextChoices):
        PAID = "PAID", "Paid"
        PENDING = "PENDING", "Pending"
        PARTIAL = "PARTIAL", "Partial"

    livestock = models.OneToOneField(
        Livestock,
        on_delete=models.CASCADE,
        related_name="sale_record",
    )

    buyer_name = models.CharField(max_length=150)
    buyer_contact = models.CharField(max_length=50, blank=True)
    sale_date = models.DateField()

    sale_weight = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )

    sale_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )

    payment_status = models.CharField(
        max_length=15,
        choices=PaymentStatus.choices,
        default=PaymentStatus.PAID,
    )

    notes = models.TextField(blank=True)

    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recorded_sales",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-sale_date", "-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(sale_weight__gt=0),
                name="sale_weight_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(sale_price__gt=0),
                name="sale_price_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    payment_status__in=["PAID", "PENDING", "PARTIAL"]
                ),
                name="sale_valid_payment_status",
            ),
        ]

    @property
    def price_per_kg(self):
        if self.sale_weight and self.sale_weight > 0:
            return (self.sale_price / self.sale_weight).quantize(Decimal("0.01"))
        return Decimal("0.00")

    def __str__(self):
        return f"Sale: {self.livestock.tag_number} to {self.buyer_name}"


class HealthRecord(models.Model):

    class RecordType(models.TextChoices):
        VACCINATION = "VACCINATION", "Vaccination"
        TREATMENT = "TREATMENT", "Treatment / Medication"
        CHECKUP = "CHECKUP", "Veterinary Checkup"
        DEWORMING = "DEWORMING", "Deworming"
        ILLNESS = "ILLNESS", "Illness / Injury"

    class HealthStatus(models.TextChoices):
        COMPLETED = "COMPLETED", "Completed"
        ONGOING = "ONGOING", "Ongoing Treatment"
        FOLLOW_UP = "FOLLOW_UP", "Follow-Up Needed"

    livestock = models.ForeignKey(
        Livestock,
        on_delete=models.CASCADE,
        related_name="health_records",
    )

    record_type = models.CharField(
        max_length=20,
        choices=RecordType.choices,
        default=RecordType.CHECKUP,
    )

    record_date = models.DateField()
    title = models.CharField(max_length=150)
    medication = models.CharField(max_length=150, blank=True)
    veterinarian = models.CharField(max_length=120, blank=True)

    cost = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )

    next_due_date = models.DateField(null=True, blank=True)

    status = models.CharField(
        max_length=15,
        choices=HealthStatus.choices,
        default=HealthStatus.COMPLETED,
    )

    notes = models.TextField(blank=True)

    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recorded_health_records",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-record_date", "-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(cost__gte=0),
                name="health_cost_non_negative",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    record_type__in=[
                        "VACCINATION",
                        "TREATMENT",
                        "CHECKUP",
                        "DEWORMING",
                        "ILLNESS",
                    ]
                ),
                name="health_valid_record_type",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    status__in=["COMPLETED", "ONGOING", "FOLLOW_UP"]
                ),
                name="health_valid_status",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(next_due_date__isnull=True)
                    | models.Q(next_due_date__gte=models.F("record_date"))
                ),
                name="health_next_due_after_record",
            ),
        ]

    @property
    def is_overdue(self):
        return bool(
            self.next_due_date and self.next_due_date < timezone.localdate()
        )

    def __str__(self):
        return f"{self.livestock.tag_number} - {self.title} ({self.record_date})"


class FeedingRecord(models.Model):

    class FeedingTime(models.TextChoices):
        MORNING = "MORNING", "Morning"
        AFTERNOON = "AFTERNOON", "Afternoon"
        EVENING = "EVENING", "Evening"
        DAILY_TOTAL = "DAILY_TOTAL", "Daily Total"

    livestock = models.ForeignKey(
        Livestock,
        on_delete=models.CASCADE,
        related_name="feeding_records",
    )

    feeding_date = models.DateField()
    feed_type = models.CharField(max_length=120)

    quantity_kg = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )

    cost = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )

    feeding_time = models.CharField(
        max_length=15,
        choices=FeedingTime.choices,
        default=FeedingTime.MORNING,
    )

    notes = models.TextField(blank=True)

    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recorded_feedings",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-feeding_date", "-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity_kg__gt=0),
                name="feeding_quantity_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(cost__gte=0),
                name="feeding_cost_non_negative",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    feeding_time__in=[
                        "MORNING",
                        "AFTERNOON",
                        "EVENING",
                        "DAILY_TOTAL",
                    ]
                ),
                name="feeding_valid_time",
            ),
        ]

    def __str__(self):
        return (
            f"{self.livestock.tag_number} - {self.feed_type} "
            f"({self.quantity_kg} kg on {self.feeding_date})"
        )
