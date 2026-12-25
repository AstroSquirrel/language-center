"""Новости, контакты с формой обратной связи и справочные страницы."""

from django.contrib import messages
from django.urls import reverse_lazy
from django.views.generic import CreateView, DetailView, ListView, TemplateView

from config.pages import FormErrorMixin, PageMixin

from .forms import FeedbackForm
from .models import News


class NewsListView(PageMixin, ListView):
    """Лента новостей."""

    template_name = "content/news_list.html"
    title = "Новости"
    context_object_name = "news"
    paginate_by = 6
    queryset = News.objects.filter(is_published=True)


class NewsView(PageMixin, DetailView):
    """Отдельная новость."""

    template_name = "content/news.html"
    parents = [("Новости", "news")]
    queryset = News.objects.filter(is_published=True)


class ContactsView(FormErrorMixin, PageMixin, CreateView):
    """Контакты и форма обратной связи."""

    template_name = "content/contacts.html"
    title = "Контакты"
    form_class = FeedbackForm
    success_url = reverse_lazy("contacts")
    error_message = "Вопрос не отправлен. Проверьте отмеченные поля."

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(
            self.request, "Вопрос отправлен. Ответ придёт на указанную почту."
        )
        return response


class InfoView(PageMixin, TemplateView):
    """Страница с постоянным текстом: шаблон и заголовок задаются в urls.py."""
