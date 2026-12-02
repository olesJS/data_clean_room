# Data Clean Room

> Безпечна платформа для контрольованого обміну даними, перевірки якості та конфіденційної співпраці з даними.

[![Backend](https://img.shields.io/badge/backend-FastAPI-009688?logo=fastapi&logoColor=white)](backend)
[![Frontend](https://img.shields.io/badge/frontend-React%20%2B%20Vite-646CFF?logo=react&logoColor=white)](frontend)
[![Database](https://img.shields.io/badge/database-PostgreSQL%2015-4169E1?logo=postgresql&logoColor=white)](docker-compose.yml)

Data Clean Room об'єднує backend на FastAPI, frontend на React і PostgreSQL у локальний стек розробки, який запускається однією командою Docker Compose.

## ✨ Можливості

- **Контрольований обмін даними** між постачальниками, споживачами та стюардами даних
- **Керування наборами даних** з метаданими, інформацією про файли та контролем доступу
- **Перевірка якості** за YAML-правилами з деталізацією порушень, пошуком дублікатів і розрахунком Quality Score
- **Privacy workflows** для виявлення PII
- **Реєстр правових підстав** з рольовим доступом і журналом аудиту
- **Інтерактивна документація API** через Swagger UI

## 🧱 Архітектура

```text
┌────────────────────┐       ┌────────────────────┐
│  React + Vite      │──────▶│  FastAPI           │
│  Frontend :80      │       │  Backend :8000     │
└────────────────────┘       └─────────┬──────────┘
                                       │
                              ┌────────▼─────────┐
                              │  PostgreSQL 15    │
                              │  Database :5432   │
                              └───────────────────┘
```

Детальна модель предметної області наведена у [діаграмі класів PlantUML](docs/architecture/class-diagram.puml) та її [рендереній версії](docs/architecture/class-diagram.png).

## 🚀 Швидкий старт

### Передумови

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) з Docker Compose
- Git

### Запуск повного стеку

1. Клонуйте репозиторій та перейдіть у каталог проєкту:
```bash
git clone https://github.com/olesJS/data_clean_room.git
cd data_clean_room
```

2. Створіть `.env` файл на основі `.env.example` та згенеруйте криптографічно стійкий `HMAC_KEY`:
```bash
cp .env.example .env
python -c "import secrets; print('HMAC_KEY=' + secrets.token_hex(32))" >> .env
```

3. Запустіть сервіси через Docker Compose:
```bash
docker compose up --build -d
```

> [!NOTE]
> При першому розгортанні або після оновлення схеми міграціями (якщо база вже була ініціалізована локально) виконайте:
> ```bash
> docker compose down -v
> docker compose up --build -d
> ```

### Зупинка стеку

```bash
docker compose down
```

Щоб також видалити локальний volume PostgreSQL:

```bash
docker compose down -v
```

## 🌐 Сервіси

| Сервіс | URL | Призначення |
| --- | --- | --- |
| Frontend | [http://localhost](http://localhost) | React web application |
| Backend API | [http://localhost:8000](http://localhost:8000) | REST API |
| Swagger UI | [http://localhost:8000/docs](http://localhost:8000/docs) | Інтерактивна документація API |
| PostgreSQL | `localhost:5432` | База даних застосунку |

## 🛠️ Локальна розробка

### Backend (FastAPI)

```bash
cd backend
python -m pip install -r requirements.txt
ruff check .
pytest
```

#### Міграції бази даних (Alembic)

Міграції застосовуються автоматично у Docker перед стартом бекенду. Для ручного керування міграціями:

```bash
cd backend
# Застосувати всі міграції до останньої версії:
alembic upgrade head

# Створити нову міграцію після зміни моделей:
alembic revision --autogenerate -m "опис_змін"
```

Запуск API локально:

```bash
uvicorn app.main:app --reload
```

#### Видалення після терміну зберігання (UC-13)

Планувальник працює в процесі backend: перший прохід під час старту, далі кожні `RETENTION_CHECK_INTERVAL_SECONDS` секунд (за замовчуванням `3600`). Набори зі статусом `published` і `retention_until` раніше за сьогодні (UTC) переходять у `expired`: їхні файли видаляються, а метадані лишаються.

| Змінна | За замовчуванням | Призначення |
| --- | --- | --- |
| `RETENTION_SCHEDULER_ENABLED` | `true` | `false` вимикає планувальник (у тестах вимкнено в `conftest.py`) |
| `RETENTION_CHECK_INTERVAL_SECONDS` | `3600` | Інтервал між проходами |

Один ручний прохід без очікування інтервалу (для демо й ручних тестів):

```bash
docker compose exec backend python -m app.services.retention
# або локально: cd backend && python -m app.services.retention
```

### Frontend (React + Vite)

```bash
cd frontend
npm ci
npm run dev
```

Корисні команди frontend:

```bash
npm run lint
npm run typecheck
npm run build
```

### Запуск тестів у Docker

```bash
docker compose up -d
docker compose exec backend pytest
```

## ✅ Continuous integration

Для кожного push у `main` або `develop`, а також для кожного pull request у ці гілки запускається [`.github/workflows/ci.yml`](.github/workflows/ci.yml).

Pipeline перевіряє:

1. linting backend за допомогою Ruff і тести через Pytest
2. linting frontend і production build
3. збірку Docker Compose та health endpoints backend і frontend

## 📁 Структура репозиторію

```text
.
├── backend/                 # FastAPI-застосунок, моделі, сервіси та тести
├── frontend/                # React + Vite-застосунок
├── data/                    # Приклади наборів даних і YAML-правила якості
├── docs/                    # Архітектурна та Scrum-документація
├── .github/workflows/       # CI pipeline на GitHub Actions
├── docker-compose.yml       # Локальне середовище повного стеку
└── .env.example             # Шаблон змінних середовища
```

## 📚 Документація

- [Діаграма класів архітектури](docs/architecture/class-diagram.puml)
- [Рендерена діаграма архітектури](docs/architecture/class-diagram.png)
- [Компонентна діаграма](docs/architecture/component.puml) — [PNG](docs/architecture/component.png)
- [Діаграма розгортання](docs/architecture/deployment.puml) — [PNG](docs/architecture/deployment.png)
- [Sprint-документація](docs/scrum)
- [Змінні середовища](.env.example)

## 📄 Ліцензія

Проєкт розробляється в межах навчального та командного проєкту Data Clean Room.
