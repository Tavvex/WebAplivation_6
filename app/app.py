# Точка входа Flask-приложения «Образовательный портал».
# Здесь создаётся экземпляр приложения, подключаются расширения и регистрируются блюпринты.
from flask import Flask, render_template, send_from_directory
from flask_migrate import Migrate
from sqlalchemy.exc import SQLAlchemyError
from models import db, Category, Image
from auth import bp as auth_bp, init_login_manager
from courses import bp as courses_bp

app = Flask(__name__)
# application — псевдоним для совместимости с некоторыми хостинг-платформами (например, uWSGI).
application = app

# Загружаем конфигурацию из config.py (SECRET_KEY, SQLALCHEMY_DATABASE_URI и др.).
app.config.from_pyfile('config.py')

# Инициализируем SQLAlchemy, передавая ему приложение.
db.init_app(app)

# Flask-Migrate добавляет команды `flask db init/migrate/upgrade` для управления схемой БД.
migrate = Migrate(app, db)

# Настраиваем Flask-Login: какой маршрут — страница входа, какое сообщение показывать.
init_login_manager(app)


@app.errorhandler(SQLAlchemyError)
def handle_sqlalchemy_error(err):
    """Перехватывает ошибки БД и возвращает понятное сообщение вместо трейсбека."""
    error_msg = ('Возникла ошибка при подключении к базе данных. '
                 'Повторите попытку позже.')
    return f'{error_msg} (Подробнее: {err})', 500


# Регистрируем блюпринты: auth отвечает за /auth/*, courses — за /courses/*.
app.register_blueprint(auth_bp)
app.register_blueprint(courses_bp)


@app.route('/')
def index():
    # Главная страница: показывает список категорий для поиска курсов.
    categories = db.session.execute(db.select(Category)).scalars()
    return render_template(
        'index.html',
        categories=categories,
    )


@app.route('/images/<image_id>')
def image(image_id):
    """
    Отдаёт файл изображения по его UUID.
    Изображения хранятся в папке media/images под именем <uuid>.<расширение>.
    """
    img = db.get_or_404(Image, image_id)
    return send_from_directory(app.config['UPLOAD_FOLDER'],
                               img.storage_filename)
