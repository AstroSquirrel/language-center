"""Ограничение доступа к страницам по роли."""

from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin


class RoleRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Гостя отправляет на вход, пользователю с другой ролью отвечает отказом (403)."""

    roles = ()

    def test_func(self):
        return self.request.user.role in self.roles

    def handle_no_permission(self):
        # Вошедшего пользователя нет смысла снова отправлять на страницу входа
        self.raise_exception = self.request.user.is_authenticated
        return super().handle_no_permission()
