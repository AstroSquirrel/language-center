"""Пользователи в панели администратора."""

from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import Group

from .models import User

# Права определяются ролью, стандартные группы Django не нужны
admin.site.unregister(Group)


@admin.register(User)
class CenterUserAdmin(UserAdmin):
    list_display = ("username", "name", "role", "phone", "email", "is_active")
    list_filter = ("role", "is_active")
    search_fields = ("username", "last_name", "first_name", "phone", "email")
    filter_horizontal = ()
    readonly_fields = ("last_login", "date_joined")
    fieldsets = (
        (None, {"fields": ("username", "password", "role", "is_active")}),
        (
            "Личные данные",
            {
                "fields": (
                    "last_name",
                    "first_name",
                    "patronymic",
                    "birth_date",
                    "email",
                    "phone",
                )
            },
        ),
        ("Даты", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "username",
                    "last_name",
                    "first_name",
                    "email",
                    "role",
                    "password1",
                    "password2",
                ),
            },
        ),
    )
    actions = ("block", "unblock")

    @admin.display(description="ФИО", ordering="last_name")
    def name(self, user):
        return user.full_name

    def get_readonly_fields(self, request, obj=None):
        """Свою роль и доступ администратор изменить не может."""
        fields = super().get_readonly_fields(request, obj)
        return (
            (*fields, "role", "is_active") if obj == request.user else fields
        )

    def has_delete_permission(self, request, obj=None):
        """Пользователей не удаляют, а блокируют: история сохраняется."""
        return False

    @admin.action(description="Заблокировать выбранных пользователей")
    def block(self, request, users):
        count = users.exclude(pk=request.user.pk).update(is_active=False)
        messages.success(request, f"Заблокировано пользователей: {count}.")

    @admin.action(description="Разблокировать выбранных пользователей")
    def unblock(self, request, users):
        count = users.update(is_active=True)
        messages.success(request, f"Разблокировано пользователей: {count}.")
