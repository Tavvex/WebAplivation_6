import hashlib
import uuid
import os
from werkzeug.utils import secure_filename
from flask import current_app
from models import db, Course, Image


class CoursesFilter:
    """
    Строит SQL-запрос для фильтрации курсов по названию и категории.
    Паттерн «строитель»: каждый метод добавляет условие к запросу.
    """

    def __init__(self, name, category_ids):
        self.name = name
        self.category_ids = category_ids
        # Базовый запрос без фильтров — выбирает все курсы.
        self.query = db.select(Course)

    def perform(self):
        """Применяет все фильтры и возвращает запрос, отсортированный по дате создания."""
        self.__filter_by_name()
        self.__filter_by_category_ids()
        return self.query.order_by(Course.created_at.desc())

    def __filter_by_name(self):
        """Фильтрует курсы по подстроке в названии (регистронезависимо)."""
        if self.name:
            self.query = self.query.filter(
                Course.name.ilike('%' + self.name + '%'))

    def __filter_by_category_ids(self):
        """Оставляет только курсы из выбранных категорий."""
        if self.category_ids:
            self.query = self.query.filter(
                Course.category_id.in_(self.category_ids))


class ImageSaver:
    """
    Сохраняет загруженный файл изображения на диск и создаёт запись в таблице images.
    Дедупликация по MD5-хэшу: если такое изображение уже есть — возвращает существующую запись.
    """

    def __init__(self, file):
        # file — объект FileStorage из request.files.
        self.file = file

    def save(self):
        """Основной метод: возвращает объект Image (новый или уже существующий)."""
        # Сначала проверяем, есть ли уже такой файл в БД по хэшу.
        self.img = self.__find_by_md5_hash()
        if self.img is not None:
            return self.img

        # Sanitize имя файла: убираем опасные символы (пробелы, ../, и т.п.).
        file_name = secure_filename(self.file.filename)
        # Создаём запись: id — UUID, чтобы имена файлов на диске не конфликтовали.
        self.img = Image(
            id=str(uuid.uuid4()),
            file_name=file_name,
            mime_type=self.file.mimetype,
            md5_hash=self.md5_hash)
        # Сохраняем файл на диск под именем <uuid>.<расширение>.
        self.file.save(
            os.path.join(current_app.config['UPLOAD_FOLDER'],
                         self.img.storage_filename))
        db.session.add(self.img)
        db.session.commit()
        return self.img

    def __find_by_md5_hash(self):
        """Вычисляет MD5 содержимого файла и ищет совпадение в БД."""
        self.md5_hash = hashlib.md5(self.file.read()).hexdigest()
        # После чтения файла для хэша сбрасываем указатель в начало — иначе сохранится пустой файл.
        self.file.seek(0)
        return db.session.execute(db.select(Image).filter(Image.md5_hash == self.md5_hash)).scalar()
