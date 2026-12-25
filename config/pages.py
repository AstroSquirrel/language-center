"""Заголовок страницы и «хлебные крошки» для представлений сайта."""

from django.contrib import messages
from django.urls import reverse


class PageMixin:
    """Передаёт в шаблон заголовок и цепочку ссылок до текущей страницы.

    parents – список пар (название, имя маршрута) для промежуточных разделов.
    """

    title = ""
    parents = ()

    def get_title(self):
        return self.title or str(self.object)

    def get_parents(self):
        return [(name, reverse(route)) for name, route in self.parents]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["title"] = self.get_title()
        context["crumbs"] = self.get_parents()
        return context


class FormErrorMixin:
    """Всплывающее сообщение, если форма заполнена с ошибками."""

    error_message = "Данные не сохранены. Проверьте отмеченные поля."

    def form_invalid(self, form):
        messages.error(self.request, self.error_message)
        return super().form_invalid(form)
