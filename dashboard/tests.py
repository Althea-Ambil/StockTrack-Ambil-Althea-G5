from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from dashboard.models import ActivityLog, log_activity
from livestock.models import (
    BreedingRecord,
    FeedingRecord,
    HealthRecord,
    Livestock,
    SaleRecord,
)

User = get_user_model()


class DashboardAccessTests(TestCase):

    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin_test",
            email="admin@example.com",
            password="StrongPass123!",
            role=User.Role.ADMIN
        )

        self.farmer = User.objects.create_user(
            username="farmer_test",
            email="farmer@example.com",
            password="StrongPass123!",
            role=User.Role.FARMER
        )

    def test_admin_can_access_admin_dashboard(self):
        self.client.force_login(self.admin)

        response = self.client.get(reverse("admin_dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Coming Soon")

    def test_farmer_cannot_access_admin_dashboard(self):
        self.client.force_login(self.farmer)

        response = self.client.get(reverse("admin_dashboard"))

        self.assertEqual(response.status_code, 403)

    def test_farmer_can_access_farmer_dashboard(self):
        self.client.force_login(self.farmer)

        response = self.client.get(reverse("farmer_dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Coming Soon")

    def test_admin_cannot_access_farmer_dashboard(self):
        self.client.force_login(self.admin)

        response = self.client.get(reverse("farmer_dashboard"))

        self.assertEqual(response.status_code, 403)

    def test_dashboard_redirects_admin_correctly(self):
        self.client.force_login(self.admin)

        response = self.client.get(reverse("dashboard"))

        self.assertRedirects(
            response,
            reverse("admin_dashboard")
        )

    def test_dashboard_redirects_farmer_correctly(self):
        self.client.force_login(self.farmer)

        response = self.client.get(reverse("dashboard"))

        self.assertRedirects(
            response,
            reverse("farmer_dashboard")
        )

    def test_admin_dashboard_requires_login(self):
        response = self.client.get(reverse("admin_dashboard"))

        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_farmer_dashboard_requires_login(self):
        response = self.client.get(reverse("farmer_dashboard"))

        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_dashboard_redirect_requires_login(self):
        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)


class MonitoringAndReportsTests(TestCase):

    def setUp(self):
        self.admin = User.objects.create_user(
            username="mon_admin",
            email="mon_admin@example.com",
            password="StrongPass123!",
            role=User.Role.ADMIN,
        )
        self.farmer1 = User.objects.create_user(
            username="mon_farmer1",
            email="mon_farmer1@example.com",
            password="StrongPass123!",
            role=User.Role.FARMER,
        )
        self.farmer2 = User.objects.create_user(
            username="mon_farmer2",
            email="mon_farmer2@example.com",
            password="StrongPass123!",
            role=User.Role.FARMER,
        )

        today = timezone.localdate()

        self.pig1 = Livestock.objects.create(
            tag_number="REP-001",
            name="=DangerousName",
            breed="Landrace",
            sex=Livestock.Sex.FEMALE,
            birth_date=date(2024, 1, 1),
            weight=Decimal("120.00"),
            acquisition_date=date(2024, 2, 1),
            status=Livestock.Status.SOLD,
            owner=self.farmer1,
        )
        self.pig2 = Livestock.objects.create(
            tag_number="REP-002",
            name="OtherFarmerPig",
            breed="Duroc",
            sex=Livestock.Sex.MALE,
            birth_date=date(2024, 1, 1),
            weight=Decimal("140.00"),
            acquisition_date=date(2024, 2, 1),
            status=Livestock.Status.ACTIVE,
            owner=self.farmer2,
        )

        SaleRecord.objects.create(
            livestock=self.pig1,
            buyer_name="Local Market",
            sale_date=today - timedelta(days=5),
            sale_weight=Decimal("125.00"),
            sale_price=Decimal("20000.00"),
            payment_status=SaleRecord.PaymentStatus.PAID,
            recorded_by=self.farmer1,
        )
        HealthRecord.objects.create(
            livestock=self.pig1,
            record_type=HealthRecord.RecordType.VACCINATION,
            record_date=today - timedelta(days=10),
            title="Hog Cholera Vaccine",
            cost=Decimal("500.00"),
            next_due_date=today + timedelta(days=5),
            status=HealthRecord.HealthStatus.COMPLETED,
            recorded_by=self.farmer1,
        )
        FeedingRecord.objects.create(
            livestock=self.pig1,
            feeding_date=today - timedelta(days=7),
            feed_type="Finisher Mash",
            quantity_kg=Decimal("30.00"),
            cost=Decimal("1200.00"),
            feeding_time=FeedingRecord.FeedingTime.DAILY_TOTAL,
            recorded_by=self.farmer1,
        )
        FeedingRecord.objects.create(
            livestock=self.pig1,
            feeding_date=today - timedelta(days=6),
            feed_type="Finisher Mash",
            quantity_kg=Decimal("20.00"),
            cost=Decimal("800.00"),
            feeding_time=FeedingRecord.FeedingTime.DAILY_TOTAL,
            recorded_by=self.farmer1,
        )
        BreedingRecord.objects.create(
            sow=self.pig1,
            breeding_date=today - timedelta(days=125),
            expected_farrowing_date=today - timedelta(days=11),
            actual_farrowing_date=today - timedelta(days=10),
            status=BreedingRecord.Status.FARROWED,
            litter_size=10,
            piglets_alive=9,
            recorded_by=self.farmer1,
        )
        log_activity(
            self.farmer1,
            ActivityLog.Action.CREATE,
            ActivityLog.Module.LIVESTOCK,
            "REP-001",
            "Seeded test log",
        )

    def test_system_monitoring_is_admin_only(self):
        self.assertEqual(
            self.client.get(reverse("system_monitoring")).status_code, 302
        )

        self.client.force_login(self.farmer1)
        self.assertEqual(
            self.client.get(reverse("system_monitoring")).status_code, 403
        )

        self.client.force_login(self.admin)
        resp = self.client.get(reverse("system_monitoring"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "mon_farmer1")
        self.assertContains(resp, "Seeded test log")

        # Verify no multi-join count inflation on farmer overview
        farmer1_row = next(
            row
            for row in resp.context["farmer_overview"]
            if row["user"].pk == self.farmer1.pk
        )
        self.assertEqual(farmer1_row["total_livestock"], 1)
        self.assertEqual(farmer1_row["revenue"], Decimal("20000.00"))
        self.assertEqual(farmer1_row["feed_kg"], Decimal("50.00"))

    def test_reports_summary_role_scoping_and_calculations(self):
        self.client.force_login(self.farmer1)
        # Even if farmer tries to pass ?farmer=<farmer2.pk>, scope stays farmer1 only
        resp = self.client.get(
            reverse("reports_summary"), {"farmer": self.farmer2.pk}
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context["herd_summary"]["total"], 1)
        self.assertEqual(
            resp.context["financial_summary"]["gross_revenue"],
            Decimal("20000.00"),
        )
        self.assertEqual(
            resp.context["financial_summary"]["net_margin"],
            Decimal("17500.00"),
        )
        self.assertEqual(resp.context["breeding_summary"]["survival_rate"], 90.0)

        # Admin sees all farmers and can filter cleanly by farmer
        self.client.force_login(self.admin)
        resp_all = self.client.get(reverse("reports_summary"))
        self.assertEqual(resp_all.context["herd_summary"]["total"], 2)

        resp_f2 = self.client.get(
            reverse("reports_summary"), {"farmer": self.farmer2.pk}
        )
        self.assertEqual(resp_f2.context["herd_summary"]["total"], 1)
        self.assertEqual(
            resp_f2.context["financial_summary"]["gross_revenue"],
            Decimal("0.00"),
        )

    def test_reports_handles_invalid_date_filters_gracefully(self):
        self.client.force_login(self.farmer1)
        resp = self.client.get(
            reverse("reports_summary"),
            {"start_date": "not-a-date", "end_date": "2024-01-01"},
        )
        self.assertEqual(resp.status_code, 200)

    def test_reports_csv_export_is_role_scoped_and_formula_sanitized(self):
        self.client.force_login(self.farmer1)
        for dataset in ("livestock", "breeding", "sales", "health", "feeding"):
            resp = self.client.get(
                reverse("reports_export_csv"), {"dataset": dataset}
            )
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp["Content-Type"], "text/csv")

        livestock_csv = self.client.get(
            reverse("reports_export_csv"), {"dataset": "livestock"}
        ).content.decode("utf-8")
        self.assertIn("REP-001", livestock_csv)
        self.assertIn("'=DangerousName", livestock_csv)
        self.assertNotIn("REP-002", livestock_csv)

        invalid_resp = self.client.get(
            reverse("reports_export_csv"), {"dataset": "invalid"}
        )
        self.assertRedirects(invalid_resp, reverse("reports_summary"))
