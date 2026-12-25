"""Форма обратной связи."""

from django import forms

from .models import Feedback


class FeedbackForm(forms.ModelForm):
    """Обращение посетителя. Скрытое поле website заполняют только боты."""

    consent = forms.BooleanField(
        label="Согласен на обработку персональных данных",
        error_messages={
            "required": "Без согласия обращение отправить нельзя."
        },
    )
    website = forms.CharField(required=False)

    class Meta:
        model = Feedback
        fields = ["name", "email", "text"]
        labels = {"name": "Как к вам обращаться", "text": "Вопрос"}
        widgets = {
            "name": forms.TextInput(attrs={"autocomplete": "name"}),
            "email": forms.EmailInput(attrs={"autocomplete": "email"}),
            "text": forms.Textarea(attrs={"rows": 6}),
        }

    def clean_text(self):
        text = self.cleaned_data["text"].strip()
        if len(text) < 10:
            raise forms.ValidationError(
                "Опишите вопрос подробнее, хотя бы 10 символов."
            )
        return text

    def clean_website(self):
        if self.cleaned_data["website"]:
            raise forms.ValidationError("Обращение похоже на спам.")
        return ""
