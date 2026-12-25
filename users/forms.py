"""Формы входа, регистрации и личных данных."""

import re

from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.utils import timezone

from .models import User


class PersonalDataMixin:
    """Общие проверки личных данных для регистрации и профиля."""

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if (
            User.objects.filter(email__iexact=email)
            .exclude(pk=self.instance.pk)
            .exists()
        ):
            raise forms.ValidationError(
                "Эта почта уже указана в другой учётной записи."
            )
        return email

    def clean_phone(self):
        """Приводит номер к виду +7XXXXXXXXXX."""
        digits = re.sub(r"\D", "", self.cleaned_data["phone"])
        if len(digits) == 11 and digits[0] in "78":
            digits = digits[1:]
        if len(digits) != 10:
            raise forms.ValidationError(
                "Введите номер полностью, например +7 912 345-67-89."
            )
        return f"+7{digits}"


class LoginForm(AuthenticationForm):
    """Вход по логину и паролю."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Логин"
        self.error_messages = self.error_messages | {
            "invalid_login": "Неверный логин или пароль. "
            "Проверьте раскладку и регистр."
        }


class RegisterForm(PersonalDataMixin, UserCreationForm):
    """Регистрация. Роль не выбирается: новый пользователь – слушатель."""

    last_name = forms.CharField(label="Фамилия", max_length=150)
    first_name = forms.CharField(label="Имя", max_length=150)
    email = forms.EmailField(label="Электронная почта")
    phone = forms.CharField(label="Телефон", max_length=20)
    consent = forms.BooleanField(
        label="Согласен на обработку персональных данных",
        error_messages={"required": "Без согласия зарегистрироваться нельзя."},
    )

    class Meta:
        model = User
        fields = [
            "last_name",
            "first_name",
            "patronymic",
            "email",
            "phone",
            "username",
        ]
        labels = {"patronymic": "Отчество (если есть)", "username": "Логин"}
        help_texts = {"username": "Буквы, цифры и знаки @ . + - _"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].widget.attrs.pop("autofocus", None)
        self.fields["username"].error_messages[
            "unique"
        ] = "Такой логин уже занят."
        self.fields["password1"].help_text = (
            "Не короче 8 символов, не только цифры, не похож на логин или имя."
        )
        self.fields["password2"].help_text = ""


class ProfileForm(PersonalDataMixin, forms.ModelForm):
    """Личные данные в кабинете."""

    last_name = forms.CharField(label="Фамилия", max_length=150)
    first_name = forms.CharField(label="Имя", max_length=150)
    email = forms.EmailField(label="Электронная почта")
    phone = forms.CharField(label="Телефон", max_length=20)

    class Meta:
        model = User
        fields = [
            "last_name",
            "first_name",
            "patronymic",
            "birth_date",
            "email",
            "phone",
        ]
        labels = {
            "patronymic": "Отчество (если есть)",
            "birth_date": "Дата рождения",
        }
        widgets = {
            "birth_date": forms.DateInput(
                format="%Y-%m-%d", attrs={"type": "date"}
            )
        }

    def clean_birth_date(self):
        day = self.cleaned_data["birth_date"]
        if day and not 1900 < day.year <= timezone.localdate().year - 5:
            raise forms.ValidationError("Проверьте год рождения.")
        return day
