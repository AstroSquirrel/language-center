from django.contrib import admin

from .models import Application, Attendance, Enrollment, Payment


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
    list_filter = ("status", "course__language")


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = (
        "contract_number",
        "client",
        "group",
        "price",
        "paid",
        "debt",
    )
    list_filter = ("is_active", "group")

    @admin.display(description="оплачено")
    def paid(self, enrollment):
        return enrollment.paid

    @admin.display(description="остаток")
    def debt(self, enrollment):
        return enrollment.debt


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ("lesson", "enrollment", "is_present", "grade")
    list_filter = ("is_present", "lesson__group")


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("enrollment", "amount", "method", "paid_at")
    list_filter = ("method", "paid_at")
