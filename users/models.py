"""Пользователи системы и их роли."""

from django.contrib.auth.models import AbstractUser
from django.db import models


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

    class Meta:
        verbose_name = "пользователь"
        verbose_name_plural = "пользователи"
        ordering = ["last_name", "first_name"]

    def __str__(self):
        return self.full_name or self.username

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
        return "account" if self.is_client else "profile"

    @property
    def is_center_staff(self):
        """Сотрудник центра: менеджер или администратор."""
        return self.role in (self.Role.MANAGER, self.Role.ADMIN)
