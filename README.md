# LinguaCards

Веб-приложение для изучения английской лексики по методу интервального повторения (spaced repetition).

!!Шпаргалка: последовательность запуска после перезагрузки!!

# 1. Запустить Docker Desktop (вручную или из автозагрузки)

# 2. Из корня проекта поднять БД и Redis
docker compose up -d

# 3. Подождать 10-15 секунд, пока БД инициализируется

# 4. Проверить статус
docker compose ps

# 5. Запустить бэкенд
cd backend
source .venv/bin/activate  # или .venv\Scripts\activate в Windows
uvicorn app.main:app --reload


## Требования
- Python 3.12+
- Docker + Docker Compose
- (опционально) Node.js 20+ — для фронтенда (появится в Sprint 2)

## Быстрый старт (бэкенд)

```bash
# 1. Поднять PostgreSQL и Redis
docker compose up -d

# 2. Виртуальное окружение и зависимости
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 3. Конфигурация
cp .env.example .env

# 4. Миграции БД
alembic upgrade head

# 5. Справочники и данные
python -m scripts.seed_levels
python -m scripts.import_words ../data/English_words.xlsx --publish

# 6. Запуск сервера (hot-reload)
uvicorn app.main:app --reload

## Админ-панель (API)
Все эндпоинты `/api/v1/admin/*` требуют роль `admin` и Bearer-токен.
- CRUD слов: `POST/GET/PUT/DELETE /admin/words`
- CRUD примеров: `POST/PUT/DELETE /admin/words/{id}/examples`
- Загрузка медиа: `POST /admin/words/{id}/upload-image`, `/upload-audio`

Медиа хранится локально в `backend/data/media/` и раздаётся по `/media/*`.
Для продакшена заменить на S3-совместимое хранилище (Cloudflare R2).

## Тестирование сессий
- `GET /api/v1/sessions/{id}/test` — генерация теста (2 вопроса на слово, помеченные "знаю" исключаются)
- `POST /api/v1/sessions/{id}/test/answers` — отправка ответа (проверка с допуском 1 опечатки)
- `POST /api/v1/sessions/{id}/test/relearn/{word_id}` — повторный вопрос для проваленного слова (Сценарий 5)
- `GET /api/v1/sessions/{id}/test/results` — итоги с детальной статистикой по каждому слову

Алгоритм интервального повторения обновляет stage автоматически при каждом ответе.

