"""Открытые страницы о языках, курсах, группах и расписании."""

import re
from datetime import timedelta
from itertools import groupby

from django.db.models import Count, Min, Q
from django.utils import timezone
from django.views.generic import DetailView, ListView, TemplateView

from config.pages import PageMixin
from content.models import News

from .forms import CourseFilterForm, ScheduleFilterForm
from .models import Course, Group, Language, Lesson, Level, Teacher


def open_groups():
    """Группы, в которые идёт набор."""
    return Group.objects.filter(
        status=Group.Status.OPEN, course__is_active=True
    ).select_related("course__language", "course__level", "teacher")


class HomeView(PageMixin, TemplateView):
    """Главная: таблица «язык – уровень», ближайшие группы и новости."""

    template_name = "home.html"
    title = "Главная"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        levels = list(Level.objects.all())
        # Курс на пересечении языка и уровня; если курса нет, ячейка пустая
        courses = {}
        for course in Course.objects.filter(is_active=True).select_related(
            "level"
        ):
            courses.setdefault((course.language_id, course.level_id), course)
        context["levels"] = levels
        context["board"] = [
            (
                language,
                [
                    (level, courses.get((language.pk, level.pk)))
                    for level in levels
                ],
            )
            for language in Language.objects.all()
        ]
        context["groups"] = open_groups().order_by("start_date")[:4]
        context["news"] = News.objects.filter(is_published=True)[:3]
        return context


class LanguageListView(PageMixin, ListView):
    """Список языков с числом курсов."""

    template_name = "courses/language_list.html"
    title = "Языки"
    context_object_name = "languages"
    queryset = Language.objects.annotate(
        course_count=Count("courses", filter=Q(courses__is_active=True)),
        price_from=Min("courses__price", filter=Q(courses__is_active=True)),
    ).order_by("name")


class LanguageView(PageMixin, DetailView):
    """Страница языка: курсы и преподаватели."""

    model = Language
    template_name = "courses/language.html"
    parents = [("Языки", "languages")]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["courses"] = self.object.courses.filter(
            is_active=True
        ).select_related("language", "level")
        context["teachers"] = self.object.teachers.prefetch_related(
            "languages"
        )
        return context


class LevelListView(PageMixin, ListView):
    """Описание уровней владения языком."""

    template_name = "courses/level_list.html"
    title = "Уровни"
    context_object_name = "levels"
    queryset = Level.objects.annotate(
        course_count=Count("courses", filter=Q(courses__is_active=True))
    ).order_by("code")


class CourseListView(PageMixin, ListView):
    """Каталог курсов с поиском и отбором."""

    template_name = "courses/course_list.html"
    title = "Курсы"
    context_object_name = "courses"
    paginate_by = 9

    def get_queryset(self):
        self.form = CourseFilterForm(self.request.GET)
        courses = Course.objects.filter(is_active=True).select_related(
            "language", "level"
        )
        self.form.is_valid()  # поля с ошибкой просто не попадут в cleaned_data
        data = self.form.cleaned_data
        for word in data.get("q", "").split():
            courses = courses.filter(self.search(word))
        if data.get("language"):
            courses = courses.filter(language=data["language"])
        if data.get("level"):
            courses = courses.filter(level=data["level"])
        return courses

    @staticmethod
    def search(word):
        """Слово есть в курсе, языке или уровне. Буквы е и ё равны."""
        pattern = re.sub("[её]", "[её]", re.escape(word.lower()))
        fields = ("title", "description", "language__name", "level__code")
        condition = Q()
        for field in fields:
            condition |= Q(**{f"{field}__iregex": pattern})
        return condition

    def get_context_data(self, **kwargs):
        return super().get_context_data(form=self.form, **kwargs)


class CourseView(PageMixin, DetailView):
    """Страница курса с группами, в которые можно записаться.

    Скрытый курс в каталоге не показывается, но его страница открывается:
    на неё ведут ссылки из расписания и договоров.
    """

    template_name = "courses/course.html"
    parents = [("Курсы", "courses")]
    queryset = Course.objects.select_related("language", "level")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["groups"] = (
            open_groups().filter(course=self.object).order_by("start_date")
        )
        return context


class GroupListView(PageMixin, ListView):
    """Группы, в которые открыт набор."""

    template_name = "courses/group_list.html"
    title = "Набор в группы"
    context_object_name = "groups"

    def get_queryset(self):
        return open_groups().order_by("start_date", "code")


class PriceListView(PageMixin, ListView):
    """Стоимость обучения по всем курсам."""

    template_name = "courses/price_list.html"
    title = "Стоимость"
    context_object_name = "courses"
    queryset = Course.objects.filter(is_active=True).select_related(
        "language", "level"
    )


class TeacherListView(PageMixin, ListView):
    """Список преподавателей."""

    template_name = "courses/teacher_list.html"
    title = "Преподаватели"
    context_object_name = "teachers"
    queryset = Teacher.objects.prefetch_related("languages")


class TeacherView(PageMixin, DetailView):
    """Страница преподавателя и его группы."""

    model = Teacher
    template_name = "courses/teacher.html"
    parents = [("Преподаватели", "teachers")]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["groups"] = self.object.groups.exclude(
            status=Group.Status.FINISHED
        ).select_related("course__language", "course__level", "teacher")
        return context


class ScheduleView(PageMixin, TemplateView):
    """Расписание на неделю с отбором по языку и преподавателю."""

    template_name = "courses/schedule.html"
    title = "Расписание"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        form = ScheduleFilterForm(self.request.GET)
        form.is_valid()
        data = form.cleaned_data

        lessons = self.get_lessons()
        if data.get("language"):
            lessons = lessons.filter(group__course__language=data["language"])
        if data.get("teacher"):
            lessons = lessons.filter(group__teacher=data["teacher"])

        # Если неделя не выбрана, открывается неделя ближайшего занятия,
        # а когда все занятия уже прошли – неделя последнего
        today = timezone.localdate()
        nearest = (
            lessons.filter(date__gte=today).order_by("date").first()
            or lessons.order_by("date").last()
        )
        day = data.get("week") or (nearest.date if nearest else today)
        monday = day - timedelta(days=day.weekday())
        sunday = monday + timedelta(days=6)

        week = lessons.filter(date__range=(monday, sunday)).order_by(
            "date", "start_time"
        )
        context.update(
            form=form,
            nearest_week=nearest and self.week_url(nearest.date),
            days=[
                (date, list(items))
                for date, items in groupby(week, lambda x: x.date)
            ],
            monday=monday,
            sunday=sunday,
            previous_week=self.week_url(monday - timedelta(days=7)),
            next_week=self.week_url(monday + timedelta(days=7)),
        )
        return context

    def get_lessons(self):
        """Все занятия. В личном кабинете метод переопределён."""
        return Lesson.objects.select_related(
            "group__course__language",
            "group__course__level",
            "group__teacher",
            "room",
        )

    def week_url(self, monday):
        """Ссылка на другую неделю с сохранением выбранных отборов."""
        params = self.request.GET.copy()
        params["week"] = monday.isoformat()
        return f"?{params.urlencode()}"
