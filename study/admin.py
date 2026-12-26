"""Заявки, договоры, оплаты и журнал в панели администратора."""

from django.contrib import admin, messages

from .models import Application, Attendance, Enrollment, Payment

CLIENT_SEARCH = ("client__last_name", "client__first_name", "client__phone")


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "client",
        "course",
        "status",
        "manager",
        "created_at",
    )
    list_filter = ("status", "course__language", "manager")
    list_select_related = ("client", "course", "manager")
    search_fields = CLIENT_SEARCH + ("course__title",)
    autocomplete_fields = ("client", "course", "manager", "enrollment")
    date_hierarchy = "created_at"
    actions = ("release",)

    @admin.action(description="Снять менеджера и вернуть заявки в новые")
    def release(self, request, applications):
        count = applications.filter(status=Application.Status.IN_WORK).update(
            status=Application.Status.NEW, manager=None
        )
        messages.success(request, f"Возвращено заявок: {count}.")


class PaymentInline(admin.TabularInline):
    model = Payment
    extra = 0


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = (
        "contract_number",
        "client",
        "group",
        "price",
        "paid",
        "debt",
        "is_active",
    )
    list_filter = ("is_active", "group__course__language", "group")
    list_select_related = ("client", "group")
    search_fields = CLIENT_SEARCH + ("contract_number",)
    autocomplete_fields = ("client", "group")
    date_hierarchy = "contract_date"
    inlines = (PaymentInline,)

    @admin.display(description="оплачено")
    def paid(self, enrollment):
        return enrollment.paid

    @admin.display(description="остаток")
    def debt(self, enrollment):
        return enrollment.debt


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ("lesson", "enrollment", "is_present", "grade")
    list_filter = ("is_present", "grade", "lesson__group")
    list_select_related = ("lesson__group", "enrollment")
    search_fields = ("enrollment__client__last_name", "lesson__group__code")
    raw_id_fields = ("lesson", "enrollment")


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("enrollment", "client", "amount", "method", "paid_at")
    list_filter = ("method",)
    list_select_related = ("enrollment__client",)
    search_fields = (
        "enrollment__contract_number",
        "enrollment__client__last_name",
    )
    autocomplete_fields = ("enrollment",)
    date_hierarchy = "paid_at"

    @admin.display(description="слушатель")
    def client(self, payment):
        return payment.enrollment.client
