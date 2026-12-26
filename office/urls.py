"""Адреса кабинета менеджера."""

from django.urls import path

from . import views

urlpatterns = [
    path("", views.OfficeView.as_view(), name="office"),
    path(
        "applications/",
        views.ApplicationsView.as_view(),
        name="office_applications",
    ),
    path(
        "applications/<int:pk>/",
        views.ApplicationView.as_view(),
        name="office_application",
    ),
]
