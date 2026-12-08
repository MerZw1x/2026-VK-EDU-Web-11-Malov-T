# 2026-VK-EDU-Web-11-Malov-T

**404** - сервис вопросов и ответов

## ДЗ 1 - статическая вёрстка

- Список новых вопросов - `public/index.html`
- Вопрос с ответами - `public/question.html`
- Задать вопрос - `public/ask.html`
- Вход - `public/login.html`
- Регистрация - `public/signup.html`
- Настройки профиля - `public/profile.html`
- Базовый шаблон - `public/base.html`

## Как открыть вёрстку

Откройте `public/index.html` в браузере двойным кликом: установка зависимостей не нужна.

Через Live Server: откройте папку проекта в VS Code, установите расширение **Live Server**, нажмите правой кнопкой на `public/index.html` и выберите **Open with Live Server**.

Альтернатива - из корня проекта выполнить `python3 -m http.server 8000 --directory public` и открыть http://localhost:8000/.

## ДЗ 2–4 - Django и PostgreSQL

Сайт работает с PostgreSQL 16. Типовые выборки находятся в QuerySet/Manager,
вопросы и ответы пагинируются; повторные голоса ограничены на уровне БД.
В ДЗ 4 подключены авторизация, регистрация, редактирование профиля, создание
вопросов и ответов, а также AJAX-голосование и выбор правильного ответа.

| Адрес | Страница |
|---|---|
| `/` | Новые вопросы |
| `/hot/` | Лучшие вопросы |
| `/tag/<slug>/` | Вопросы по существующему тегу |
| `/question/<id>/` | Вопрос с ответами |
| `/ask/`, `/login/`, `/signup/`, `/profile/` | Формы |
| `/logout/` | Выход через POST с возвратом на текущую страницу |
| `/search/?q=<запрос>` | Поисковые подсказки в JSON |
| `/admin/` | Административная панель |

### Возможности ДЗ 4

- Регистрация создаёт пользователя и связанный профиль. Пароли проверяются стандартными валидаторами Django.
- Вход поддерживает безопасный `next`; выход выполняется POST-запросом с CSRF-токеном.
- Профиль доступен только авторизованному пользователю: можно изменить email, никнейм и аватар.
- Аватары сохраняются в `media/avatars/` со случайными именами. Допустимы JPEG, PNG и WebP размером не больше 2 МБ; при отсутствии картинки показывается заглушка.
- Вопросы и ответы создаются через ModelForm. Теги вводятся через запятую: не больше трёх уникальных тегов, латинские буквы, цифры и дефис.
- После добавления ответа открывается нужная страница пагинации с якорем на новый ответ.
- Лайки и дизлайки вопросов и ответов обновляют рейтинг без перезагрузки. Повтор одинаковой оценки запрещён, противоположная оценка заменяет прежнюю.
- Только автор вопроса может выбрать правильный ответ. Выбор другого ответа снимает прежнюю отметку, повторное нажатие снимает текущую.
- Ошибки форм выводятся рядом с полями, текстовые значения сохраняются. Пароли и файлы при ошибке нужно выбрать или ввести заново.

## ДЗ 5

- Django хранит кэш в Redis DB 10. Celery использует DB 11 как брокер, а RedBeat хранит расписание в DB 12.
- Сайдбар показывает 10 популярных тегов за последние 90 дней и 10 авторов с лучшими вопросами или ответами за последние семь дней. Beat запускает пересчёт каждые 20 минут. При пустом кэше Django сам получает данные из PostgreSQL и заполняет кэш.
- После добавления ответа Worker публикует событие в канал Centrifugo `questions:<id>`. Первая страница ответов добавляет карточку без перезагрузки. На следующих страницах появляется уведомление.
- Отдельная задача отправляет письмо автору вопроса через MailDev. Полученные письма видны в локальном веб-интерфейсе MailDev.
- PostgreSQL ищет по заголовку и тексту вопроса через GIN-индекс. Поле в шапке показывает ссылки на найденные вопросы после паузы в 300 мс.


```bash
cp -n .env.docker.example .env.docker
cp -n config.example.json config.json
# Для запуска Django или Celery на хосте:
cp -n .env.local.example .env.local
```

Заполните заглушки в локальных файлах. Если оба окружения используют одну БД, задайте одинаковые `DB_NAME`, `DB_USER` и `DB_PASSWORD`. Значения для Centrifugo должны совпадать в Django и серверном конфиге:


Настройте `client.allowed_origins` для адреса сайта, который открываете в браузере. По умолчанию сайт открывается на `http://127.0.0.1:8000`, а браузер подключается к WebSocket на порту 8005.

| Сервис | Из локального Django или Worker | Из контейнеров Compose |
|---|---|---|
| PostgreSQL | `127.0.0.1:5433` | `db:5432` |
| Redis | `127.0.0.1:6379` | `redis:6379` |
| Centrifugo HTTP API | `http://127.0.0.1:8005/api` | `http://centrifugo:8000/api` |
| MailDev SMTP | `127.0.0.1:1025` | `maildev:1025` |

## Запуск через Docker Compose

На новой базе сначала запустите зависимости и примените миграции одним процессом, затем поднимите приложение:

```bash
docker compose --env-file .env.docker up -d --wait db redis centrifugo maildev
docker compose --env-file .env.docker run --rm --build --no-deps web python manage.py check
docker compose --env-file .env.docker up -d --build
```


## Локальный запуск Django и Celery

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
docker compose --env-file .env.docker up -d --wait db redis centrifugo maildev
set -a
source ./.env.local
set +a
python manage.py migrate
python manage.py runserver
```

Для событий и писем запустите Worker в отдельном терминале:

```bash
source .venv/bin/activate
set -a
source ./.env.local
set +a
celery -A application worker --loglevel=info
```

Для периодического пересчёта кэша в ещё одном терминале с тем же окружением:

```bash
celery -A application beat --loglevel=info
```

## Администратор и тестовые данные

Локально, после загрузки окружения:

```bash
python manage.py createsuperuser
```

Войдите на `/admin/`

При запуске через Docker создайте администратора командой:

```bash
docker compose --env-file .env.docker exec web python manage.py createsuperuser
```

### Наполнение БД

Локально:

```bash
python manage.py fill_db 2
python manage.py fill_db 10000
```

Каждый запуск добавляет новую порцию, не удаляя прежние записи

### Схема БД

![](docs/images/database-schema.png)

## ДЗ 6. Gunicorn и Nginx

```bash
docker compose --env-file .env.docker up -d --wait db redis centrifugo maildev worker beat
pip install -r requirements.txt
set -a
source ./.env.local
set +a
python manage.py migrate
python manage.py collectstatic
```

Запустите команды в трех терминалах из корня проекта

```bash
gunicorn --config conf/gunicorn.py application.wsgi:application
gunicorn --config conf/gunicorn_another.py application.wsgi:application
gunicorn --bind 127.0.0.1:8081 test_wsgi:application
```

### Результаты замеров

Пять прогонов AB по 1000 запросов с параллельностью 10, размер ответа 183–185 байт, ошибок 0. Nginx отдал статику в 5 раз быстрее gunicorn. Прогретый `proxy_cache` увеличил пропускную способность динамического ответа в 11 раз по сравнению с проксированием без кэша. Полный вывод - в benchmarks/.
