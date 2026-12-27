"""Показатели работы курсов для панели администратора."""

from decimal import Decimal

from django import forms
from django.db.models import (
    Avg,
    Count,
    F,
    IntegerField,
    OuterRef,
    Q,
    Subquery,
    Sum,
)
from django.db.models.functions import Cast, Coalesce, Round, TruncMonth

from content.models import Feedback
from courses.models import Group, Language
from users.models import User

from .models import Application, Attendance, Enrollment, Payment


class PeriodForm(forms.Form):
    """Период отчёта. Пустая граница означает «без ограничения»."""

    start = forms.DateField(
        label="С даты",
        required=False,
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
    )
    end = forms.DateField(
        label="По дату",
        required=False,
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
    )

    def clean(self):
        data = super().clean()
        start, end = data.get("start"), data.get("end")
        if start and end and start > end:
            raise forms.ValidationError("Начало периода позже окончания.")
        return data


def summary():
    """Короткие показатели для главной страницы панели."""
    return [
        ("Слушателей", User.objects.filter(role=User.Role.CLIENT).count()),
        ("Учатся сейчас", studying()),
        (
            "Новых заявок",
            Application.objects.filter(status=Application.Status.NEW).count(),
        ),
        (
            "Вопросов без ответа",
            Feedback.objects.filter(is_processed=False).count(),
        ),
    ]


def studying():
    """Число слушателей, у которых есть действующий договор."""
    active = Enrollment.objects.filter(is_active=True)
    return active.values("client").distinct().count()


def in_period(field, start, end):
    """Условие: дата попадает в период, границы включены."""
    condition = Q()
    if start:
        condition &= Q(**{f"{field}__gte": start})
    if end:
        condition &= Q(**{f"{field}__lte": end})
    return condition


def report(start=None, end=None):
    contracts = Enrollment.objects.filter(
        in_period("contract_date", start, end)
    )
    payments = Payment.objects.filter(in_period("paid_at", start, end))
    marks = Attendance.objects.filter(in_period("lesson__date", start, end))
    attendance = marks.aggregate(
        total=Count("pk"),
        visited=Count("pk", filter=Q(is_present=True)),
        grade=Avg("grade"),
    )
    if attendance["total"]:
        share = attendance["visited"] / attendance["total"]
        attendance["percent"] = round(100 * share)
    return {
        "contracts": contracts.count(),
        "contracts_sum": contracts.aggregate(sum=Sum("price"))["sum"] or 0,
        "received": payments.aggregate(sum=Sum("amount"))["sum"] or 0,
        "attendance": attendance,
        "months": payments.annotate(month=TruncMonth("paid_at"))
        .values("month")
        .annotate(count=Count("pk"), sum=Sum("amount"))
        .order_by("month"),
        "languages": languages(contracts, payments),
        "groups": Group.objects.exclude(status=Group.Status.FINISHED)
        .select_related("course")
        .annotate(
            taken=Count("enrollments", filter=Q(enrollments__is_active=True))
        )
        .annotate(
            percent=Cast(
                Round(100.0 * F("taken") / F("capacity")), IntegerField()
            )
        )
        .order_by("-percent", "code"),
    }


def languages(contracts, payments):
    """Договоры и оплаты по языкам.

    Суммы считаются отдельными подзапросами: при общем соединении таблиц
    стоимость договора повторилась бы столько раз, сколько по нему оплат.
    """

    def total(items, path, value):
        return Subquery(
            items.order_by()
            .filter(**{path: OuterRef("pk")})
            .values(path)
            .annotate(result=value)
            .values("result")
        )

    language = "group__course__language"
    return Language.objects.annotate(
        contracts=Coalesce(total(contracts, language, Count("pk")), 0),
        price=Coalesce(total(contracts, language, Sum("price")), Decimal(0)),
        received=Coalesce(
            total(payments, f"enrollment__{language}", Sum("amount")),
            Decimal(0),
        ),
    ).order_by("-contracts", "name")
