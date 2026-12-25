"""Адреса страниц сайта."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path

from content import views as content
from courses import views as courses


def info(address, name, title):
    """Страница с постоянным текстом из templates/content/<name>.html."""
    view = content.InfoView.as_view(template_name=f"content/{name}.html", title=title)
    return path(address, view, name=name)


urlpatterns = [
    path("admin/", admin.site.urls),
    path("", courses.HomeView.as_view(), name="home"),
    path("languages/", courses.LanguageListView.as_view(), name="languages"),
    path("languages/<slug:slug>/", courses.LanguageView.as_view(), name="language"),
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
    info("about/", "about", "О курсах"),
    info("enroll/", "enroll", "Как записаться"),
    info("faq/", "faq", "Вопросы и ответы"),
    info("privacy/", "privacy", "Обработка персональных данных"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
