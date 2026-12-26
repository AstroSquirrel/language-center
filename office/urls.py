"""Адреса кабинета менеджера."""

from django.urls import path

from . import views

urlpatterns = [
    path("", views.OfficeView.as_view(), name="office"),
]
