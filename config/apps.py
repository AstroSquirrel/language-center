from django.contrib.admin.apps import AdminConfig


class PanelConfig(AdminConfig):
    """Подключает свою панель администратора вместо стандартной."""

    default_site = "config.panel.Panel"
