"""Кабинет менеджера: заявки, зачисление, журнал, договоры и вопросы."""

from django.db.models import Count
from django.utils import timezone
from django.views.generic import TemplateView

from config.pages import PageMixin
from content.models import Feedback
from courses.models import Group, Lesson
from study.models import Application
from users.access import RoleRequiredMixin
from users.models import User


class OfficePage(RoleRequiredMixin, PageMixin):
    """Общие настройки страниц кабинета: доступ только для менеджера."""

    roles = [User.Role.MANAGER]
    parents = [("Кабинет менеджера", "office")]


def lessons_without_marks():
    """Прошедшие и сегодняшние занятия, на которых никого не отметили."""
    return (
        Lesson.objects.filter(
            date__lte=timezone.localdate(),
            group__enrollments__is_active=True,
        )
        .annotate(marked=Count("attendance"))
        .filter(marked=0)
    )


class OfficeView(OfficePage, TemplateView):
    """Главная страница кабинета: что требует внимания."""

    template_name = "office/home.html"
    title = "Кабинет менеджера"
    parents = []

    def get_context_data(self, **kwargs):
        today = timezone.localdate()
        return super().get_context_data(
            applications=Application.objects.filter(
                status=Application.Status.NEW
            ).select_related("client", "course"),
            questions=Feedback.objects.filter(is_processed=False).count(),
            unmarked=lessons_without_marks().count(),
            lessons=Lesson.objects.filter(date=today).select_related(
                "group__course__language", "group__teacher", "room"
            ),
            groups=Group.objects.exclude(status=Group.Status.FINISHED)
            .select_related("course__language")
            .order_by("start_date"),
            today=today,
            **kwargs,
        )
