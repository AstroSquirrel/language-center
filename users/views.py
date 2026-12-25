"""Вход, регистрация и личные данные."""

from django.contrib import messages
from django.contrib.auth import login, views as auth
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, resolve_url
from django.urls import reverse, reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.generic import CreateView, UpdateView

from config.pages import FormErrorMixin, PageMixin

from .forms import LoginForm, ProfileForm, RegisterForm
from .models import User


class LoginView(PageMixin, auth.LoginView):
    """Вход. После него открывается запрошенная страница или кабинет."""

    template_name = "users/login.html"
    title = "Вход"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def get_default_redirect_url(self):
        return resolve_url(self.request.user.start_page)

    def form_valid(self, form):
        messages.success(self.request, f"Вы вошли как {form.get_user()}.")
        return super().form_valid(form)


class LogoutView(auth.LogoutView):
    """Выход. Выполняется только по кнопке (запрос POST)."""

    next_page = reverse_lazy("home")

    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        messages.success(request, "Вы вышли из учётной записи.")
        return response


class RegisterView(FormErrorMixin, PageMixin, CreateView):
    """Регистрация слушателя, после неё сразу выполняется вход."""

    template_name = "users/register.html"
    title = "Регистрация"
    form_class = RegisterForm
    error_message = "Регистрация не завершена. Проверьте отмеченные поля."

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect(request.user.start_page)
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        try:
            with transaction.atomic():
                user = form.save()
        except IntegrityError:
            # Такой же логин или почту секунду назад занял другой человек
            form.add_error(None, "Такой логин или почта уже заняты.")
            return self.form_invalid(form)
        login(self.request, user)
        messages.success(
            self.request, "Регистрация прошла успешно. Можно выбирать курс."
        )
        # Если человек пришёл со страницы курса, возвращаем его к заявке
        target = self.request.POST.get("next", "")
        if url_has_allowed_host_and_scheme(
            target, allowed_hosts={self.request.get_host()}
        ):
            return redirect(target)
        return redirect(user.start_page)

    def get_context_data(self, **kwargs):
        target = self.request.POST.get("next") or self.request.GET.get(
            "next", ""
        )
        return super().get_context_data(next=target, **kwargs)


class AccountCrumbsMixin(FormErrorMixin, PageMixin):
    """Слушателю в «хлебных крошках» показывает личный кабинет."""

    def get_parents(self):
        parents = super().get_parents()
        if self.request.user.is_client:
            parents.insert(0, ("Личный кабинет", reverse("account")))
        return parents


class ProfileView(LoginRequiredMixin, AccountCrumbsMixin, UpdateView):
    """Личные данные. Доступны пользователю с любой ролью."""

    template_name = "users/profile.html"
    title = "Личные данные"
    form_class = ProfileForm
    success_url = reverse_lazy("profile")

    def get_object(self, queryset=None):
        # Отдельный объект: ошибка в форме не должна менять имя в шапке сайта
        return User.objects.get(pk=self.request.user.pk)

    def form_valid(self, form):
        messages.success(self.request, "Личные данные сохранены.")
        return super().form_valid(form)


class PasswordView(AccountCrumbsMixin, auth.PasswordChangeView):
    """Смена пароля."""

    template_name = "users/password.html"
    title = "Смена пароля"
    parents = [("Личные данные", "profile")]
    success_url = reverse_lazy("profile")

    def form_valid(self, form):
        messages.success(self.request, "Пароль изменён.")
        return super().form_valid(form)
