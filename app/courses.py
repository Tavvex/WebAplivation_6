# Блюпринт для всех операций с курсами: каталог, создание, просмотр, отзывы.
from flask import Blueprint, render_template, request, flash, redirect, url_for
from flask_login import login_required, current_user
from sqlalchemy.exc import IntegrityError
from models import db, Course, Category, User, Review
from tools import CoursesFilter, ImageSaver

# Все маршруты блюпринта доступны по префиксу /courses.
bp = Blueprint('courses', __name__, url_prefix='/courses')

# Список полей формы создания курса, которые передаются напрямую в модель Course.
COURSE_PARAMS = [
    'author_id', 'name', 'category_id', 'short_desc', 'full_desc'
]

# Словарь меток для числовых оценок отзывов (0 — худшая, 5 — лучшая).
RATING_LABELS = {
    0: 'Ужасно',
    1: 'Плохо',
    2: 'Неудовлетворительно',
    3: 'Удовлетворительно',
    4: 'Хорошо',
    5: 'Отлично',
}


def params():
    """Извлекает из формы только поля из COURSE_PARAMS. None вместо пустой строки."""
    return { p: request.form.get(p) or None for p in COURSE_PARAMS }


def search_params():
    """Читает параметры поиска из строки URL (?name=...&category_ids=...)."""
    return {
        'name': request.args.get('name'),
        # getlist собирает все значения одного параметра (для множественного выбора категорий).
        'category_ids': [x for x in request.args.getlist('category_ids') if x],
    }


@bp.context_processor
def inject_rating_labels():
    """Делает RATING_LABELS доступным во всех шаблонах блюпринта courses без явной передачи."""
    return {'RATING_LABELS': RATING_LABELS}


@bp.route('/')
def index():
    """Каталог курсов с поиском по названию и фильтром по категории."""
    courses = CoursesFilter(**search_params()).perform()
    # paginate() выполняет LIMIT/OFFSET и возвращает объект с метаданными страницы.
    pagination = db.paginate(courses)
    courses = pagination.items
    categories = db.session.execute(db.select(Category)).scalars()
    return render_template('courses/index.html',
                           courses=courses,
                           categories=categories,
                           pagination=pagination,
                           search_params=search_params())


@bp.route('/new')
@login_required
def new():
    """Форма создания нового курса. Только для авторизованных пользователей."""
    course = Course()
    categories = db.session.execute(db.select(Category)).scalars()
    users = db.session.execute(db.select(User)).scalars()
    return render_template('courses/new.html',
                           categories=categories,
                           users=users,
                           course=course)


@bp.route('/create', methods=['POST'])
@login_required
def create():
    """Сохраняет новый курс. Если загружено изображение — сохраняет его через ImageSaver."""
    f = request.files.get('background_img')
    img = None
    course = Course()
    try:
        if f and f.filename:
            img = ImageSaver(f).save()

        image_id = img.id if img else None
        course = Course(**params(), background_image_id=image_id)
        db.session.add(course)
        db.session.commit()
    except IntegrityError as err:
        # IntegrityError возникает, например, при нарушении уникальности или NOT NULL.
        flash(f'Возникла ошибка при записи данных в БД. Проверьте корректность введённых данных. ({err})', 'danger')
        db.session.rollback()
        categories = db.session.execute(db.select(Category)).scalars()
        users = db.session.execute(db.select(User)).scalars()
        return render_template('courses/new.html',
                            categories=categories,
                            users=users,
                            course=course)

    flash(f'Курс {course.name} был успешно добавлен!', 'success')
    return redirect(url_for('courses.index'))


@bp.route('/<int:course_id>')
def show(course_id):
    """Страница просмотра курса. Показывает последние 5 отзывов и форму для нового."""
    course = db.get_or_404(Course, course_id)

    # Последние 5 отзывов для блока «Отзывы» на странице курса.
    recent_reviews = db.session.execute(
        db.select(Review)
        .where(Review.course_id == course_id)
        .order_by(Review.created_at.desc())
        .limit(5)
    ).scalars().all()

    # Отзыв текущего пользователя — если есть, показываем его вместо формы.
    user_review = None
    if current_user.is_authenticated:
        user_review = db.session.execute(
            db.select(Review).where(
                Review.course_id == course_id,
                Review.user_id == current_user.id
            )
        ).scalar()

    return render_template('courses/show.html',
                           course=course,
                           recent_reviews=recent_reviews,
                           user_review=user_review)


@bp.route('/<int:course_id>/reviews')
def reviews(course_id):
    """Страница всех отзывов к курсу с сортировкой и постраничной навигацией."""
    course = db.get_or_404(Course, course_id)
    # Порядок сортировки берётся из ?sort=... (new | positive | negative).
    sort_order = request.args.get('sort', 'new')
    page = request.args.get('page', 1, type=int)

    query = db.select(Review).where(Review.course_id == course_id)

    if sort_order == 'positive':
        # Сначала лучшие оценки, при равенстве — новые.
        query = query.order_by(Review.rating.desc(), Review.created_at.desc())
    elif sort_order == 'negative':
        # Сначала худшие оценки, при равенстве — новые.
        query = query.order_by(Review.rating.asc(), Review.created_at.desc())
    else:
        # По умолчанию: сначала самые новые.
        query = query.order_by(Review.created_at.desc())

    # per_page=5 — количество отзывов на одной странице.
    pagination = db.paginate(query, page=page, per_page=5)

    user_review = None
    if current_user.is_authenticated:
        user_review = db.session.execute(
            db.select(Review).where(
                Review.course_id == course_id,
                Review.user_id == current_user.id
            )
        ).scalar()

    return render_template('courses/reviews.html',
                           course=course,
                           pagination=pagination,
                           sort_order=sort_order,
                           user_review=user_review)


@bp.route('/<int:course_id>/reviews/create', methods=['POST'])
@login_required
def create_review(course_id):
    """Создаёт отзыв и пересчитывает рейтинг курса. Один пользователь — один отзыв на курс."""
    course = db.get_or_404(Course, course_id)

    # Проверяем, не оставлял ли пользователь отзыв раньше.
    existing = db.session.execute(
        db.select(Review).where(
            Review.course_id == course_id,
            Review.user_id == current_user.id
        )
    ).scalar()

    if existing:
        flash('Вы уже оставили отзыв на этот курс.', 'warning')
    else:
        rating = request.form.get('rating', type=int)
        text = request.form.get('text', '').strip()

        review = Review(
            rating=rating,
            text=text,
            course_id=course_id,
            user_id=current_user.id
        )
        db.session.add(review)

        # Обновляем агрегированный рейтинг курса: прибавляем новую оценку к сумме и счётчику.
        course.rating_sum += rating
        course.rating_num += 1

        db.session.commit()
        flash('Ваш отзыв успешно добавлен!', 'success')

    return redirect(url_for('courses.show', course_id=course_id))
