import os
from typing import Optional, Union, List
from datetime import datetime
import sqlalchemy as sa
from werkzeug.security import check_password_hash, generate_password_hash
from flask_login import UserMixin
from flask import url_for
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import String, ForeignKey, DateTime, Text, Integer, MetaData


class Base(DeclarativeBase):
    # Соглашения об именовании ограничений (constraints) и индексов.
    # Alembic использует их при генерации миграций, чтобы имена были предсказуемы.
    metadata = MetaData(naming_convention={
        "ix": 'ix_%(column_0_label)s',
        "uq": "uq_%(table_name)s_%(column_0_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        "pk": "pk_%(table_name)s"
    })

# Единственный экземпляр SQLAlchemy на всё приложение.
# db.init_app(app) вызывается позже в app.py, чтобы избежать циклических импортов.
db = SQLAlchemy(model_class=Base)


class Category(Base):
    """Категория курсов (например, «Программирование»). Поддерживает вложенность через parent_id."""
    __tablename__ = 'categories'

    id = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    # Ссылка на родительскую категорию — позволяет строить дерево категорий.
    parent_id: Mapped[Optional[int]] = mapped_column(ForeignKey("categories.id"))

    def __repr__(self):
        return '<Category %r>' % self.name


class User(Base, UserMixin):
    """
    Пользователь системы. UserMixin добавляет методы is_authenticated, is_active и др.,
    которые требует Flask-Login.
    """
    __tablename__ = 'users'

    id: Mapped[int] = mapped_column(primary_key=True)
    first_name: Mapped[str] = mapped_column(String(100))
    last_name: Mapped[str] = mapped_column(String(100))
    # Отчество необязательно — Mapped[Optional[...]] означает NULL в БД.
    middle_name: Mapped[Optional[str]] = mapped_column(String(100))
    # unique=True гарантирует, что два пользователя не могут иметь одинаковый логин.
    login: Mapped[str] = mapped_column(String(100), unique=True)
    # Пароль никогда не хранится в открытом виде — только хэш.
    password_hash: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(default=datetime.now)

    def set_password(self, password):
        """Хэширует пароль и сохраняет хэш. Вызывается при создании/смене пароля."""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        """Проверяет, совпадает ли введённый пароль с сохранённым хэшем."""
        return check_password_hash(self.password_hash, password)

    @property
    def full_name(self):
        """Возвращает полное имя: «Фамилия Имя Отчество»."""
        return ' '.join([self.last_name, self.first_name, self.middle_name or ''])

    def __repr__(self):
        return '<User %r>' % self.login


class Course(Base):
    """Учебный курс. Содержит описание, изображение, автора и агрегированный рейтинг."""
    __tablename__ = 'courses'

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    short_desc: Mapped[str] = mapped_column(Text)
    full_desc: Mapped[str] = mapped_column(Text)
    # Рейтинг хранится как сумма оценок и их количество.
    # Среднее вычисляется в свойстве rating — это быстрее, чем агрегатный запрос каждый раз.
    rating_sum: Mapped[int] = mapped_column(default=0)
    rating_num: Mapped[int] = mapped_column(default=0)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"))
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    background_image_id: Mapped[str] = mapped_column(ForeignKey("images.id"))
    created_at: Mapped[datetime] = mapped_column(default=datetime.now)

    # ORM-отношения: позволяют обращаться к связанным объектам как к атрибутам.
    author: Mapped["User"] = relationship()
    # lazy=False загружает категорию сразу (JOIN), а не отдельным запросом при первом обращении.
    category: Mapped["Category"] = relationship(lazy=False)
    bg_image: Mapped["Image"] = relationship()
    # Все отзывы к курсу; back_populates связывает с Review.course.
    reviews: Mapped[List["Review"]] = relationship(back_populates="course")

    def __repr__(self):
        return '<Course %r>' % self.name

    @property
    def rating(self):
        """Средняя оценка курса. Возвращает 0, если отзывов ещё нет."""
        if self.rating_num > 0:
            return self.rating_sum / self.rating_num
        return 0


class Review(Base):
    """Отзыв пользователя о курсе. Содержит оценку (0–5) и текстовый комментарий."""
    __tablename__ = 'reviews'

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Оценка — целое число от 0 до 5. Валидация диапазона на стороне формы.
    rating: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(default=datetime.now)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))

    # Обратная ссылка на курс; back_populates синхронизирует с Course.reviews.
    course: Mapped["Course"] = relationship(back_populates="reviews")
    # Автор отзыва — нужен для отображения имени в шаблоне.
    user: Mapped["User"] = relationship()

    def __repr__(self):
        return '<Review %r>' % self.id


class Image(db.Model):
    """Загруженное изображение. Хранится на диске; в БД — метаданные и хэш для дедупликации."""
    __tablename__ = 'images'

    # UUID в виде строки — гарантирует уникальность имён файлов на диске.
    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    file_name: Mapped[str] = mapped_column(String(100))
    mime_type: Mapped[str] = mapped_column(String(100))
    # MD5-хэш содержимого файла. unique=True обеспечивает дедупликацию: один файл — одна запись.
    md5_hash: Mapped[str] = mapped_column(String(100), unique=True)
    # object_id и object_type — опциональная привязка изображения к сущности (курс, профиль и т.п.).
    object_id: Mapped[Optional[int]]
    object_type: Mapped[Optional[str]] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(default=datetime.now)

    def __repr__(self):
        return '<Image %r>' % self.file_name

    @property
    def storage_filename(self):
        """Имя файла на диске: <uuid>.<оригинальное расширение>."""
        _, ext = os.path.splitext(self.file_name)
        return self.id + ext

    @property
    def url(self):
        """URL для получения изображения через маршрут /images/<id>."""
        return url_for('image', image_id=self.id)
