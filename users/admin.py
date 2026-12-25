from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class CenterUserAdmin(UserAdmin):
    list_display = ("username", "name", "role", "phone", "is_active")
    list_filter = ("role", "is_active")
    fieldsets = UserAdmin.fieldsets + (
        (
            "Данные центра",
            {"fields": ("role", "patronymic", "phone", "birth_date")},
        ),
    )

    @admin.display(description="ФИО", ordering="last_name")
    def name(self, user):
        return user.full_name
