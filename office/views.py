"""Кабинет менеджера: заявки, зачисление, журнал, договоры и вопросы."""

from django.contrib import messages
from django.db import IntegrityError, transaction
from django.db.models import Avg, Count, Q
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.urls import reverse
from django.views.generic import (
    DetailView,
    ListView,
    TemplateView,
    UpdateView,
)

from config.pages import FormErrorMixin, PageMixin
from content.models import Feedback
from courses.models import Group, Lesson
from study.models import Application, Enrollment, locked
from users.access import RoleRequiredMixin
from users.models import User

from .forms import (
    ApplicationFilterForm,
    EnrollForm,
    GroupFilterForm,
    JournalFilterForm,
    LessonForm,
    RejectForm,
)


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


class GroupsView(FilteredList):
    """Учебные группы."""

    template_name = "office/groups.html"
    title = "Группы"
    context_object_name = "groups"
    filter_form = GroupFilterForm
    queryset = Group.objects.select_related("course__language", "teacher")

    def apply_filters(self, items, data):
        for word in data.get("q", "").split():
            items = items.filter(
                Q(code__icontains=word)
                | Q(course__title__icontains=word)
                | Q(teacher__full_name__icontains=word)
            )
        if data.get("status"):
            items = items.filter(status=data["status"])
        if data.get("language"):
            items = items.filter(course__language=data["language"])
        return items


class GroupView(OfficePage, DetailView):
    """Состав группы, занятия и перевод на следующий этап."""

    template_name = "office/group.html"
    parents = OfficePage.parents + [("Группы", "office_groups")]
    queryset = Group.objects.select_related("course__language", "teacher")

    def get_title(self):
        return f"Группа {self.object}"

    def get_context_data(self, **kwargs):
        group = self.object
        lessons = group.lessons.annotate(marked=Count("attendance"))
        today = timezone.localdate()
        return super().get_context_data(
            enrollments=group.enrollments.select_related("client")
            .annotate(
                total=Count("attendance"),
                visited=Count(
                    "attendance", filter=Q(attendance__is_present=True)
                ),
                average=Avg("attendance__grade"),
            )
            .order_by("-is_active", "client__last_name"),
            past=lessons.filter(date__lte=today).order_by("-date")[:5],
            future=lessons.filter(date__gt=today).select_related("room")[:5],
            next_status=group.next_status and group.next_status.label.lower(),
            **kwargs,
        )

    def post(self, request, pk):
        with transaction.atomic():
            group = get_object_or_404(locked(Group), pk=pk)
            # Статус из формы не даёт двойному щелчку пройти два этапа
            if request.POST.get("status") != group.status:
                messages.error(request, "Статус группы уже изменён.")
                return redirect("office_group", pk)
            if not group.next_status:
                messages.error(request, "Обучение в группе уже завершено.")
                return redirect("office_group", pk)
            group.status = group.next_status
            group.save(update_fields=["status"])
            if group.status == Group.Status.FINISHED:
                group.enrollments.update(is_active=False)
        label = group.get_status_display().lower()
        messages.success(request, f"Группа {group}: {label}.")
        return redirect("office_group", pk)


class JournalView(FilteredList):
    """Занятия, которые уже прошли или идут сегодня."""

    template_name = "office/journal.html"
    title = "Журнал"
    context_object_name = "lessons"
    filter_form = JournalFilterForm

    def get_queryset(self):
        self.queryset = (
            Lesson.objects.filter(date__lte=timezone.localdate())
            .select_related("group__course__language", "group__teacher")
            .annotate(
                marked=Count("attendance"),
                visited=Count(
                    "attendance", filter=Q(attendance__is_present=True)
                ),
            )
            .order_by("-date", "-start_time")
        )
        return super().get_queryset()

    def apply_filters(self, items, data):
        if data.get("group"):
            items = items.filter(group=data["group"])
        if data.get("day"):
            items = items.filter(date=data["day"])
        if data.get("state") == "empty":
            items = items.filter(pk__in=lessons_without_marks().values("pk"))
        return items


class LessonView(OfficePage, FormErrorMixin, UpdateView):
    """Отметки о посещении и оценки за одно занятие."""

    template_name = "office/lesson.html"
    parents = OfficePage.parents + [("Журнал", "office_journal")]
    form_class = LessonForm
    error_message = "Журнал не сохранён. Проверьте отмеченные строки."

    def get_queryset(self):
        # Будущие занятия открыть нельзя: отмечать ещё некого
        return Lesson.objects.filter(
            date__lte=timezone.localdate()
        ).select_related("group__course__language", "group__teacher", "room")

    def get_title(self):
        return f"Занятие группы {self.object.group}"

    def get_success_url(self):
        return reverse("office_lesson", args=[self.object.pk])

    def form_valid(self, form):
        with transaction.atomic():
            response = super().form_valid(form)
        messages.success(self.request, "Журнал сохранён.")
        return response
