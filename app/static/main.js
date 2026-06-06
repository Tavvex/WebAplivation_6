'use strict';

/**
 * Обработчик выбора фонового изображения курса.
 * Читает файл через FileReader и показывает превью прямо на странице,
 * не отправляя файл на сервер до сабмита формы.
 */
function imagePreviewHandler(event) {
    if (event.target.files && event.target.files[0]) {
        let reader = new FileReader();
        reader.onload = function (e) {
            // Находим тег <img> внутри блока превью и подставляем base64-строку как src.
            let img = document.querySelector('.background-preview > img');
            img.src = e.target.result;
            // При первом выборе скрываем подпись-заглушку и показываем изображение.
            if (img.classList.contains('d-none')) {
                let label = document.querySelector('.background-preview > label');
                label.classList.add('d-none');
                img.classList.remove('d-none');
            }
        }
        // readAsDataURL читает файл и кодирует его в base64 — результат приходит в reader.onload.
        reader.readAsDataURL(event.target.files[0]);
    }
}

/**
 * Делает всю строку курса в каталоге кликабельной.
 * URL страницы курса хранится в атрибуте data-url элемента .row.
 */
function openLink(event) {
    let row = event.target.closest('.row');
    if (row.dataset.url) {
        window.location = row.dataset.url;
    }
}


window.onload = function() {
    // Подключаем превью только если на странице есть поле загрузки изображения.
    let background_img_field = document.getElementById('background_img');
    if (background_img_field) {
        background_img_field.onchange = imagePreviewHandler;
    }
    // Навешиваем обработчик клика на каждую строку в списке курсов.
    for (let course_elm of document.querySelectorAll('.courses-list .row')) {
        course_elm.onclick = openLink;
    }
}
