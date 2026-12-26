"""Личный кабинет слушателя.

Каждая страница выбирает данные через request.user, поэтому увидеть
чужие заявки, договоры или материалы нельзя, даже если подменить
номер в адресе.
"""

from django.contrib import messages
from django.db import IntegrityError, transaction
from django.db.models import Avg, Count, Prefetch, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, ListView, TemplateView

from config.pages import FormErrorMixin, PageMixin
from content.models import Material
from courses.models import Course, Lesson
from courses.views import ScheduleView
from users.access import RoleRequiredMixin
from users.models import User

from .forms import ApplicationForm
from .models import Application, Attendance


class ClientPage(RoleRequiredMixin, PageMixin):
    """Общие настройки страниц кабинета: доступ только для слушателя."""

    roles = [User.Role.CLIENT]
    parents = [("Личный кабинет", "account")]


def client_lessons(client):
    """Занятия групп, в которых слушатель сейчас учится."""
    return Lesson.objects.filter(
        group__enrollments__client=client, group__enrollments__is_active=True
    ).select_related(
        "group__course__language",
        "group__course__level",
        "group__teacher",
        "room",
    )


def client_materials(client):
    """Материалы курсов, на которых слушатель сейчас учится."""
    return (
        Material.objects.filter(
            course__groups__enrollments__client=client,
            course__groups__enrollments__is_active=True,
        )
        .select_related("course__language")
        .distinct()
    )


class AccountView(ClientPage, TemplateView):
    """Главная страница кабинета: занятия, заявки и остаток к оплате."""

    template_name = "study/account.html"
    title = "Личный кабинет"
    parents = []

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        client = self.request.user
        enrollments = client.enrollments.select_related("group__course")
        context.update(
            enrollments=enrollments,
            is_studying=any(item.is_active for item in enrollments),
            debt=sum(item.debt for item in enrollments),
            lessons=client_lessons(client).filter(
                date__gte=timezone.localdate()
            )[:3],
            applications=client.applications.filter(
                status__in=[Application.Status.NEW, Application.Status.IN_WORK]
            ).select_related("course"),
        )
        return context


class ApplicationListView(ClientPage, ListView):
    """Все заявки слушателя."""

    template_name = "study/applications.html"
    title = "Мои заявки"
    context_object_name = "applications"

    def get_queryset(self):
        return self.request.user.applications.select_related(
            "course__language"
        )


class ApplicationCreateView(ClientPage, FormErrorMixin, CreateView):
    """Новая заявка. Курс можно передать в адресе: ?course=english-a1."""

    template_name = "study/application_form.html"
    title = "Новая заявка"
    parents = ClientPage.parents + [("Мои заявки", "applications")]
    form_class = ApplicationForm
    success_url = reverse_lazy("applications")
    error_message = "Заявка не отправлена. Проверьте отмеченные поля."

    def get_form_kwargs(self):
        return super().get_form_kwargs() | {"client": self.request.user}

    def get_initial(self):
        slug = self.request.GET.get("course", "").replace("\0", "")
        return {
            "course": Course.objects.filter(slug=slug, is_active=True).first()
        }

    def form_valid(self, form):
        try:
            with transaction.atomic():
                self.object = form.save()
        except IntegrityError:
            # Заявки пришли одновременно: вторую отклонила база данных
            form.add_error(
                "course", "Ваша заявка на этот курс уже рассматривается."
            )
            return self.form_invalid(form)
        messages.success(
            self.request, "Заявка отправлена. Менеджер ответит в этом разделе."
        )
        return redirect(self.success_url)


class ApplicationCancelView(RoleRequiredMixin, View):
    """Отмена заявки, которую ещё не начали рассматривать."""

    roles = [User.Role.CLIENT]
    http_method_names = ["post"]

    def post(self, request, pk):
        application = get_object_or_404(request.user.applications, pk=pk)
        # Условие в запросе: менеджер мог только что взять заявку в работу
        cancelled = request.user.applications.filter(
            pk=pk, status=Application.Status.NEW
        ).update(
            status=Application.Status.CANCELLED, updated_at=timezone.now()
        )
        if cancelled:
            messages.success(request, f"{application} отменена.")
        else:
            application.refresh_from_db()
            status = application.get_status_display().lower()
            messages.error(
                request, f"{application} {status}, отменить её нельзя."
            )
        return redirect("applications")


class MyScheduleView(ClientPage, ScheduleView):
    """Расписание только своих групп."""

    template_name = "study/schedule.html"
    title = "Моё расписание"

    def get_lessons(self):
        return client_lessons(self.request.user)


class ProgressView(ClientPage, ListView):
    """Посещаемость и оценки по каждой группе."""

    template_name = "study/progress.html"
    title = "Посещаемость и оценки"
    context_object_name = "enrollments"

    def get_queryset(self):
        marks = Attendance.objects.select_related("lesson").order_by(
            "-lesson__date"
        )
        return (
            self.request.user.enrollments.select_related(
                "group__course__language", "group__teacher"
            )
            .prefetch_related(Prefetch("attendance", marks, to_attr="marks"))
            .annotate(
                total=Count("attendance"),
                visited=Count(
                    "attendance", filter=Q(attendance__is_present=True)
                ),
                average=Avg("attendance__grade"),
            )
            .order_by("-is_active", "-contract_date")
        )


class ContractListView(ClientPage, ListView):
    """Договоры и оплаты."""

    template_name = "study/contracts.html"
    title = "Договоры и оплаты"
    context_object_name = "enrollments"

    def get_queryset(self):
        return self.request.user.enrollments.select_related(
            "group__course__language"
        ).prefetch_related("payments")


class MaterialListView(ClientPage, ListView):
    """Учебные материалы курсов слушателя."""

    template_name = "study/materials.html"
    title = "Учебные материалы"
    context_object_name = "materials"

    def get_queryset(self):
        return client_materials(self.request.user)


class MaterialView(RoleRequiredMixin, View):
    """Скачивание материала: слушатель этого курса или менеджер."""

    roles = [User.Role.CLIENT, User.Role.MANAGER]

    def get(self, request, pk):
        materials = Material.objects.all()
        if request.user.is_client:
            materials = client_materials(request.user)
        material = get_object_or_404(materials, pk=pk)
        if material.size is None:
            raise Http404("Файл не найден")
        extension = material.file.name.rsplit(".", 1)[-1]
        return FileResponse(
            material.file.open(),
            as_attachment=True,
            filename=f"{material.title}.{extension}",
        )
