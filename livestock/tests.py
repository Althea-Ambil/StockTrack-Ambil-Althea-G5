from datetime import date, timedelta
from decimal import Decimal

from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import CustomUser
from dashboard.models import ActivityLog
from .forms import (
    BreedingRecordForm,
    FeedingRecordForm,
    HealthRecordForm,
    LivestockForm,
    SaleRecordForm,
)
from .models import (
    BreedingRecord,
    FeedingRecord,
    HealthRecord,
    Livestock,
    SaleRecord,
)


class LivestockFormTests(TestCase):

    def setUp(self):
        self.valid_data = {
            "tag_number": "PIG-001",
            "name": "Bacon",
            "breed": "Large White",
            "sex": Livestock.Sex.MALE,
            "birth_date": date(2024, 1, 1),
            "weight": Decimal("25.50"),
            "acquisition_date": date(2024, 2, 1),
            "status": Livestock.Status.ACTIVE,
        }

    def test_valid_livestock_form(self):
        form = LivestockForm(data=self.valid_data)
        self.assertTrue(form.is_valid())

    def test_required_fields_cannot_be_empty(self):
        data = self.valid_data.copy()
        data["name"] = ""

        form = LivestockForm(data=data)
        self.assertFalse(form.is_valid())
        self.assertIn("name", form.errors)

    def test_zero_weight_is_invalid(self):
        data = self.valid_data.copy()
        data["weight"] = "0"

        form = LivestockForm(data=data)
        self.assertFalse(form.is_valid())
        self.assertIn("weight", form.errors)

    def test_future_birth_date_is_invalid(self):
        data = self.valid_data.copy()
        data["birth_date"] = timezone.localdate() + timedelta(days=1)

        form = LivestockForm(data=data)
        self.assertFalse(form.is_valid())
        self.assertIn("birth_date", form.errors)

    def test_acquisition_before_birth_is_invalid(self):
        data = self.valid_data.copy()
        data["birth_date"] = date(2024, 5, 1)
        data["acquisition_date"] = date(2024, 4, 1)

        form = LivestockForm(data=data)
        self.assertFalse(form.is_valid())
        self.assertIn("acquisition_date", form.errors)


class LivestockAccessTests(TestCase):

    def setUp(self):
        self.farmer = CustomUser.objects.create_user(
            username="farmer1",
            email="farmer1@example.com",
            password="TestPassword123!",
            role=CustomUser.Role.FARMER,
        )

        self.other_farmer = CustomUser.objects.create_user(
            username="farmer2",
            email="farmer2@example.com",
            password="TestPassword123!",
            role=CustomUser.Role.FARMER,
        )

        self.admin = CustomUser.objects.create_user(
            username="admin1",
            email="admin1@example.com",
            password="TestPassword123!",
            role=CustomUser.Role.ADMIN,
        )

        self.livestock = Livestock.objects.create(
            tag_number="PIG-100",
            name="Bacon",
            breed="Large White",
            sex=Livestock.Sex.MALE,
            birth_date=date(2024, 1, 1),
            weight=Decimal("25.50"),
            acquisition_date=date(2024, 2, 1),
            status=Livestock.Status.ACTIVE,
            owner=self.other_farmer,
        )

    def test_unauthenticated_user_is_redirected_to_login(self):
        response = self.client.get(reverse("livestock_list"))

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)

    def test_farmer_cannot_update_another_farmers_record(self):
        self.client.login(
            username="farmer1",
            password="TestPassword123!",
        )

        response = self.client.get(
            reverse("livestock_update", kwargs={"pk": self.livestock.pk})
        )

        self.assertEqual(response.status_code, 404)

    def test_farmer_cannot_delete_another_farmers_record(self):
        self.client.login(
            username="farmer1",
            password="TestPassword123!",
        )

        response = self.client.post(
            reverse("livestock_delete", kwargs={"pk": self.livestock.pk})
        )

        self.assertEqual(response.status_code, 404)
        self.assertTrue(
            Livestock.objects.filter(pk=self.livestock.pk).exists()
        )

    def test_admin_can_access_another_farmers_record(self):
        self.client.login(
            username="admin1",
            password="TestPassword123!",
        )

        response = self.client.get(
            reverse("livestock_update", kwargs={"pk": self.livestock.pk})
        )

        self.assertEqual(response.status_code, 200)

    def test_invalid_livestock_id_returns_404(self):
        self.client.login(
            username="farmer1",
            password="TestPassword123!",
        )

        response = self.client.get(
            reverse("livestock_update", kwargs={"pk": 999999})
        )

        self.assertEqual(response.status_code, 404)

    def test_livestock_detail_scoping(self):
        self.client.force_login(self.farmer)
        self.assertEqual(
            self.client.get(
                reverse("livestock_detail", kwargs={"pk": self.livestock.pk})
            ).status_code,
            404,
        )

        self.client.force_login(self.other_farmer)
        resp_owner = self.client.get(
            reverse("livestock_detail", kwargs={"pk": self.livestock.pk})
        )
        self.assertEqual(resp_owner.status_code, 200)
        self.assertContains(resp_owner, "PIG-100")

        self.client.force_login(self.admin)
        self.assertEqual(
            self.client.get(
                reverse("livestock_detail", kwargs={"pk": self.livestock.pk})
            ).status_code,
            200,
        )


class BreedingManagementTests(TestCase):

    def setUp(self):
        self.farmer = CustomUser.objects.create_user(
            username="b_farmer",
            email="bfarmer@example.com",
            password="TestPassword123!",
            role=CustomUser.Role.FARMER,
        )
        self.other_farmer = CustomUser.objects.create_user(
            username="b_other",
            email="bother@example.com",
            password="TestPassword123!",
            role=CustomUser.Role.FARMER,
        )
        self.admin = CustomUser.objects.create_user(
            username="b_admin",
            email="badmin@example.com",
            password="TestPassword123!",
            role=CustomUser.Role.ADMIN,
        )

        self.sow = Livestock.objects.create(
            tag_number="SOW-001",
            name="Bella",
            breed="Landrace",
            sex=Livestock.Sex.FEMALE,
            birth_date=date(2024, 1, 1),
            weight=Decimal("125.00"),
            acquisition_date=date(2024, 2, 1),
            status=Livestock.Status.ACTIVE,
            owner=self.farmer,
        )
        self.boar = Livestock.objects.create(
            tag_number="BOAR-001",
            name="Max",
            breed="Large White",
            sex=Livestock.Sex.MALE,
            birth_date=date(2024, 1, 1),
            weight=Decimal("140.00"),
            acquisition_date=date(2024, 2, 1),
            status=Livestock.Status.ACTIVE,
            owner=self.farmer,
        )
        self.other_sow = Livestock.objects.create(
            tag_number="SOW-999",
            name="Daisy",
            breed="Duroc",
            sex=Livestock.Sex.FEMALE,
            birth_date=date(2024, 1, 1),
            weight=Decimal("115.00"),
            acquisition_date=date(2024, 2, 1),
            status=Livestock.Status.ACTIVE,
            owner=self.other_farmer,
        )

    def test_breeding_form_auto_calculates_expected_farrowing(self):
        breeding_date = timezone.localdate() - timedelta(days=30)
        form = BreedingRecordForm(
            data={
                "sow": self.sow.pk,
                "boar": self.boar.pk,
                "breeding_date": breeding_date,
                "expected_farrowing_date": "",
                "status": BreedingRecord.Status.CONFIRMED,
                "actual_farrowing_date": "",
                "litter_size": "",
                "piglets_alive": "",
                "notes": "First pairing",
            },
            user=self.farmer,
        )
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(
            form.cleaned_data["expected_farrowing_date"],
            breeding_date + timedelta(days=114),
        )

    def test_breeding_form_rejects_farrowed_without_actual_date_and_invalid_litter(self):
        breeding_date = timezone.localdate() - timedelta(days=120)
        form = BreedingRecordForm(
            data={
                "sow": self.sow.pk,
                "boar": "",
                "breeding_date": breeding_date,
                "expected_farrowing_date": breeding_date + timedelta(days=114),
                "status": BreedingRecord.Status.FARROWED,
                "actual_farrowing_date": "",
                "litter_size": 8,
                "piglets_alive": 10,
                "notes": "",
            },
            user=self.farmer,
        )
        self.assertFalse(form.is_valid())
        self.assertIn("actual_farrowing_date", form.errors)
        self.assertIn("piglets_alive", form.errors)

    def test_breeding_crud_and_tenant_isolation(self):
        self.client.force_login(self.farmer)
        breeding_date = timezone.localdate() - timedelta(days=10)

        create_resp = self.client.post(
            reverse("breeding_create"),
            data={
                "sow": self.sow.pk,
                "boar": self.boar.pk,
                "breeding_date": breeding_date.isoformat(),
                "expected_farrowing_date": "",
                "status": BreedingRecord.Status.PENDING,
                "notes": "Scheduled pairing",
            },
        )
        self.assertRedirects(create_resp, reverse("breeding_list"))
        record = BreedingRecord.objects.get(sow=self.sow)
        self.assertTrue(
            ActivityLog.objects.filter(
                module=ActivityLog.Module.BREEDING,
                action=ActivityLog.Action.CREATE,
            ).exists()
        )

        # Other farmer gets 404 on edit & delete
        self.client.force_login(self.other_farmer)
        self.assertEqual(
            self.client.get(
                reverse("breeding_update", kwargs={"pk": record.pk})
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(
                reverse("breeding_delete", kwargs={"pk": record.pk})
            ).status_code,
            404,
        )

        # Admin can view & edit any breeding record
        self.client.force_login(self.admin)
        self.assertEqual(
            self.client.get(
                reverse("breeding_update", kwargs={"pk": record.pk})
            ).status_code,
            200,
        )

    def test_db_constraint_piglets_alive_cannot_exceed_litter_size(self):
        breeding_date = timezone.localdate() - timedelta(days=120)
        with self.assertRaises(IntegrityError):
            BreedingRecord.objects.create(
                sow=self.sow,
                breeding_date=breeding_date,
                expected_farrowing_date=breeding_date + timedelta(days=114),
                status=BreedingRecord.Status.FARROWED,
                actual_farrowing_date=breeding_date + timedelta(days=114),
                litter_size=5,
                piglets_alive=6,
            )


class LivestockSellingTests(TestCase):

    def setUp(self):
        self.farmer = CustomUser.objects.create_user(
            username="s_farmer",
            email="sfarmer@example.com",
            password="TestPassword123!",
            role=CustomUser.Role.FARMER,
        )
        self.other_farmer = CustomUser.objects.create_user(
            username="s_other",
            email="sother@example.com",
            password="TestPassword123!",
            role=CustomUser.Role.FARMER,
        )
        self.pig = Livestock.objects.create(
            tag_number="SALE-001",
            name="Bruno",
            breed="Berkshire",
            sex=Livestock.Sex.MALE,
            birth_date=date(2024, 1, 1),
            weight=Decimal("150.00"),
            acquisition_date=date(2024, 2, 1),
            status=Livestock.Status.ACTIVE,
            owner=self.farmer,
        )
        self.deceased_pig = Livestock.objects.create(
            tag_number="SALE-002",
            name="Rocky",
            breed="Pietrain",
            sex=Livestock.Sex.MALE,
            birth_date=date(2024, 1, 1),
            weight=Decimal("100.00"),
            acquisition_date=date(2024, 2, 1),
            status=Livestock.Status.DECEASED,
            owner=self.farmer,
        )

    def test_sale_create_transitions_livestock_to_sold_and_delete_restores_active(self):
        self.client.force_login(self.farmer)
        sale_date = timezone.localdate() - timedelta(days=2)

        resp = self.client.post(
            reverse("sale_create"),
            data={
                "livestock": self.pig.pk,
                "buyer_name": "Cebu Meat Traders",
                "buyer_contact": "09170001111",
                "sale_date": sale_date.isoformat(),
                "sale_weight": "155.00",
                "sale_price": "23250.00",
                "payment_status": SaleRecord.PaymentStatus.PAID,
                "notes": "Paid in cash",
            },
        )
        self.assertRedirects(resp, reverse("sale_list"))
        self.pig.refresh_from_db()
        self.assertEqual(self.pig.status, Livestock.Status.SOLD)

        sale = SaleRecord.objects.get(livestock=self.pig)
        self.assertEqual(sale.price_per_kg, Decimal("150.00"))

        # Other farmer gets 404
        self.client.force_login(self.other_farmer)
        self.assertEqual(
            self.client.post(
                reverse("sale_delete", kwargs={"pk": sale.pk})
            ).status_code,
            404,
        )

        # Owner deletes sale -> livestock restored to ACTIVE
        self.client.force_login(self.farmer)
        del_resp = self.client.post(
            reverse("sale_delete", kwargs={"pk": sale.pk})
        )
        self.assertRedirects(del_resp, reverse("sale_list"))
        self.pig.refresh_from_db()
        self.assertEqual(self.pig.status, Livestock.Status.ACTIVE)

    def test_sale_form_rejects_deceased_pig_and_invalid_price(self):
        form = SaleRecordForm(
            data={
                "livestock": self.deceased_pig.pk,
                "buyer_name": "   ",
                "buyer_contact": "",
                "sale_date": timezone.localdate(),
                "sale_weight": "0",
                "sale_price": "-100",
                "payment_status": SaleRecord.PaymentStatus.PAID,
                "notes": "",
            },
            user=self.farmer,
        )
        self.assertFalse(form.is_valid())
        self.assertIn("livestock", form.errors)
        self.assertIn("buyer_name", form.errors)
        self.assertIn("sale_weight", form.errors)
        self.assertIn("sale_price", form.errors)


class HealthAndFeedingTests(TestCase):

    def setUp(self):
        self.farmer = CustomUser.objects.create_user(
            username="hf_farmer",
            email="hffarmer@example.com",
            password="TestPassword123!",
            role=CustomUser.Role.FARMER,
        )
        self.other_farmer = CustomUser.objects.create_user(
            username="hf_other",
            email="hfother@example.com",
            password="TestPassword123!",
            role=CustomUser.Role.FARMER,
        )
        self.pig = Livestock.objects.create(
            tag_number="HF-001",
            name="Rosie",
            breed="Duroc",
            sex=Livestock.Sex.FEMALE,
            birth_date=date(2024, 3, 1),
            weight=Decimal("100.00"),
            acquisition_date=date(2024, 4, 1),
            status=Livestock.Status.ACTIVE,
            owner=self.farmer,
        )

    def test_health_form_validation(self):
        today = timezone.localdate()
        invalid_form = HealthRecordForm(
            data={
                "livestock": self.pig.pk,
                "record_type": HealthRecord.RecordType.VACCINATION,
                "record_date": today,
                "title": "   ",
                "medication": "CSF",
                "veterinarian": "Dr. Cruz",
                "cost": "-5.00",
                "next_due_date": today - timedelta(days=1),
                "status": HealthRecord.HealthStatus.COMPLETED,
                "notes": "",
            },
            user=self.farmer,
        )
        self.assertFalse(invalid_form.is_valid())
        self.assertIn("title", invalid_form.errors)
        self.assertIn("cost", invalid_form.errors)
        self.assertIn("next_due_date", invalid_form.errors)

    def test_health_crud_and_isolation(self):
        self.client.force_login(self.farmer)
        today = timezone.localdate()

        resp = self.client.post(
            reverse("health_create"),
            data={
                "livestock": self.pig.pk,
                "record_type": HealthRecord.RecordType.VACCINATION,
                "record_date": today.isoformat(),
                "title": "Classical Swine Fever Vaccine",
                "medication": "CSF 2ml",
                "veterinarian": "Dr. Reyes",
                "cost": "350.00",
                "next_due_date": (today + timedelta(days=10)).isoformat(),
                "status": HealthRecord.HealthStatus.COMPLETED,
                "notes": "No reaction",
            },
        )
        self.assertRedirects(resp, reverse("health_list"))
        rec = HealthRecord.objects.get(livestock=self.pig)

        self.client.force_login(self.other_farmer)
        self.assertEqual(
            self.client.get(
                reverse("health_update", kwargs={"pk": rec.pk})
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(
                reverse("health_delete", kwargs={"pk": rec.pk})
            ).status_code,
            404,
        )

    def test_feeding_form_validation_and_crud(self):
        today = timezone.localdate()
        invalid_form = FeedingRecordForm(
            data={
                "livestock": self.pig.pk,
                "feeding_date": today + timedelta(days=2),
                "feeding_time": FeedingRecord.FeedingTime.MORNING,
                "feed_type": "   ",
                "quantity_kg": "0",
                "cost": "-10",
                "notes": "",
            },
            user=self.farmer,
        )
        self.assertFalse(invalid_form.is_valid())
        self.assertIn("feeding_date", invalid_form.errors)
        self.assertIn("feed_type", invalid_form.errors)
        self.assertIn("quantity_kg", invalid_form.errors)
        self.assertIn("cost", invalid_form.errors)

        self.client.force_login(self.farmer)
        resp = self.client.post(
            reverse("feeding_create"),
            data={
                "livestock": self.pig.pk,
                "feeding_date": today.isoformat(),
                "feeding_time": FeedingRecord.FeedingTime.MORNING,
                "feed_type": "Grower Pellets",
                "quantity_kg": "25.00",
                "cost": "850.00",
                "notes": "Morning ration",
            },
        )
        self.assertRedirects(resp, reverse("feeding_list"))
        rec = FeedingRecord.objects.get(livestock=self.pig)

        list_resp = self.client.get(reverse("feeding_list"))
        self.assertEqual(list_resp.status_code, 200)
        self.assertContains(list_resp, "Grower Pellets")
        self.assertContains(list_resp, "0.25 : 1")

        self.client.force_login(self.other_farmer)
        self.assertEqual(
            self.client.get(
                reverse("feeding_update", kwargs={"pk": rec.pk})
            ).status_code,
            404,
        )
