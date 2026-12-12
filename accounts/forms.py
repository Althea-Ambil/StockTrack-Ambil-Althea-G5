from django import forms
from django.contrib.auth.forms import UserCreationForm
from .models import CustomUser


class FarmerRegistrationForm(UserCreationForm):

    email = forms.EmailField(required=True)

    class Meta:
        model = CustomUser

        fields = [
            "username",
            "email",
            "first_name",
            "last_name",
            "contact_number",
            "password1",
            "password2",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for field_name, field in self.fields.items():
            label = field.label or field_name.replace("_", " ")

            field.widget.attrs.update({
                "class": "form-control",
                "placeholder": f"Enter {label.lower()}",
            })

    def clean_email(self):
        email = self.cleaned_data.get("email", "").strip().lower()

        if CustomUser.objects.filter(
            email__iexact=email
        ).exists():
            raise forms.ValidationError(
                "This email address is already registered."
            )

        return email

    def save(self, commit=True):
        user = super().save(commit=False)

        user.role = CustomUser.Role.FARMER

        if commit:
            user.save()

        return user


class ProfileUpdateForm(forms.ModelForm):

    class Meta:
        model = CustomUser

        fields = [
            "first_name",
            "last_name",
            "email",
            "contact_number",
        ]

        widgets = {
            "first_name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter your first name",
            }),

            "last_name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter your last name",
            }),

            "email": forms.EmailInput(attrs={
                "class": "form-control",
                "placeholder": "Enter your email",
            }),

            "contact_number": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter your contact number",
            }),
        }

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()

        existing_user = CustomUser.objects.filter(
            email__iexact=email
        ).exclude(
            pk=self.instance.pk
        )

        if existing_user.exists():
            raise forms.ValidationError(
                "This email address is already being used."
            )

        return email

    def clean_first_name(self):
        first_name = self.cleaned_data["first_name"].strip()

        if not first_name:
            raise forms.ValidationError(
                "First name cannot be empty."
            )

        return first_name

    def clean_last_name(self):
        last_name = self.cleaned_data["last_name"].strip()

        if not last_name:
            raise forms.ValidationError(
                "Last name cannot be empty."
            )

        return last_name


class AdminUserCreateForm(UserCreationForm):

    email = forms.EmailField(required=True)

    class Meta:
        model = CustomUser
        fields = [
            "username",
            "email",
            "first_name",
            "last_name",
            "contact_number",
            "role",
            "is_active",
            "password1",
            "password2",
        ]
        widgets = {
            "role": forms.Select(attrs={"class": "form-select"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name, field in self.fields.items():
            if field_name in ("role", "is_active"):
                continue
            label = field.label or field_name.replace("_", " ")
            field.widget.attrs.update({
                "class": "form-control",
                "placeholder": f"Enter {label.lower()}",
            })

    def clean_email(self):
        email = self.cleaned_data.get("email", "").strip().lower()
        if CustomUser.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "This email address is already registered."
            )
        return email

    def clean_first_name(self):
        first_name = self.cleaned_data.get("first_name", "").strip()
        if not first_name:
            raise forms.ValidationError("First name cannot be empty.")
        return first_name

    def clean_last_name(self):
        last_name = self.cleaned_data.get("last_name", "").strip()
        if not last_name:
            raise forms.ValidationError("Last name cannot be empty.")
        return last_name


class AdminUserUpdateForm(forms.ModelForm):

    class Meta:
        model = CustomUser
        fields = [
            "first_name",
            "last_name",
            "email",
            "contact_number",
            "role",
            "is_active",
        ]
        widgets = {
            "first_name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter first name",
            }),
            "last_name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter last name",
            }),
            "email": forms.EmailInput(attrs={
                "class": "form-control",
                "placeholder": "Enter email address",
            }),
            "contact_number": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter contact number",
            }),
            "role": forms.Select(attrs={"class": "form-select"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, actor=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.actor = actor

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if (
            CustomUser.objects.filter(email__iexact=email)
            .exclude(pk=self.instance.pk)
            .exists()
        ):
            raise forms.ValidationError(
                "This email address is already being used."
            )
        return email

    def clean_first_name(self):
        first_name = self.cleaned_data.get("first_name", "").strip()
        if not first_name:
            raise forms.ValidationError("First name cannot be empty.")
        return first_name

    def clean_last_name(self):
        last_name = self.cleaned_data.get("last_name", "").strip()
        if not last_name:
            raise forms.ValidationError("Last name cannot be empty.")
        return last_name

    def clean(self):
        cleaned_data = super().clean()
        new_role = cleaned_data.get("role")
        new_active = cleaned_data.get("is_active")

        if self.actor and self.instance.pk == self.actor.pk:
            if new_role != CustomUser.Role.ADMIN:
                self.add_error(
                    "role",
                    "You cannot demote your own administrator account.",
                )
            if new_active is False:
                self.add_error(
                    "is_active",
                    "You cannot deactivate your own account.",
                )

        if self.instance.role == CustomUser.Role.ADMIN and (
            new_role != CustomUser.Role.ADMIN or new_active is False
        ):
            other_active_admins = (
                CustomUser.objects.filter(
                    role=CustomUser.Role.ADMIN,
                    is_active=True,
                )
                .exclude(pk=self.instance.pk)
                .exists()
            )
            if not other_active_admins:
                self.add_error(
                    None,
                    "At least one active administrator must remain in the system.",
                )

        return cleaned_data
