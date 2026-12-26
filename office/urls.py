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
    path("groups/", views.GroupsView.as_view(), name="office_groups"),
    path("groups/<int:pk>/", views.GroupView.as_view(), name="office_group"),
    path("journal/", views.JournalView.as_view(), name="office_journal"),
    path(
        "journal/<int:pk>/", views.LessonView.as_view(), name="office_lesson"
    ),
]
