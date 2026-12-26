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
    path(
        "groups/<int:pk>/word/",
        views.GroupDocumentView.as_view(),
        name="office_group_word",
    ),
    path(
        "groups/<int:pk>/excel/",
        views.GroupExcelView.as_view(),
        name="office_group_excel",
    ),
    path("journal/", views.JournalView.as_view(), name="office_journal"),
    path(
        "journal/<int:pk>/", views.LessonView.as_view(), name="office_lesson"
    ),
    path("materials/", views.MaterialsView.as_view(), name="office_materials"),
    path("materials/new/", views.UploadView.as_view(), name="office_upload"),
    path("clients/", views.ClientsView.as_view(), name="office_clients"),
    path(
        "clients/excel/",
        views.ClientsExcelView.as_view(),
        name="office_clients_excel",
    ),
    path(
        "clients/<int:pk>/", views.ClientView.as_view(), name="office_client"
    ),
    path("contracts/", views.ContractsView.as_view(), name="office_contracts"),
    path(
        "contracts/excel/",
        views.ContractsExcelView.as_view(),
        name="office_contracts_excel",
    ),
    path(
        "contracts/<int:pk>/",
        views.ContractView.as_view(),
        name="office_contract",
    ),
    path("questions/", views.QuestionsView.as_view(), name="office_questions"),
]
