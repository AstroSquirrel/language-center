"""Формы кабинета менеджера."""

from django import forms
from django.utils import timezone

from courses.models import Group, Language
from study.models import Application, Enrollment


def not_in_future(day):
    """Договор и оплату нельзя оформить будущим числом."""
    if day > timezone.localdate():
        raise forms.ValidationError("Дата ещё не наступила.")
    return day


class ApplicationFilterForm(forms.Form):
    """Отбор заявок. Без отбора показаны заявки, которые ждут решения."""

    STATUSES = [
        ("", "Ждут решения"),
        ("all", "Все заявки"),
        *Application.Status.choices,
    ]

    q = forms.CharField(
        label="Слушатель или телефон", max_length=100, required=False
    )
    status = forms.ChoiceField(
        label="Статус", choices=STATUSES, required=False
    )
    language = forms.ModelChoiceField(
        Language.objects.all(),
        label="Язык",
        required=False,
        to_field_name="slug",
        empty_label="Все языки",
    )


class GroupChoiceField(forms.ModelChoiceField):
    """Список групп, где видно начало занятий и число свободных мест."""

    def label_from_instance(self, group):
        return (
            f"{group.code}, начало {group.start_date:%d.%m.%Y}, "
            f"свободно мест: {group.free_seats}"
        )


class EnrollForm(forms.ModelForm):
    """Зачисление по заявке: выбор группы и условия договора."""

    group = GroupChoiceField(
        Group.objects.none(), label="Группа", empty_label="Выберите группу"
    )
    answer = forms.CharField(
        label="Сообщение слушателю (не обязательно)",
        required=False,
        max_length=1000,
        widget=forms.Textarea(attrs={"rows": 3}),
    )

    class Meta:
        model = Enrollment
        fields = ["group", "contract_date", "price"]
        labels = {"price": "Стоимость, ₽"}
        widgets = {
            "contract_date": forms.DateInput(
                format="%Y-%m-%d", attrs={"type": "date"}
            )
        }

    def __init__(self, *args, application, **kwargs):
        super().__init__(*args, **kwargs)
        self.instance.client = application.client
        self.fields["group"].queryset = (
            application.course.groups.exclude(status=Group.Status.FINISHED)
            .exclude(enrollments__client=application.client)
            .order_by("start_date")
        )

    def clean_contract_date(self):
        return not_in_future(self.cleaned_data["contract_date"])


class RejectForm(forms.Form):
    """Отказ по заявке. Причину слушатель увидит в своём кабинете."""

    reason = forms.CharField(
        label="Причина отказа",
        max_length=1000,
        widget=forms.Textarea(attrs={"rows": 3}),
    )
