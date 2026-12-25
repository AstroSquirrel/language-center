"""Общая подготовка тестов."""

import os
import tempfile
from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.test import TestCase, override_settings

DEMO_PASSWORD = "Pokaz-test-481"


def load_demo_data():
    """Загружает данные для показа с паролем, который известен тестам."""
    with mock.patch.dict(os.environ, DEMO_PASSWORD=DEMO_PASSWORD):
        call_command("demo_data", stdout=StringIO())


class DemoDataTestCase(TestCase):
    """Тесты на данных для показа. Файлы пишутся во временную папку."""

    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.enterClassContext(override_settings(MEDIA_ROOT=folder.name))
        super().setUpClass()

    @classmethod
    def setUpTestData(cls):
        load_demo_data()
