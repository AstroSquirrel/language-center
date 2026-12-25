"""Форма заявки на обучение."""

from django import forms

from courses.models import Course

from .models import Application


class ApplicationForm(forms.ModelForm):
    """Заявка. Слушатель берётся из учётной записи, а не из формы."""

    class Meta:
        model = Application
        fields = ["course", "comment"]
        labels = {"comment": "Пожелания (не обязательно)"}
        help_texts = {
            "comment": "Например, удобные дни и время или нужная группа"
        }
        widgets = {
            "comment": forms.Textarea(attrs={"rows": 4, "maxlength": 1000})
        }

    def __init__(self, *args, client, **kwargs):
        super().__init__(*args, **kwargs)
        self.client = client
        self.instance.client = client
        self.fields["course"].queryset = Course.objects.filter(is_active=True)
        self.fields["course"].empty_label = "Выберите курс"

    def clean_comment(self):
        # Браузер передаёт перенос строки двумя знаками, а считает одним
        comment = self.cleaned_data["comment"].replace("\r\n", "\n").strip()
        if len(comment) > 1000:
            raise forms.ValidationError("Не больше 1000 символов.")
        return comment

    def clean_course(self):
        course = self.cleaned_data["course"]
        open_statuses = [Application.Status.NEW, Application.Status.IN_WORK]
        if self.client.applications.filter(
            course=course, status__in=open_statuses
        ).exists():
            raise forms.ValidationError(
                "Ваша заявка на этот курс уже рассматривается."
            )
        if self.client.enrollments.filter(
            group__course=course, is_active=True
        ).exists():
            raise forms.ValidationError("Вы уже учитесь на этом курсе.")
        return course
