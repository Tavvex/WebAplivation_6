# Блюпринт аутентификации: регистрирует маршруты /auth/login и /auth/logout.
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import LoginManager, login_user, logout_user, login_required
from models import db, User

# Все маршруты блюпринта доступны по префиксу /auth.
bp = Blueprint('auth', __name__, url_prefix='/auth')


def init_login_manager(app):
    """Инициализирует Flask-Login и привязывает его к приложению."""
    login_manager = LoginManager()
    # Маршрут, на который перенаправляется неаутентифицированный пользователь.
    login_manager.login_view = 'auth.login'
    # Сообщение, которое показывается при попытке зайти на защищённую страницу.
    login_manager.login_message = 'Для доступа к данной странице необходимо пройти процедуру аутентификации.'
    login_manager.login_message_category = 'warning'
    # Регистрируем функцию загрузки пользователя по ID из сессии.
    login_manager.user_loader(load_user)
    login_manager.init_app(app)


def load_user(user_id):
    """Вызывается Flask-Login при каждом запросе для восстановления пользователя из сессии."""
    user = db.session.execute(db.select(User).filter_by(id=user_id)).scalar()
    return user


@bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        login = request.form.get('login')
        password = request.form.get('password')
        if login and password:
            # Ищем пользователя по логину в БД.
            user = db.session.execute(db.select(User).filter_by(login=login)).scalar()
            # check_password сравнивает введённый пароль с хэшем в БД.
            if user and user.check_password(password):
                login_user(user)
                flash('Вы успешно аутентифицированы.', 'success')
                # Параметр next содержит адрес страницы, на которую пользователь шёл изначально.
                next = request.args.get('next')
                return redirect(next or url_for('index'))
        flash('Введены неверные логин и/или пароль.', 'danger')
    return render_template('auth/login.html')


@bp.route('/logout')
@login_required
def logout():
    # Очищает сессию пользователя — после этого current_user становится анонимным.
    logout_user()
    return redirect(url_for('index'))
