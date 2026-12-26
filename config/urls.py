"""Адреса страниц сайта."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from content import views as content
from courses import views as courses
from office.views import ContractDocumentView
from study import views as study
from users import views as users


def info(address, name, title):
    """Страница с постоянным текстом из templates/content/<name>.html."""
    view = content.InfoView.as_view(
        template_name=f"content/{name}.html", title=title
    )
    return path(address, view, name=name)


urlpatterns = [
    path("admin/", admin.site.urls),
    path("", courses.HomeView.as_view(), name="home"),
    path("languages/", courses.LanguageListView.as_view(), name="languages"),
    path(
        "languages/<slug:slug>/",
        courses.LanguageView.as_view(),
        name="language",
    ),
    path("levels/", courses.LevelListView.as_view(), name="levels"),
    path("courses/", courses.CourseListView.as_view(), name="courses"),
    path("courses/<slug:slug>/", courses.CourseView.as_view(), name="course"),
    path("groups/", courses.GroupListView.as_view(), name="groups"),
    path("schedule/", courses.ScheduleView.as_view(), name="schedule"),
    path("prices/", courses.PriceListView.as_view(), name="prices"),
    path("teachers/", courses.TeacherListView.as_view(), name="teachers"),
    path("teachers/<int:pk>/", courses.TeacherView.as_view(), name="teacher"),
    path("news/", content.NewsListView.as_view(), name="news"),
    path("news/<slug:slug>/", content.NewsView.as_view(), name="news_item"),
    path("contacts/", content.ContactsView.as_view(), name="contacts"),
    path("login/", users.LoginView.as_view(), name="login"),
    path("logout/", users.LogoutView.as_view(), name="logout"),
    path("register/", users.RegisterView.as_view(), name="register"),
    path("profile/", users.ProfileView.as_view(), name="profile"),
    path("profile/password/", users.PasswordView.as_view(), name="password"),
    path("account/", study.AccountView.as_view(), name="account"),
    path(
        "account/applications/",
        study.ApplicationListView.as_view(),
        name="applications",
    ),
    path(
        "account/applications/new/",
        study.ApplicationCreateView.as_view(),
        name="apply",
    ),
    path(
        "account/applications/<int:pk>/cancel/",
        study.ApplicationCancelView.as_view(),
        name="application_cancel",
    ),
    path(
        "account/schedule/", study.MyScheduleView.as_view(), name="my_schedule"
    ),
    path("account/progress/", study.ProgressView.as_view(), name="progress"),
    path(
        "account/contracts/",
        study.ContractListView.as_view(),
        name="contracts",
    ),
    path(
        "account/materials/",
        study.MaterialListView.as_view(),
        name="materials",
    ),
    path(
        "account/materials/<int:pk>/",
        study.MaterialView.as_view(),
        name="material",
    ),
    path("office/", include("office.urls")),
    path(
        "contracts/<int:pk>/word/",
        ContractDocumentView.as_view(),
        name="contract_word",
    ),
    info("about/", "about", "О курсах"),
    info("enroll/", "enroll", "Как записаться"),
    info("faq/", "faq", "Вопросы и ответы"),
    info("privacy/", "privacy", "Обработка персональных данных"),
]

# Открыто раздаются только фотографии преподавателей. Учебные материалы лежат
# в той же папке media, но выдаются через MaterialView с проверкой доступа.
if settings.DEBUG:
    urlpatterns += static(
        f"{settings.MEDIA_URL}teachers/",
        document_root=settings.MEDIA_ROOT / "teachers",
    )
