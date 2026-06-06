import os

# Секретный ключ для подписи сессий и CSRF-токенов. В продакшене заменить на случайную строку.
SECRET_KEY = 'secret-key'

# Строка подключения к базе данных.
# Для локальной разработки используется SQLite — файл project.db создаётся рядом с приложением.
SQLALCHEMY_DATABASE_URI = 'sqlite:///project.db'
# Для работы с MySQL-сервером университета раскомментировать строку ниже и заполнить реквизиты.
# SQLALCHEMY_DATABASE_URI = 'mysql+mysqlconnector://user:password@std-mysql.ist.mospolytech.ru/db_name'

# Отключает устаревший механизм отслеживания изменений объектов SQLAlchemy (экономит память).
SQLALCHEMY_TRACK_MODIFICATIONS = False

# Выводит все SQL-запросы в консоль — удобно при отладке, отключить в продакшене.
SQLALCHEMY_ECHO = True

# Абсолютный путь к папке, куда сохраняются загружаемые изображения курсов.
UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'media', 'images')
