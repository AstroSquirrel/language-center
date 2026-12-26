"""Формы поиска и отбора на открытых страницах."""

from datetime import date, time

from django import forms
from django.core.validators import MaxValueValidator, MinValueValidator

from .models import Language, Level, Room, Teacher


class CourseFilterForm(forms.Form):
    """Отбор курсов по языку, уровню и словам в названии."""

    q = forms.CharField(
        label="Название или описание", max_length=100, required=False
    )
    language = forms.ModelChoiceField(
        Language.objects.all(),
        label="Язык",
        required=False,
        to_field_name="slug",
        empty_label="Все языки",
    )
    level = forms.ModelChoiceField(
        Level.objects.all(),
        label="Уровень",
        required=False,
        to_field_name="code",
        empty_label="Все уровни",
    )


class ScheduleFilterForm(forms.Form):
    """Отбор занятий в расписании."""

    language = forms.ModelChoiceField(
        Language.objects.all(),
        label="Язык",
        required=False,
        to_field_name="slug",
        empty_label="Все языки",
    )
    teacher = forms.ModelChoiceField(
        Teacher.objects.all(),
        label="Преподаватель",
        required=False,
        empty_label="Все преподаватели",
    )
    week = forms.DateField(
        required=False,
        widget=forms.HiddenInput,
        validators=[
            MinValueValidator(date(2020, 1, 1)),
            MaxValueValidator(date(2100, 1, 1)),
        ],
    )


class ScheduleForm(forms.Form):
    """Дни и время занятий группы для составления расписания."""

    DAYS = [
        (0, "понедельник"),
        (1, "вторник"),
        (2, "среда"),
        (3, "четверг"),
        (4, "пятница"),
        (5, "суббота"),
    ]

    days = forms.TypedMultipleChoiceField(
        label="Дни недели",
        choices=DAYS,
        coerce=int,
        widget=forms.CheckboxSelectMultiple,
    )
    begin = forms.TimeField(
        label="Начало занятия",
        help_text="Занятие длится 90 минут.",
        widget=forms.TimeInput(attrs={"type": "time"}),
        validators=[
            MinValueValidator(time(8)),
            MaxValueValidator(time(20)),
        ],
    )
    room = forms.ModelChoiceField(
        Room.objects.all(), label="Аудитория", empty_label="Выберите аудиторию"
    )
