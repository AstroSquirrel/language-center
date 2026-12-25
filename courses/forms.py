"""Формы поиска и отбора на открытых страницах."""

from datetime import date

from django import forms
from django.core.validators import MaxValueValidator, MinValueValidator

from .models import Language, Level, Teacher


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
