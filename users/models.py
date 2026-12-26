"""Пользователи системы и их роли."""

from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models
from django.db.models.functions import Lower


class CenterUserManager(UserManager):
    """Команда createsuperuser создаёт пользователя с ролью администратора."""

    def create_superuser(self, *args, **kwargs):
        kwargs.setdefault("role", User.Role.ADMIN)
        return super().create_superuser(*args, **kwargs)


class User(AbstractUser):
    """Учётная запись. Роль определяет, какие разделы доступны пользователю."""

    class Role(models.TextChoices):
        CLIENT = "client", "Слушатель"
        MANAGER = "manager", "Менеджер"
        ADMIN = "admin", "Администратор"

    role = models.CharField(
        "роль", max_length=10, choices=Role.choices, default=Role.CLIENT
    )
    patronymic = models.CharField("отчество", max_length=150, blank=True)
    phone = models.CharField("телефон", max_length=20, blank=True)
    birth_date = models.DateField("дата рождения", null=True, blank=True)

    objects = CenterUserManager()

    class Meta:
        verbose_name = "пользователь"
        verbose_name_plural = "пользователи"
        ordering = ["last_name", "first_name"]
        constraints = [
            models.UniqueConstraint(
                Lower("email"),
                condition=~models.Q(email=""),
                name="one_user_per_email",
                violation_error_message="Эта почта уже занята.",
            ),
        ]

    def __str__(self):
        return self.full_name or self.username

    def save(self, *args, **kwargs):
        """Вход в панель администратора зависит только от роли."""
        self.is_staff = self.is_superuser = self.role == self.Role.ADMIN
        super().save(*args, **kwargs)

    @property
    def full_name(self):
        """Фамилия, имя и отчество одной строкой."""
        parts = (self.last_name, self.first_name, self.patronymic)
        return " ".join(part for part in parts if part)

    @property
    def is_client(self):
        """Слушатель курсов."""
        return self.role == self.Role.CLIENT

    @property
    def start_page(self):
        """Название страницы, которая открывается после входа."""
        pages = {
            self.Role.CLIENT: "account",
            self.Role.MANAGER: "office",
            self.Role.ADMIN: "admin:index",
        }
        return pages[self.role]
