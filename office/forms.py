"""Формы кабинета менеджера."""

from django import forms
from django.utils import timezone

from content.models import MATERIAL_TYPES, Material
from courses.models import Course, Group, Language, Lesson
from study.models import Application, Attendance, Enrollment, Payment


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


class GroupFilterForm(forms.Form):
    """Отбор групп."""

    q = forms.CharField(
        label="Шифр, курс или преподаватель", max_length=100, required=False
    )
    status = forms.ChoiceField(
        label="Статус",
        choices=[("", "Все"), *Group.Status.choices],
        required=False,
    )
    language = forms.ModelChoiceField(
        Language.objects.all(),
        label="Язык",
        required=False,
        to_field_name="slug",
        empty_label="Все языки",
    )


class JournalFilterForm(forms.Form):
    """Отбор занятий, которые уже начались."""

    group = forms.ModelChoiceField(
        Group.objects.order_by("code"),
        label="Группа",
        required=False,
        empty_label="Все группы",
    )
    state = forms.ChoiceField(
        label="Отметки",
        choices=[("", "Все занятия"), ("empty", "Только без отметок")],
        required=False,
    )
    day = forms.DateField(
        label="Дата",
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
    )


class LessonForm(forms.ModelForm):
    """Журнал занятия: тема, посещение и оценка каждого слушателя."""

    GRADES = [("", "–"), (5, "5"), (4, "4"), (3, "3"), (2, "2")]

    class Meta:
        model = Lesson
        fields = ["topic"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        marks = {
            mark.enrollment_id: mark for mark in self.instance.attendance.all()
        }
        self.enrollments = self.instance.listeners()
        for enrollment in self.enrollments:
            mark = marks.get(enrollment.pk)
            self.fields[f"present_{enrollment.pk}"] = forms.BooleanField(
                required=False, initial=mark.is_present if mark else True
            )
            self.fields[f"grade_{enrollment.pk}"] = forms.TypedChoiceField(
                choices=self.GRADES,
                coerce=int,
                empty_value=None,
                required=False,
                initial=mark.grade if mark else None,
            )

    def rows(self):
        """Строки таблицы: слушатель и два его поля."""
        return [
            (item, self[f"present_{item.pk}"], self[f"grade_{item.pk}"])
            for item in self.enrollments
        ]

    def clean(self):
        data = super().clean()
        for item in self.enrollments:
            grade = f"grade_{item.pk}"
            if data.get(grade) and not data.get(f"present_{item.pk}"):
                self.add_error(grade, "Отсутствующему оценка не ставится.")
        return data

    def save(self, commit=True):
        lesson = super().save(commit)
        for item in self.enrollments:
            Attendance.objects.update_or_create(
                lesson=lesson,
                enrollment=item,
                defaults={
                    "is_present": self.cleaned_data[f"present_{item.pk}"],
                    "grade": self.cleaned_data[f"grade_{item.pk}"],
                },
            )
        return lesson


class ClientFilterForm(forms.Form):
    """Поиск слушателей."""

    q = forms.CharField(
        label="ФИО, телефон или почта", max_length=100, required=False
    )
    state = forms.ChoiceField(
        label="Обучение",
        choices=[
            ("", "Все"),
            ("studying", "Учатся сейчас"),
            ("free", "Сейчас не учатся"),
        ],
        required=False,
    )


class ContractFilterForm(forms.Form):
    """Отбор договоров."""

    q = forms.CharField(
        label="Слушатель или номер договора", max_length=100, required=False
    )
    group = forms.ModelChoiceField(
        Group.objects.order_by("code"),
        label="Группа",
        required=False,
        empty_label="Все группы",
    )
    state = forms.ChoiceField(
        label="Оплата",
        choices=[("", "Все"), ("debt", "Есть долг"), ("paid", "Оплачены")],
        required=False,
    )


class PaymentForm(forms.ModelForm):
    """Новая оплата по договору."""

    class Meta:
        model = Payment
        fields = ["amount", "method", "paid_at"]
        labels = {"amount": "Сумма, ₽", "paid_at": "Дата оплаты"}
        widgets = {
            "paid_at": forms.DateInput(
                format="%Y-%m-%d", attrs={"type": "date"}
            )
        }

    def __init__(self, *args, enrollment, **kwargs):
        super().__init__(*args, **kwargs)
        self.instance.enrollment = enrollment

    def clean_paid_at(self):
        return not_in_future(self.cleaned_data["paid_at"])


class QuestionFilterForm(forms.Form):
    """Отбор вопросов с сайта."""

    q = forms.CharField(
        label="Имя, почта или текст", max_length=100, required=False
    )
    state = forms.ChoiceField(
        label="Состояние",
        choices=[("", "Без ответа"), ("done", "С ответом"), ("all", "Все")],
        required=False,
    )


class MaterialFilterForm(forms.Form):
    """Отбор учебных материалов."""

    q = forms.CharField(label="Название", max_length=100, required=False)
    course = forms.ModelChoiceField(
        Course.objects.all(),
        label="Курс",
        required=False,
        empty_label="Все курсы",
    )


class MaterialForm(forms.ModelForm):
    """Загрузка файла с компьютера."""

    class Meta:
        model = Material
        fields = ["course", "title", "file"]
        help_texts = {
            "file": f"Форматы: {', '.join(MATERIAL_TYPES)}. "
            "Не больше 20 МБ.",
        }
        widgets = {
            "file": forms.FileInput(
                attrs={"accept": ",".join(f".{x}" for x in MATERIAL_TYPES)}
            )
        }
