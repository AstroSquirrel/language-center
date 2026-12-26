"""Проверка загружаемых файлов: размер и содержимое."""

from zipfile import BadZipFile, ZipFile

from django.core.exceptions import ValidationError
from django.template.defaultfilters import filesizeformat
from django.utils.deconstruct import deconstructible

# Папка внутри архива, по которой отличаются документы Microsoft Office
OFFICE_FOLDERS = {"docx": "word/", "xlsx": "xl/", "pptx": "ppt/"}


@deconstructible
class MaxSize:
    """Файл не больше заданного числа мегабайт."""

    def __init__(self, megabytes):
        self.megabytes = megabytes

    def __call__(self, file):
        limit = self.megabytes * 1024 * 1024
        if file.size > limit:
            raise ValidationError(
                f"Файл слишком большой: {filesizeformat(file.size)}. "
                f"Можно загрузить не больше {self.megabytes} МБ."
            )

    def __eq__(self, other):
        return isinstance(other, MaxSize) and self.megabytes == other.megabytes


def validate_content(file):
    """Содержимое соответствует расширению.

    Не даёт загрузить программу, переименованную, например, в .pdf.
    """
    extension = file.name.rsplit(".", 1)[-1].lower()
    file.seek(0)
    start = file.read(4)
    file.seek(0)
    if extension == "pdf":
        is_valid = start == b"%PDF"
    elif extension == "mp3":
        # Файл начинается с описания ID3 или сразу со звука
        is_sound = start[:1] == b"\xff" and start[1:2] >= b"\xe0"
        is_valid = start[:3] == b"ID3" or is_sound
    elif extension in OFFICE_FOLDERS:
        is_valid = is_office_file(file, OFFICE_FOLDERS[extension])
    else:
        is_valid = False
    if not is_valid:
        raise ValidationError(
            "Файл повреждён или его расширение не соответствует содержимому."
        )


def is_office_file(file, folder):
    """Файл – архив, внутри которого есть папка документа Office."""
    try:
        with ZipFile(file) as archive:
            names = archive.namelist()
    except BadZipFile:
        return False
    finally:
        file.seek(0)
    return any(name.startswith(folder) for name in names)
