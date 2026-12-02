# Матриця Захмана 6×6 для Data Clean Room

- **Задача:** SCRUM-60 (епік SCRUM-9 — E3 «Архітектура і UML»); оновлення — SCRUM-99
- **Версія:** 1.0
- **Дата:** 03.12.2026
- **Автор:** Дмитро Петрунів (роль C — архітектор / data governance)
- **Стан коду:** `main` після Спринту 4 (SCRUM-74, 79, 81, 82, 84, 85, 86), контракт API v1.1, ADR-002

## 1. Призначення та межі

Матриця Захмана описує прототип Data Clean Room (DCR) з шести перспектив і шести питань. Кожна клітинка посилається на **реальний артефакт репозиторію** — UC-специфікацію, діаграму, модель, код, тест або конфігурацію. Якщо артефакту немає, клітинка позначає прогалину.

**Межі матриці:** MVP DCR — завантаження CSV/JSON, профілювання, виявлення PII, правила якості, анонімізація, публікація з воротами, каталог і картка набору, запит доступу, схвалення, завантаження clean-версії, аудит, видалення після терміну зберігання. Поза межами: ABAC, синтетична заміна, e-signature, повна відповідність ISO 27001 (див. [governance §4](../governance/data-governance-requirements.md)).

**Легенда статусів:**

- ✅ — реалізовано в `main` або зафіксовано як робочий артефакт;
- 🟡 — реалізовано частково, розбіжність описано в клітинці;
- ❌ — прогалина, прийнята як обмеження прототипу.

## 2. Стейкхолдери

| Стейкхолдер | Що для нього важливо | Рядки матриці |
|---|---|---|
| Власник продукту / організація-учасниця | межі MVP, вартість, відповідність вимогам | Scope, Business Model |
| Data Provider | контроль публікації, правова підстава, якість даних | Business Model, Functioning Enterprise |
| Data Consumer | пошук набору, запит доступу, отримання clean-версії | Business Model, Functioning Enterprise |
| Data Steward | метадані, журнал аудиту, дострокове видалення | Business Model, Functioning Enterprise |
| Суб'єкти даних | згода, мінімізація, видалення персональних даних | Scope, Business Model |
| Регулятор / Уповноважений ВРУ | законність підстави, підзвітність, обмеження зберігання | Scope, Why-колонка |
| Архітектор (C) | цілісність моделі та трасовність артефактів | System Model |
| Backend / Frontend / DevOps (D, E) | реалізація, середовище, експлуатація | Technology Model |
| QA (A) | тести, негативні кейси, трасовність до UC | Detailed Representations |

## 3. Рядки та колонки

**Рядки (перспективи):**

1. **Scope (контекст)** — межі системи та організації-учасниці.
2. **Business Model (концептуальна)** — бізнес-сутності, процеси, ролі, події.
3. **System Model (логічна)** — логічна архітектура, модель даних, сервіси, правила.
4. **Technology Model (фізична)** — технології, середовище розгортання, фізичні обмеження.
5. **Detailed Representations (детальна)** — код, міграції, конфігурації, тести.
6. **Functioning Enterprise (робоча)** — реальні дані, демо-сценарій, експлуатація.

**Колонки (питання):** What (дані), How (процеси), Where (мережа/розташування), Who (люди), When (час), Why (мотивація).

## 4. Матриця 6×6

| Перспектива | What — дані | How — процеси | Where — мережа | Who — люди | When — час | Why — мотивація |
|---|---|---|---|---|---|---|
| **1. Scope (контекст)** | Табличні набори CSV/JSON із PII, реєстр правових підстав, журнал аудиту. → [UC-01–UC-14](../requirements/UC_Specifications_DCR.docx), [data/](../../data/) ✅ | Повний цикл: завантаження → профілювання → PII → якість → анонімізація → публікація → каталог → запит → схвалення → завантаження → видалення. → [Use Case Diagram](../requirements/use_case_diagram.png), [README](../../README.md) ✅ | Організації-учасниці в одному ізольованому середовищі DCR; локальний Docker-стенд. → [docker-compose.yml](../../docker-compose.yml) ✅ | Provider, Consumer, Steward; суб'єкти даних; регулятор. → [UC-01–UC-14](../requirements/UC_Specifications_DCR.docx) ✅ | Життєвий цикл набору: `uploaded → published → expired`; запит: `pending → approved / rejected → downloaded → expired`; строк зберігання `retention_until` задається на публікації. → [UC-13](../requirements/UC_Specifications_DCR.docx), [ADR-002, рішення 5](../adr/ADR-002-discrepancies-uc06-uc10.md) ✅ | Безпечний обмін без розкриття PII; Закон України №2297-VI, GDPR; обмеження зберігання. → [governance §2](../governance/data-governance-requirements.md) ✅ |
| **2. Business Model (концептуальна)** | Dataset, DatasetVersion (raw / clean), LegalBasis, ExchangeRequest, AuditLog; класи Internal / Confidential / Personal. → [class-diagram.puml](class-diagram.puml), [governance §3.1](../governance/data-governance-requirements.md) ✅ (governance ще описує рівень Public, у коді його немає) | Публікація з воротами; запит доступу; схвалення / відмова лише власником набору (UC-09 EX1); повторне завантаження (UC-10 AC2); видалення після терміну. → [sequence-publish.puml](sequence-publish.puml), [sequence-exchange.puml](sequence-exchange.puml), [sequence-uc13-expire.puml](sequence-uc13-expire.puml), [activity-*.drawio](activity-exchange.drawio) ✅ | Каталог і картка набору; сховище raw / clean-версій; журнал аудиту. → [governance §3.2](../governance/data-governance-requirements.md), [контракт v1.1](../api/contract-sprint-4-uc12-uc13.md) ✅ | Актори UC + системний планувальник видалення (`actor = scheduler`). → [Use Case Diagram](../requirements/use_case_diagram.png), [UC-13](../requirements/UC_Specifications_DCR.docx) ✅ | Події UPLOAD, ANONYMIZE, PUBLISH, REQUEST, REQUEST_APPROVED, REQUEST_REJECTED, DOWNLOAD, DELETE, EXPIRE; відмови — DENY / ACCESS_DENIED / CONFLICT. → [governance §3.4](../governance/data-governance-requirements.md), [ADR-002, рішення 3](../adr/ADR-002-discrepancies-uc06-uc10.md) ✅ | Мінімізація (reject-рядки відкидаються), обмеження зберігання, підзвітність, правова підстава з метою. → [governance §3.3–3.6](../governance/data-governance-requirements.md), [ADR-002](../adr/ADR-002-discrepancies-uc06-uc10.md) ✅ |
| **3. System Model (логічна)** | Сім таблиць: users, datasets, dataset_versions, anonymization_methods, legal_basis, exchange_requests, audit_logs; profile_json / pii_json у datasets; правила якості — YAML. → [models.py](../../backend/app/models.py), [class-diagram.puml](class-diagram.puml) ✅ | Роутери auth, datasets, quality, publication, legal_basis, exchange, catalog, audit; сервіси profiler, quality_engine, anonymizer, publication_gate, legal_basis_service, exchange_service, retention. → [component.puml](component.puml), [routers](../../backend/app/routers), [services](../../backend/app/services) ✅ | React SPA → nginx (/api) → FastAPI → PostgreSQL; файли в storage/datasets, правила й словники в data/. → [component.puml](component.puml) ✅ | JWT HS256 + bcrypt; RBAC трьох ролей; доступ до набору лише власнику (чужий → 404); approve / reject — лише власник-Provider. → [auth.py](../../backend/app/auth.py), [rbac-matrix.md](../testing/rbac-matrix.md) ✅ | Статуси `DatasetStatus`, `ExchangeRequestStatus`; `retention_until`, `expired_at`, `expired_by`; `valid_until`, `revoked_at` підстави; перевірка підстави на схваленні й кожному завантаженні; 410 після видалення. → [models.py](../../backend/app/models.py), [sequence-exchange.puml](sequence-exchange.puml) ✅ | Ворота публікації (5 причин, включно з `quality_blocked`), check_legal_basis з метою, перерахунок класу (HMAC → Personal). → [publication_gate.py](../../backend/app/services/publication_gate.py), [legal_basis_service.py](../../backend/app/services/legal_basis_service.py) ✅; 409 на анонімізацію після публікації (ADR-002, рішення 2) ❌ |
| **4. Technology Model (фізична)** | PostgreSQL 15; enum-типи; SQLAlchemy + Alembic; SQLite у CI-тестах. → [models.py](../../backend/app/models.py), [alembic/versions](../../backend/alembic/versions) ✅ | Python 3.11 / FastAPI / pandas / SQLAlchemy; React / Vite / TypeScript; nginx; APScheduler; pytest / Ruff; GitHub Actions. → [requirements.txt](../../backend/requirements.txt), [package.json](../../frontend/package.json), [ci.yml](../../.github/workflows/ci.yml) ✅ | Docker Compose: frontend :80, backend :8000, db :5432, volume postgres_data. → [deployment.puml](deployment.puml), [docker-compose.yml](../../docker-compose.yml) ✅; volume для uploads ❌ (обмеження прототипу) | Ролі в users.role; seed-користувачі для dev/test; секрети з `.env` (`HMAC_KEY` обов'язковий). → [auth.py](../../backend/app/auth.py), [database.py](../../backend/app/database.py) ✅; `SECRET_KEY` має значення за замовчуванням у compose 🟡 | APScheduler BackgroundScheduler у процесі backend: прохід при старті і кожні `RETENTION_CHECK_INTERVAL_SECONDS` (3600); UTC-таймстемпи; CI на push / PR. → [scheduler.py](../../backend/app/scheduler.py), [deployment.puml](deployment.puml) ✅; один екземпляр backend (ADR-002, наслідки рішення 5) | HMAC-SHA256 (псевдонімізація), маскування, узагальнення; SHA-256 raw і clean-файлів; аудит у БД. → [anonymizer.py](../../backend/app/services/anonymizer.py), [publication.py](../../backend/app/routers/publication.py) ✅; TLS і ліміт спроб входу ❌ |
| **5. Detailed Representations (детальна)** | 8 Alembic-міграцій (initial schema → dataset_versions → anonymization_methods → exchange_requests → publication gate → expired → card metadata). → [alembic/versions](../../backend/alembic/versions), [test_migrations_and_versions.py](../../backend/tests/test_migrations_and_versions.py) ✅ | Код роутерів і сервісів; тести обміну, воріт, анонімізації, каталогу, e2e. → [test_exchange.py](../../backend/tests/test_exchange.py), [test_publication_gate.py](../../backend/tests/test_publication_gate.py), [test_e2e_scenario.py](../../backend/tests/test_e2e_scenario.py) ✅ | Dockerfile backend / frontend, nginx.conf, .env.example, healthcheck db. → [backend/Dockerfile](../../backend/Dockerfile), [frontend/Dockerfile](../../frontend/Dockerfile) ✅ | RBAC-матриця трьох ролей; JWT-тести. → [test_rbac_matrix.py](../../backend/tests/test_rbac_matrix.py), [test_auth.py](../../backend/tests/test_auth.py) ✅ | Тести видалення (планувальник, AC1 Steward, EX1–EX3, 410) і відкликання / строку підстави. → [test_retention.py](../../backend/tests/test_retention.py), [test_legal_basis_revocation.py](../../backend/tests/test_legal_basis_revocation.py) ✅ | Тести Quality Score, воріт, підстави, негативні кейси й аудит відмов; тест-кейси UC-01–UC-13. → [test_quality_engine.py](../../backend/tests/test_quality_engine.py), [test_exchange_negative.py](../../backend/tests/test_exchange_negative.py), [docs/testing](../testing/) ✅ |
| **6. Functioning Enterprise (робоча)** | Набори: payroll.csv (500 рядків), customers.json (1000), PII-еталон; задокументовані дефекти. → [data/](../../data/), [defects.md](../../data/defects.md) ✅ | Демо-сценарій: login → upload → профіль → PII → якість → анонімізація → публікація → каталог → запит → схвалення → завантаження → дострокове видалення. → [test_e2e_scenario.py](../../backend/tests/test_e2e_scenario.py), [README](../../README.md) ✅ | Стенд `docker compose up --build -d`: localhost, :8000/docs, :5432; smoke-тест у CI. → [README](../../README.md), [ci.yml](../../.github/workflows/ci.yml) ✅ | UI трьох ролей: upload, профіль, PII, якість, анонімізація, публікація, каталог і картка, запити, схвалення ✅; журнал аудиту в UI — заглушка 🟡 (аудит доступний через API). → [App.tsx](../../frontend/src/App.tsx), [AuditPage.tsx](../../frontend/src/pages/AuditPage.tsx) | Автовидалення раз на годину; Steward видаляє достроково; бейдж Expired і 410 для Consumer'а; ручний прохід `python -m app.services.retention` для демо. → [README](../../README.md), [SCRUM-86 UI](../../frontend/src/components/ExpireDatasetModal.tsx) ✅ | Quality Score 91,8 (payroll) і 87,0 (customers); відмови воріт і підстави видно в аудиті; PII-детектор: 9 з 12 колонок з нейтральними назвами (нижче цілі recall ≥ 90 %). → [test-cases-uc03-uc05.md](../testing/test-cases-uc03-uc05.md), [SWOT_Repeat_DCR.docx](../requirements/SWOT_Repeat_DCR.docx) 🟡 |

## 5. Перевірка узгодженості

| № | Перевірка | Статус | Доказ |
|---|---|---|---|
| 1 | Кожна роль з `Who` має UC у `How` | ✅ | Provider, Consumer, Steward і планувальник присутні в UC-01–UC-14 і на sequence-діаграмах |
| 2 | Кожна сутність `What` має місце зберігання в `Where` | ✅ | Сім таблиць PostgreSQL; файли raw / clean у storage/datasets; YAML-правила в data/ |
| 3 | Кожне правило `Why` має тест у `Detailed` | 🟡 | Ворота, підстава, RBAC, якість, видалення — є тести; рішення 2 ADR-002 (409 на анонімізацію після публікації) у коді немає |
| 4 | Кожен статус `When` має відображення в БД і аудиті | ✅ | `uploaded / published / expired`, статуси запиту, події PUBLISH, REQUEST*, DOWNLOAD, DELETE, EXPIRE, DENY пишуться в `audit_logs`; на дублікат запиту і 404 при схваленні подія не пишеться ([diagram-consistency.md](diagram-consistency.md)) |
| 5 | Кожен компонент `Where` є в `docker-compose.yml` | ✅ / ❌ | frontend, backend (з планувальником), db ✅; volume для uploads ❌ |
| 6 | Кожна клітинка має артефакт або позначена як прогалина | ✅ | 36/36 клітинок заповнено |

## 6. Прогалини (стан на кінець Спринту 4)

Прогалини версії 0.2 закрито: DatasetVersion і ExchangeRequest у БД (SCRUM-54/55/56), exchange_service, publication_gate і його тести (SCRUM-57), anonymizer з HMAC, Alembic, UI каталогу і запитів, планувальник видалення (SCRUM-81). Лишилися обмеження прототипу:

| № | Клітинка | Прогалина | Рішення для MVP |
|---|---|---|---|
| 1 | System / Why | 409 на анонімізацію після публікації (ADR-002, рішення 2) у `main` немає | Позначено на [sequence-publish.puml](sequence-publish.puml); закривається окремим PR backend |
| 2 | Technology / Where | Немає volume для uploads: файли зникають після перестворення контейнера | Обмеження прототипу, описано на [deployment.puml](deployment.puml) |
| 3 | Technology / Why | Немає TLS і ліміту спроб входу | Поза межами MVP (повторний SWOT, W7) |
| 4 | Technology / Who | `SECRET_KEY` і пароль Postgres мають значення за замовчуванням у compose | Для розгортання задати в `.env`; `HMAC_KEY` уже обов'язковий |
| 5 | Functioning / Who | Журнал аудиту в UI — заглушка | Аудит доступний через `GET /api/audit` і Swagger |
| 6 | Business / What | governance §3.1 описує 4 класи (з Public), код і контракт — 3 | Привести governance до коду наступною правкою документа |

## 7. Артефакти та посилання

| Артефакт | Роль у матриці | Статус |
|---|---|---|
| [UC_Specifications_DCR.docx](../requirements/UC_Specifications_DCR.docx) | What / How / Who / When | ✅ |
| [Use_Case_Diagram_DCR.docx](../requirements/Use_Case_Diagram_DCR.docx), [PNG](../requirements/use_case_diagram.png) | How / Who | ✅ |
| [class-diagram.puml](class-diagram.puml), [PNG](class-diagram.png) | Business / System / What | ✅ |
| [component.puml](component.puml), [deployment.puml](deployment.puml) | System / Technology / Where | ✅ |
| [sequence-publish.puml](sequence-publish.puml), [sequence-exchange.puml](sequence-exchange.puml), [sequence-uc13-expire.puml](sequence-uc13-expire.puml) | How / When / Why | ✅ |
| [activity-exchange.drawio](activity-exchange.drawio), [activity-publish.drawio](activity-publish.drawio) | Business / How | ✅ (SCRUM-64); гілку Expired додає SCRUM-96 (Ангеліна) |
| [diagram-consistency.md](diagram-consistency.md) | Перевірка узгодженості | ✅ |
| [ADR-002](../adr/ADR-002-discrepancies-uc06-uc10.md), [контракт API v1.1](../api/contract-sprint-4-uc12-uc13.md) | Why / When | ✅ |
| [data-governance-requirements.md](../governance/data-governance-requirements.md) | Why / Where / When | ✅ |
| [models.py](../../backend/app/models.py), [alembic/versions](../../backend/alembic/versions) | System / Detailed / What | ✅ |
| [routers/](../../backend/app/routers), [services/](../../backend/app/services), [scheduler.py](../../backend/app/scheduler.py) | System / How / When | ✅ |
| [frontend/src/](../../frontend/src) | Who / Functioning | ✅ |
| [docker-compose.yml](../../docker-compose.yml), [.github/workflows/ci.yml](../../.github/workflows/ci.yml) | Where / Technology / Detailed | ✅ |
| [data/](../../data/) | Functioning / What | ✅ |
| [backend/tests/](../../backend/tests), [docs/testing/](../testing/) | Detailed / Why | ✅ |

## 8. Журнал змін

| Версія | Дата | Зміна | Автор |
|---|---|---|---|
| 0.1 | 10.11.2026 | Перша чернетка 6×6; зафіксовано 9 прогалин і залежності від SCRUM-54/55/56/57/64; uploads — нова задача | Дмитро Петрунів |
| 0.2 | 13.11.2026 | Узгоджено з рішеннями PO для PR #28: approve/reject лише `DataProvider`-власник; події `REQUEST_APPROVED`/`REQUEST_REJECTED`; статуси `Requested → Approved / Rejected → Downloaded`, `Expired` за `access_until`. Уточнено Jira-ключі: Alembic — SCRUM-54, publication gate — SCRUM-57, retention — UC-13 / Спринт 4, uploads — нова задача | Дмитро Петрунів |
| 1.0 | 03.12.2026 | Звірено з `main` після Спринту 4 (SCRUM-99): статуси за кодом (`pending`, `expired` замість `Requested` і `access_until`); колонки When і Why — політика видалення, планувальник APScheduler, перевірка підстави на кожному завантаженні, 410, причина `quality_blocked`; закрито 7 із 9 прогалин версії 0.2, решту і нові обмеження зведено в розділ 6 | Дмитро Петрунів |
