from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from dashboard.models import ActivityLog
from .forms import (
    AdminUserCreateForm,
    AdminUserUpdateForm,
    FarmerRegistrationForm,
    ProfileUpdateForm,
)

User = get_user_model()


class FarmerRegistrationFormTests(TestCase):

    def test_valid_registration(self):
        form = FarmerRegistrationForm(data={
            "username": "farmer1",
            "email": "farmer1@example.com",
            "first_name": "John",
            "last_name": "Doe",
            "contact_number": "09123456789",
            "password1": "StrongPass123!",
            "password2": "StrongPass123!",
        })

        self.assertTrue(form.is_valid(), form.errors)

    def test_duplicate_email_is_rejected(self):
        User.objects.create_user(
            username="existing",
            email="farmer@example.com",
            password="StrongPass123!"
        )

        form = FarmerRegistrationForm(data={
            "username": "newfarmer",
            "email": "FARMER@example.com",
            "first_name": "Jane",
            "last_name": "Doe",
            "contact_number": "",
            "password1": "StrongPass123!",
            "password2": "StrongPass123!",
        })

        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)

    def test_registration_assigns_farmer_role(self):
        form = FarmerRegistrationForm(data={
            "username": "newfarmer",
            "email": "newfarmer@example.com",
            "first_name": "Jane",
            "last_name": "Doe",
            "contact_number": "",
            "password1": "StrongPass123!",
            "password2": "StrongPass123!",
        })

        self.assertTrue(form.is_valid(), form.errors)

        user = form.save()

        self.assertEqual(user.role, User.Role.FARMER)


class ProfileUpdateFormTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="farmer1",
            email="farmer1@example.com",
            password="StrongPass123!",
            first_name="John",
            last_name="Doe"
        )

    def test_valid_profile_update(self):
        form = ProfileUpdateForm(
            data={
                "first_name": "Updated",
                "last_name": "Farmer",
                "email": "updated@example.com",
                "contact_number": "09123456789",
            },
            instance=self.user
        )

        self.assertTrue(form.is_valid(), form.errors)

    def test_blank_first_name_is_rejected(self):
        form = ProfileUpdateForm(
            data={
                "first_name": "   ",
                "last_name": "Doe",
                "email": self.user.email,
                "contact_number": "",
            },
            instance=self.user
        )

        self.assertFalse(form.is_valid())
        self.assertIn("first_name", form.errors)

    def test_blank_last_name_is_rejected(self):
        form = ProfileUpdateForm(
            data={
                "first_name": "John",
                "last_name": "   ",
                "email": self.user.email,
                "contact_number": "",
            },
            instance=self.user
        )

        self.assertFalse(form.is_valid())
        self.assertIn("last_name", form.errors)

    def test_duplicate_email_is_rejected(self):
        User.objects.create_user(
            username="farmer2",
            email="another@example.com",
            password="StrongPass123!"
        )

        form = ProfileUpdateForm(
            data={
                "first_name": "John",
                "last_name": "Doe",
                "email": "another@example.com",
                "contact_number": "",
            },
            instance=self.user
        )

        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)

    def test_role_is_not_available_in_profile_form(self):
        form = ProfileUpdateForm(instance=self.user)

        self.assertNotIn("role", form.fields)


class ProfileAccessTests(TestCase):

    def test_profile_requires_login(self):
        response = self.client.get(reverse("profile"))

        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)


class AdminUserManagementTests(TestCase):

    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin_mgr",
            email="admin_mgr@example.com",
            password="StrongPass123!",
            first_name="Admin",
            last_name="One",
            role=User.Role.ADMIN,
        )
        self.farmer = User.objects.create_user(
            username="farmer_mgr",
            email="farmer_mgr@example.com",
            password="StrongPass123!",
            first_name="Farm",
            last_name="User",
            role=User.Role.FARMER,
        )

    def test_anonymous_redirected_from_user_list(self):
        response = self.client.get(reverse("user_list"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_farmer_blocked_from_all_user_management_views(self):
        self.client.force_login(self.farmer)

        self.assertEqual(
            self.client.get(reverse("user_list")).status_code, 403
        )
        self.assertEqual(
            self.client.get(reverse("user_create")).status_code, 403
        )
        self.assertEqual(
            self.client.get(
                reverse("user_update", kwargs={"pk": self.farmer.pk})
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                reverse("user_toggle_active", kwargs={"pk": self.admin.pk})
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                reverse("user_delete", kwargs={"pk": self.admin.pk})
            ).status_code,
            403,
        )

    def test_admin_can_view_and_filter_user_list(self):
        self.client.force_login(self.admin)
        response = self.client.get(
            reverse("user_list"), {"search": "farmer_mgr", "role": "FARMER"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "farmer_mgr")
        self.assertNotContains(response, "admin_mgr@example.com")

    def test_admin_can_create_user_and_logs_activity(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("user_create"),
            data={
                "username": "new_staff",
                "email": "newstaff@example.com",
                "first_name": "Maria",
                "last_name": "Santos",
                "contact_number": "09171234567",
                "role": User.Role.ADMIN,
                "is_active": "on",
                "password1": "StrongPass123!",
                "password2": "StrongPass123!",
            },
        )
        self.assertRedirects(response, reverse("user_list"))
        created = User.objects.get(username="new_staff")
        self.assertEqual(created.role, User.Role.ADMIN)
        self.assertTrue(
            ActivityLog.objects.filter(
                module=ActivityLog.Module.USERS,
                object_repr="new_staff",
            ).exists()
        )

    def test_admin_user_create_form_rejects_duplicate_email(self):
        form = AdminUserCreateForm(data={
            "username": "dup_user",
            "email": "FARMER_MGR@example.com",
            "first_name": "Dup",
            "last_name": "User",
            "contact_number": "",
            "role": User.Role.FARMER,
            "is_active": True,
            "password1": "StrongPass123!",
            "password2": "StrongPass123!",
        })
        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)

    def test_admin_cannot_demote_or_deactivate_self(self):
        form = AdminUserUpdateForm(
            data={
                "first_name": "Admin",
                "last_name": "One",
                "email": self.admin.email,
                "contact_number": "",
                "role": User.Role.FARMER,
                "is_active": False,
            },
            instance=self.admin,
            actor=self.admin,
        )
        self.assertFalse(form.is_valid())
        self.assertIn("role", form.errors)
        self.assertIn("is_active", form.errors)

    def test_admin_can_toggle_farmer_active_post_only(self):
        self.client.force_login(self.admin)

        get_resp = self.client.get(
            reverse("user_toggle_active", kwargs={"pk": self.farmer.pk})
        )
        self.assertEqual(get_resp.status_code, 405)

        post_resp = self.client.post(
            reverse("user_toggle_active", kwargs={"pk": self.farmer.pk})
        )
        self.assertRedirects(post_resp, reverse("user_list"))
        self.farmer.refresh_from_db()
        self.assertFalse(self.farmer.is_active)

    def test_admin_cannot_delete_self_but_can_delete_farmer(self):
        self.client.force_login(self.admin)

        self_resp = self.client.post(
            reverse("user_delete", kwargs={"pk": self.admin.pk})
        )
        self.assertRedirects(self_resp, reverse("user_list"))
        self.assertTrue(User.objects.filter(pk=self.admin.pk).exists())

        farmer_resp = self.client.post(
            reverse("user_delete", kwargs={"pk": self.farmer.pk})
        )
        self.assertRedirects(farmer_resp, reverse("user_list"))
        self.assertFalse(User.objects.filter(pk=self.farmer.pk).exists())
