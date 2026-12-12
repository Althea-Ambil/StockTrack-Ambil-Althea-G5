from datetime import timedelta
from decimal import Decimal

from django import forms
from django.db.models import Q
from django.utils import timezone

from accounts.models import CustomUser
from .models import (
    BreedingRecord,
    FeedingRecord,
    HealthRecord,
    Livestock,
    SaleRecord,
)


def _accessible_livestock(user):
    if user is None:
        return Livestock.objects.select_related("owner").all()
    if user.role == CustomUser.Role.ADMIN:
        return Livestock.objects.select_related("owner").all()
    if user.role == CustomUser.Role.FARMER:
        return Livestock.objects.select_related("owner").filter(owner=user)
    return Livestock.objects.none()


class LivestockForm(forms.ModelForm):

    class Meta:
        model = Livestock

        fields = [
            "tag_number",
            "name",
            "breed",
            "sex",
            "birth_date",
            "weight",
            "acquisition_date",
            "status",
        ]

        widgets = {
            "tag_number": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Example: PIG-001",
            }),
            "name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter pig name",
            }),
            "breed": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Example: Large White",
            }),
            "sex": forms.Select(attrs={
                "class": "form-select",
            }),
            "birth_date": forms.DateInput(attrs={
                "class": "form-control",
                "type": "date",
            }),
            "weight": forms.NumberInput(attrs={
                "class": "form-control",
                "placeholder": "Enter weight in kilograms",
                "step": "0.01",
                "min": "0.01",
            }),
            "acquisition_date": forms.DateInput(attrs={
                "class": "form-control",
                "type": "date",
            }),
            "status": forms.Select(attrs={
                "class": "form-select",
            }),
        }

    def clean_tag_number(self):
        tag_number = self.cleaned_data.get("tag_number", "").strip().upper()

        if not tag_number:
            raise forms.ValidationError(
                "Livestock tag number is required."
            )

        existing = Livestock.objects.filter(
            tag_number__iexact=tag_number
        ).exclude(pk=self.instance.pk)

        if existing.exists():
            raise forms.ValidationError(
                "This livestock tag number is already registered."
            )

        return tag_number

    def clean_name(self):
        name = self.cleaned_data.get("name", "").strip()

        if not name:
            raise forms.ValidationError(
                "Livestock name is required."
            )

        return name

    def clean_breed(self):
        breed = self.cleaned_data.get("breed", "").strip()

        if not breed:
            raise forms.ValidationError(
                "Livestock breed is required."
            )

        return breed

    def clean_weight(self):
        weight = self.cleaned_data.get("weight")

        if weight is None:
            return weight

        if weight <= 0:
            raise forms.ValidationError(
                "Weight must be greater than zero."
            )

        return weight

    def clean(self):
        cleaned_data = super().clean()

        birth_date = cleaned_data.get("birth_date")
        acquisition_date = cleaned_data.get("acquisition_date")

        today = timezone.localdate()

        if birth_date and birth_date > today:
            self.add_error(
                "birth_date",
                "Birth date cannot be in the future."
            )

        if acquisition_date and acquisition_date > today:
            self.add_error(
                "acquisition_date",
                "Acquisition date cannot be in the future."
            )

        if birth_date and acquisition_date:
            if acquisition_date < birth_date:
                self.add_error(
                    "acquisition_date",
                    "Acquisition date cannot be earlier than birth date."
                )

        return cleaned_data


class BreedingRecordForm(forms.ModelForm):

    expected_farrowing_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={
            "class": "form-control",
            "type": "date",
        }),
        help_text=(
            "Optional: leave blank to auto-calculate "
            "(114 days gestation from breeding date)."
        ),
    )

    class Meta:
        model = BreedingRecord
        fields = [
            "sow",
            "boar",
            "breeding_date",
            "expected_farrowing_date",
            "status",
            "actual_farrowing_date",
            "litter_size",
            "piglets_alive",
            "notes",
        ]
        widgets = {
            "sow": forms.Select(attrs={"class": "form-select"}),
            "boar": forms.Select(attrs={"class": "form-select"}),
            "breeding_date": forms.DateInput(attrs={
                "class": "form-control",
                "type": "date",
            }),
            "status": forms.Select(attrs={"class": "form-select"}),
            "actual_farrowing_date": forms.DateInput(attrs={
                "class": "form-control",
                "type": "date",
            }),
            "litter_size": forms.NumberInput(attrs={
                "class": "form-control",
                "min": "0",
                "placeholder": "Total piglets born (optional)",
            }),
            "piglets_alive": forms.NumberInput(attrs={
                "class": "form-control",
                "min": "0",
                "placeholder": "Piglets born alive (optional)",
            }),
            "notes": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Breeding observations, AI batch, or farrowing notes",
            }),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        base_qs = _accessible_livestock(user)

        sow_filter = Q(sex=Livestock.Sex.FEMALE, status=Livestock.Status.ACTIVE)
        boar_filter = Q(sex=Livestock.Sex.MALE, status=Livestock.Status.ACTIVE)

        if self.instance and self.instance.pk:
            sow_filter |= Q(pk=self.instance.sow_id)
            if self.instance.boar_id:
                boar_filter |= Q(pk=self.instance.boar_id)

        self.fields["sow"].queryset = base_qs.filter(sow_filter).order_by("tag_number")
        self.fields["boar"].queryset = base_qs.filter(boar_filter).order_by("tag_number")
        self.fields["boar"].required = False
        self.fields["boar"].empty_label = "External Boar / Artificial Insemination"

    def clean(self):
        cleaned_data = super().clean()

        sow = cleaned_data.get("sow")
        boar = cleaned_data.get("boar")
        breeding_date = cleaned_data.get("breeding_date")
        expected_farrowing_date = cleaned_data.get("expected_farrowing_date")
        actual_farrowing_date = cleaned_data.get("actual_farrowing_date")
        status = cleaned_data.get("status")
        litter_size = cleaned_data.get("litter_size")
        piglets_alive = cleaned_data.get("piglets_alive")

        today = timezone.localdate()

        if sow:
            if sow.sex != Livestock.Sex.FEMALE:
                self.add_error("sow", "Selected sow must be a female pig.")
            if not self.instance.pk and sow.status != Livestock.Status.ACTIVE:
                self.add_error("sow", "Only active sows can be bred.")
            if (
                self.user
                and self.user.role == CustomUser.Role.FARMER
                and sow.owner_id != self.user.pk
            ):
                self.add_error("sow", "You can only breed your own livestock.")

        if boar:
            if boar.sex != Livestock.Sex.MALE:
                self.add_error("boar", "Selected boar must be a male pig.")
            if sow and boar.pk == sow.pk:
                self.add_error("boar", "Sow and boar cannot be the same animal.")
            if not self.instance.pk and boar.status != Livestock.Status.ACTIVE:
                self.add_error("boar", "Only active boars can be used for breeding.")
            if (
                self.user
                and self.user.role == CustomUser.Role.FARMER
                and boar.owner_id != self.user.pk
            ):
                self.add_error("boar", "You can only select your own boar.")

        if breeding_date:
            if breeding_date > today:
                self.add_error(
                    "breeding_date",
                    "Breeding date cannot be in the future.",
                )
            if sow and breeding_date < sow.birth_date:
                self.add_error(
                    "breeding_date",
                    "Breeding date cannot be earlier than the sow's birth date.",
                )
            if boar and breeding_date < boar.birth_date:
                self.add_error(
                    "breeding_date",
                    "Breeding date cannot be earlier than the boar's birth date.",
                )

            if not expected_farrowing_date:
                expected_farrowing_date = breeding_date + timedelta(
                    days=BreedingRecord.GESTATION_DAYS
                )
                cleaned_data["expected_farrowing_date"] = expected_farrowing_date
            elif expected_farrowing_date < breeding_date:
                self.add_error(
                    "expected_farrowing_date",
                    "Expected farrowing date cannot be earlier than breeding date.",
                )

        if actual_farrowing_date:
            if actual_farrowing_date > today:
                self.add_error(
                    "actual_farrowing_date",
                    "Actual farrowing date cannot be in the future.",
                )
            if breeding_date and actual_farrowing_date < breeding_date:
                self.add_error(
                    "actual_farrowing_date",
                    "Actual farrowing date cannot be earlier than breeding date.",
                )

        if status == BreedingRecord.Status.FARROWED and not actual_farrowing_date:
            self.add_error(
                "actual_farrowing_date",
                "Actual farrowing date is required when status is Farrowed.",
            )

        if piglets_alive is not None and litter_size is None:
            self.add_error(
                "litter_size",
                "Total litter size is required when piglets alive is provided.",
            )

        if (
            litter_size is not None
            and piglets_alive is not None
            and piglets_alive > litter_size
        ):
            self.add_error(
                "piglets_alive",
                "Piglets alive cannot exceed total litter size.",
            )

        return cleaned_data


class SaleRecordForm(forms.ModelForm):

    class Meta:
        model = SaleRecord
        fields = [
            "livestock",
            "buyer_name",
            "buyer_contact",
            "sale_date",
            "sale_weight",
            "sale_price",
            "payment_status",
            "notes",
        ]
        widgets = {
            "livestock": forms.Select(attrs={"class": "form-select"}),
            "buyer_name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter buyer full name or business",
            }),
            "buyer_contact": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Phone number or email (optional)",
            }),
            "sale_date": forms.DateInput(attrs={
                "class": "form-control",
                "type": "date",
            }),
            "sale_weight": forms.NumberInput(attrs={
                "class": "form-control",
                "step": "0.01",
                "min": "0.01",
                "placeholder": "Weight at sale (kg)",
            }),
            "sale_price": forms.NumberInput(attrs={
                "class": "form-control",
                "step": "0.01",
                "min": "0.01",
                "placeholder": "Total sale price (PHP)",
            }),
            "payment_status": forms.Select(attrs={"class": "form-select"}),
            "notes": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Receipt reference, payment terms, or delivery notes",
            }),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        base_qs = _accessible_livestock(user)

        if self.instance and self.instance.pk:
            self.fields["livestock"].queryset = base_qs.filter(
                pk=self.instance.livestock_id
            )
            self.fields["livestock"].disabled = True
        else:
            self.fields["livestock"].queryset = (
                base_qs.filter(
                    status=Livestock.Status.ACTIVE,
                    sale_record__isnull=True,
                ).order_by("tag_number")
            )

    def clean_buyer_name(self):
        buyer_name = self.cleaned_data.get("buyer_name", "").strip()
        if not buyer_name:
            raise forms.ValidationError("Buyer name is required.")
        return buyer_name

    def clean_buyer_contact(self):
        return self.cleaned_data.get("buyer_contact", "").strip()

    def clean_sale_weight(self):
        weight = self.cleaned_data.get("sale_weight")
        if weight is not None and weight <= 0:
            raise forms.ValidationError("Sale weight must be greater than zero.")
        return weight

    def clean_sale_price(self):
        price = self.cleaned_data.get("sale_price")
        if price is not None and price <= 0:
            raise forms.ValidationError("Sale price must be greater than zero.")
        return price

    def clean(self):
        cleaned_data = super().clean()

        livestock = cleaned_data.get("livestock")
        if not livestock and self.instance and self.instance.pk:
            livestock = self.instance.livestock

        sale_date = cleaned_data.get("sale_date")
        today = timezone.localdate()

        if livestock and not self.instance.pk:
            if livestock.status != Livestock.Status.ACTIVE:
                self.add_error(
                    "livestock",
                    "Only active livestock can be sold.",
                )
            if SaleRecord.objects.filter(livestock=livestock).exists():
                self.add_error(
                    "livestock",
                    "This livestock record already has a sale transaction.",
                )
            if (
                self.user
                and self.user.role == CustomUser.Role.FARMER
                and livestock.owner_id != self.user.pk
            ):
                self.add_error(
                    "livestock",
                    "You can only sell your own livestock.",
                )

        if sale_date:
            if sale_date > today:
                self.add_error("sale_date", "Sale date cannot be in the future.")
            if livestock and sale_date < livestock.birth_date:
                self.add_error(
                    "sale_date",
                    "Sale date cannot be earlier than the animal's birth date.",
                )
            if livestock and sale_date < livestock.acquisition_date:
                self.add_error(
                    "sale_date",
                    "Sale date cannot be earlier than the animal's acquisition date.",
                )

        return cleaned_data


class HealthRecordForm(forms.ModelForm):

    class Meta:
        model = HealthRecord
        fields = [
            "livestock",
            "record_type",
            "record_date",
            "title",
            "medication",
            "veterinarian",
            "cost",
            "next_due_date",
            "status",
            "notes",
        ]
        widgets = {
            "livestock": forms.Select(attrs={"class": "form-select"}),
            "record_type": forms.Select(attrs={"class": "form-select"}),
            "record_date": forms.DateInput(attrs={
                "class": "form-control",
                "type": "date",
            }),
            "title": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Example: Classical Swine Fever Vaccination",
            }),
            "medication": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Vaccine / medicine and dosage (optional)",
            }),
            "veterinarian": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Attending veterinarian or technician (optional)",
            }),
            "cost": forms.NumberInput(attrs={
                "class": "form-control",
                "step": "0.01",
                "min": "0.00",
                "placeholder": "0.00",
            }),
            "next_due_date": forms.DateInput(attrs={
                "class": "form-control",
                "type": "date",
            }),
            "status": forms.Select(attrs={"class": "form-select"}),
            "notes": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Symptoms, dosage schedule, or follow-up instructions",
            }),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.fields["livestock"].queryset = _accessible_livestock(user).order_by(
            "tag_number"
        )
        self.fields["next_due_date"].required = False

    def clean_title(self):
        title = self.cleaned_data.get("title", "").strip()
        if not title:
            raise forms.ValidationError("Health record title is required.")
        return title

    def clean_medication(self):
        return self.cleaned_data.get("medication", "").strip()

    def clean_veterinarian(self):
        return self.cleaned_data.get("veterinarian", "").strip()

    def clean_cost(self):
        cost = self.cleaned_data.get("cost")
        if cost is None:
            return Decimal("0.00")
        if cost < 0:
            raise forms.ValidationError("Cost cannot be negative.")
        return cost

    def clean(self):
        cleaned_data = super().clean()

        livestock = cleaned_data.get("livestock")
        record_date = cleaned_data.get("record_date")
        next_due_date = cleaned_data.get("next_due_date")
        today = timezone.localdate()

        if (
            livestock
            and self.user
            and self.user.role == CustomUser.Role.FARMER
            and livestock.owner_id != self.user.pk
        ):
            self.add_error(
                "livestock",
                "You can only add health records for your own livestock.",
            )

        if record_date:
            if record_date > today:
                self.add_error(
                    "record_date",
                    "Record date cannot be in the future.",
                )
            if livestock and record_date < livestock.birth_date:
                self.add_error(
                    "record_date",
                    "Record date cannot be earlier than the animal's birth date.",
                )

        if record_date and next_due_date and next_due_date < record_date:
            self.add_error(
                "next_due_date",
                "Next due date cannot be earlier than the record date.",
            )

        return cleaned_data


class FeedingRecordForm(forms.ModelForm):

    class Meta:
        model = FeedingRecord
        fields = [
            "livestock",
            "feeding_date",
            "feeding_time",
            "feed_type",
            "quantity_kg",
            "cost",
            "notes",
        ]
        widgets = {
            "livestock": forms.Select(attrs={"class": "form-select"}),
            "feeding_date": forms.DateInput(attrs={
                "class": "form-control",
                "type": "date",
            }),
            "feeding_time": forms.Select(attrs={"class": "form-select"}),
            "feed_type": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Example: Grower Pellets, Starter Mash",
            }),
            "quantity_kg": forms.NumberInput(attrs={
                "class": "form-control",
                "step": "0.01",
                "min": "0.01",
                "placeholder": "Quantity in kilograms",
            }),
            "cost": forms.NumberInput(attrs={
                "class": "form-control",
                "step": "0.01",
                "min": "0.00",
                "placeholder": "0.00",
            }),
            "notes": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Ration notes, supplements, or appetite observations",
            }),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.fields["livestock"].queryset = _accessible_livestock(user).order_by(
            "tag_number"
        )

    def clean_feed_type(self):
        feed_type = self.cleaned_data.get("feed_type", "").strip()
        if not feed_type:
            raise forms.ValidationError("Feed type is required.")
        return feed_type

    def clean_quantity_kg(self):
        quantity = self.cleaned_data.get("quantity_kg")
        if quantity is not None and quantity <= 0:
            raise forms.ValidationError("Feed quantity must be greater than zero.")
        return quantity

    def clean_cost(self):
        cost = self.cleaned_data.get("cost")
        if cost is None:
            return Decimal("0.00")
        if cost < 0:
            raise forms.ValidationError("Feed cost cannot be negative.")
        return cost

    def clean(self):
        cleaned_data = super().clean()

        livestock = cleaned_data.get("livestock")
        feeding_date = cleaned_data.get("feeding_date")
        today = timezone.localdate()

        if (
            livestock
            and self.user
            and self.user.role == CustomUser.Role.FARMER
            and livestock.owner_id != self.user.pk
        ):
            self.add_error(
                "livestock",
                "You can only add feeding records for your own livestock.",
            )

        if feeding_date:
            if feeding_date > today:
                self.add_error(
                    "feeding_date",
                    "Feeding date cannot be in the future.",
                )
            if livestock and feeding_date < livestock.birth_date:
                self.add_error(
                    "feeding_date",
                    "Feeding date cannot be earlier than the animal's birth date.",
                )

        return cleaned_data
