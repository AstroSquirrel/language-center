"""Панель администратора: вход по роли, показатели и статистика."""

from django.contrib import admin
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.template.response import TemplateResponse
from django.urls import path


class Panel(admin.AdminSite):
    """Стандартная панель Django с проверкой роли и страницей статистики."""

    site_header = "Курсы иностранных языков"
    site_title = "Панель администратора"
    index_title = "Панель администратора"

    def has_permission(self, request):
        user = request.user
        return user.is_active and getattr(user, "role", None) == "admin"

    def login(self, request, extra_context=None):
        """Вход общий для всего сайта, отдельной страницы у панели нет."""
        if self.has_permission(request):
            return super().login(request, extra_context)
        if request.user.is_authenticated:
            raise PermissionDenied
        target = request.GET.get("next", request.get_full_path())
        return redirect_to_login(target)

    def logout(self, request, extra_context=None):
        from users.views import LogoutView

        return LogoutView.as_view()(request)

    def get_urls(self):
        view = self.admin_view(self.statistics)
        return [
            path("statistics/", view, name="statistics"),
            *super().get_urls(),
        ]

    def index(self, request, extra_context=None):
        from study.statistics import summary

        return super().index(request, {"summary": summary()})

    def statistics(self, request):
        """Договоры, оплаты и посещаемость за выбранный период."""
        from study.statistics import PeriodForm, report

        form = PeriodForm(request.GET)
        period = form.cleaned_data if form.is_valid() else {}
        data = report(period.get("start"), period.get("end"))
        if "excel" in request.GET and form.is_valid():
            from office.documents import download
            from office.tables import statistics_book

            return download(statistics_book(data), "Статистика.xlsx")
        context = {
            **self.each_context(request),
            **data,
            "form": form,
            "title": "Статистика",
        }
        return TemplateResponse(request, "admin/statistics.html", context)
