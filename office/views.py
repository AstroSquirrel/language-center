"""Кабинет менеджера: заявки, зачисление, журнал, договоры и вопросы."""

from django.contrib import messages
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.views.generic import DetailView, ListView, TemplateView

from config.pages import PageMixin
from content.models import Feedback
from courses.models import Group, Lesson
from study.models import Application, Enrollment, locked
from users.access import RoleRequiredMixin
from users.models import User

from .forms import ApplicationFilterForm, EnrollForm, RejectForm


class OfficePage(RoleRequiredMixin, PageMixin):
    """Общие настройки страниц кабинета: доступ только для менеджера."""

    roles = [User.Role.MANAGER]
    parents = [("Кабинет менеджера", "office")]


class FilteredList(OfficePage, ListView):
    """Список с формой поиска и отбора над таблицей."""

    filter_form = None
    paginate_by = 20

    def get_queryset(self):
        self.form = self.filter_form(self.request.GET)
        self.form.is_valid()  # поля с ошибкой не попадут в cleaned_data
        return self.apply_filters(
            super().get_queryset(), self.form.cleaned_data
        )

    def apply_filters(self, items, data):
        raise NotImplementedError

    def get_context_data(self, **kwargs):
        return super().get_context_data(form=self.form, **kwargs)


def search_client(text, path="client__"):
    """Условие: каждое слово есть в ФИО, телефоне или почте слушателя."""
    condition = Q()
    for word in text.split():
        fields = ("last_name", "first_name", "patronymic", "phone", "email")
        found = Q()
        for field in fields:
            found |= Q(**{f"{path}{field}__icontains": word})
        condition &= found
    return condition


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


class ApplicationsView(FilteredList):
    """Заявки слушателей."""

    template_name = "office/applications.html"
    title = "Заявки"
    context_object_name = "applications"
    filter_form = ApplicationFilterForm
    queryset = Application.objects.select_related(
        "client", "course__language", "manager"
    )

    def apply_filters(self, items, data):
        items = items.filter(search_client(data.get("q", "")))
        if data.get("language"):
            items = items.filter(course__language=data["language"])
        status = data.get("status")
        if not status:
            return items.filter(
                status__in=[
                    Application.Status.NEW,
                    Application.Status.IN_WORK,
                ]
            )
        return items if status == "all" else items.filter(status=status)


class ApplicationView(OfficePage, DetailView):
    """Рассмотрение заявки: взять в работу, зачислить или отказать."""

    template_name = "office/application.html"
    parents = OfficePage.parents + [("Заявки", "office_applications")]
    queryset = Application.objects.select_related(
        "client", "course__language", "manager", "enrollment__group"
    )

    def get_context_data(self, **kwargs):
        application = self.object
        kwargs.setdefault(
            "enroll_form",
            EnrollForm(
                application=application,
                initial={"price": application.course.price},
            ),
        )
        kwargs.setdefault("reject_form", RejectForm())
        return super().get_context_data(
            contracts=application.client.enrollments.select_related(
                "group__course"
            ),
            **kwargs,
        )

    def post(self, request, pk):
        actions = {
            "take": self.take,
            "enroll": self.enroll,
            "reject": self.reject,
        }
        action = actions.get(request.POST.get("action"))
        with transaction.atomic():
            # Строка заявки заблокирована, пока решение не сохранено
            self.object = get_object_or_404(locked(Application), pk=pk)
            if not action or not self.object.is_open:
                status = self.object.get_status_display().lower()
                messages.error(
                    request, f"Действие не выполнено: заявка {status}."
                )
                return redirect("office_application", pk)
            form = action()
        if form is None:
            return redirect("office_application", pk)
        messages.error(request, "Решение не сохранено. Проверьте поля.")
        name = f"{request.POST['action']}_form"
        return self.render_to_response(self.get_context_data(**{name: form}))

    def save(self, status, **values):
        """Записывает решение и менеджера, который его принял."""
        self.object.status = status
        self.object.manager = self.request.user
        for name, value in values.items():
            setattr(self.object, name, value)
        self.object.save()

    def take(self):
        self.save(Application.Status.IN_WORK)
        messages.success(self.request, "Заявка взята в работу.")

    def reject(self):
        form = RejectForm(self.request.POST)
        if not form.is_valid():
            return form
        self.save(
            Application.Status.REJECTED, answer=form.cleaned_data["reason"]
        )
        messages.success(self.request, "Отказ отправлен слушателю.")

    def enroll(self):
        form = EnrollForm(self.request.POST, application=self.object)
        if not form.is_valid():
            return form
        enrollment = form.instance
        enrollment.contract_number = Enrollment.next_number(
            enrollment.contract_date.year
        )
        try:
            with transaction.atomic():
                form.save()
        except IntegrityError:
            form.add_error(
                None, "Такой номер договора только что занят. Повторите."
            )
            return form
        answer = form.cleaned_data["answer"]
        self.save(
            Application.Status.APPROVED,
            enrollment=enrollment,
            answer=answer or f"Вы зачислены в группу {enrollment.group}.",
        )
        messages.success(
            self.request,
            f"{enrollment.client} – группа {enrollment.group}, {enrollment}.",
        )
