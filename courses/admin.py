"""Справочники, группы и расписание в панели администратора."""

from datetime import timedelta

from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils.html import format_html

from .forms import ScheduleForm
from .models import Course, Group, Language, Lesson, Level, Room, Teacher
from .schedule import make_lessons

WEEK = timedelta(days=7)


@admin.register(Level)
class LevelAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "position")


@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    list_display = ("number", "floor", "seats", "equipment")
    search_fields = ("number",)


@admin.register(Language)
class LanguageAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "color")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "language",
        "level",
        "hours",
        "price",
        "is_active",
    )
    list_filter = ("language", "level", "is_active")
    search_fields = ("title", "description")
    prepopulated_fields = {"slug": ("title",)}
    actions = ("show", "hide")

    @admin.action(description="Показать выбранные курсы на сайте")
    def show(self, request, courses):
        count = courses.update(is_active=True)
        messages.success(request, f"Показано курсов: {count}.")

    @admin.action(description="Скрыть выбранные курсы с сайта")
    def hide(self, request, courses):
        count = courses.update(is_active=False)
        messages.success(request, f"Скрыто курсов: {count}.")


@admin.register(Teacher)
class TeacherAdmin(admin.ModelAdmin):
    list_display = ("full_name", "language_list", "experience")
    list_filter = ("languages",)
    search_fields = ("full_name",)
    filter_horizontal = ("languages",)

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("languages")

    @admin.display(description="языки")
    def language_list(self, teacher):
        return ", ".join(str(item) for item in teacher.languages.all())


@admin.register(Group)
class GroupAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "course",
        "teacher",
        "start_date",
        "status",
        "schedule",
    )
    list_filter = ("status", "course__language", "teacher")
    search_fields = ("code", "course__title", "teacher__full_name")
    autocomplete_fields = ("course", "teacher")
    date_hierarchy = "start_date"
    actions = ("start",)

    def get_queryset(self, request):
        groups = super().get_queryset(request)
        return groups.select_related("course", "teacher").annotate(
            lesson_count=Count("lessons")
        )

    @admin.display(description="занятий")
    def schedule(self, group):
        if group.lesson_count:
            return group.lesson_count
        address = reverse("admin:courses_group_schedule", args=[group.pk])
        return format_html('<a href="{}">Составить расписание</a>', address)

    @admin.action(description="Начать занятия в выбранных группах")
    def start(self, request, groups):
        count = groups.filter(status=Group.Status.OPEN).update(
            status=Group.Status.ACTIVE
        )
        messages.success(request, f"Начали занятия групп: {count}.")

    def get_urls(self):
        view = self.admin_site.admin_view(self.make_schedule)
        address = path(
            "<int:pk>/schedule/", view, name="courses_group_schedule"
        )
        return [address, *super().get_urls()]

    def make_schedule(self, request, pk):
        """Составляет расписание группы сразу на весь курс."""
        group = get_object_or_404(Group, pk=pk)
        back = redirect("admin:courses_group_changelist")
        if group.lessons.exists():
            messages.error(request, "Расписание группы уже составлено.")
            return back
        form = ScheduleForm(request.POST or None)
        if form.is_valid():
            try:
                lessons = make_lessons(group, **form.cleaned_data)
            except ValidationError as error:
                form.add_error(None, error)
            else:
                last = lessons[-1].date
                messages.success(
                    request,
                    f"Группа {group}: занятий {len(lessons)}, "
                    f"последнее {last:%d.%m.%Y}.",
                )
                return back
        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "group": group,
            "form": form,
            "title": f"Расписание группы {group}",
        }
        return TemplateResponse(request, "admin/schedule.html", context)


@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    list_display = ("group", "date", "start_time", "end_time", "room", "topic")
    list_filter = ("group__course__language", "room", "group")
    search_fields = ("group__code", "topic", "group__teacher__full_name")
    autocomplete_fields = ("group", "room")
    date_hierarchy = "date"
    list_select_related = ("group", "room")
    actions = ("move_to_next_week",)

    @admin.action(description="Перенести выбранные занятия на неделю позже")
    def move_to_next_week(self, request, lessons):
        if lessons.filter(attendance__isnull=False).exists():
            messages.error(
                request, "Занятия с отметками в журнале перенести нельзя."
            )
            return
        # С последнего занятия, чтобы не столкнуться с соседним из выбранных
        lessons = lessons.order_by("-date")
        try:
            with transaction.atomic():
                for lesson in lessons:
                    lesson.date += WEEK
                    lesson.full_clean()
                    lesson.save()
        except ValidationError as error:
            text = " ".join(error.messages)
            messages.error(request, f"Перенос отменён. {lesson}: {text}")
        else:
            messages.success(request, f"Перенесено занятий: {len(lessons)}.")
