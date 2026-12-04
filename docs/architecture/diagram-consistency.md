# Перевірка узгодженості діаграм — SCRUM-59

Дата: 12.11.2026

> **Стан на кінець Спринту 3, збережено як історію.** Актуальна звірка — розділ «Спринт 4 — звірка з кодом (SCRUM-99)» нижче. Зокрема застаріли: `Expired` за `access_until` (тепер запит переходить у `expired` разом із набором, ADR-002, рішення 5), «Activity ще немає в `main`» і «перевірити після merge» для полів класів.

Обсяг: `sequence-exchange.puml`, `sequence-publish.puml`, `class-diagram.puml`.

## Рішення PO (12.11.2026)

1. **Хто схвалює запит:** лише власник набору (`DataProvider`). Це відповідає UC-09 (EX1: не власник → 403). `DataSteward` не схвалює запити; описи Jira SCRUM-56/63/64/67/68 треба виправити окремо.
2. **Статуси запиту:** `Requested → Approved | Rejected → Downloaded`; `Expired` — за `access_until` (UC-09 EX3, UC-10).
3. **Події аудиту:** `REQUEST` (створення), `REQUEST_APPROVED` / `REQUEST_REJECTED` (рішення), `DOWNLOAD`; відмова через підставу — `DENY` з `legal_basis_invalid`. Це відповідає UC-09/UC-10; governance 3.4 треба доповнити `REQUEST_APPROVED`/`REQUEST_REJECTED` разом із SCRUM-58.
4. **Публікація:** `GET /publish/check` — лише читання; анонімізація розділена на `POST /anonymize/preview` (без запису) і `POST /anonymize` (створює clean `DatasetVersion`). `POST /publish` виконує ворота.
5. **Правова підстава на публікації:** перевіряється будь-яка чинна підстава без `purpose`; `purpose` перевіряється на запиті Consumer. Рішення зафіксовано в governance 3.5.
6. **ExchangeRequest:** `consumer_id` / `reviewed_by` — назви SCRUM-56; `dataset_version_id` і `revoke()` прибрано; `access_until` / `Expired` залишено за UC-09 EX3.

## Матриця звірки (стан на кінець Спринту 3)

| Перевірка | Джерело істини | Статус | Примітки |
|---|---|---|---|
| Кроки exchange flow і гілки відмов | UC-08–UC-10, SCRUM-64 (Activity), SCRUM-56 | OK / TODO | Activity-діаграм SCRUM-64 ще немає в `main`; контракт узгодити з Назаром (SCRUM-56). |
| Роль approve/reject | UC-09 | OK | Лише `DataProvider`-власник; `DataSteward` не схвалює; Jira-описи 56/63/64/67/68 виправити окремо. |
| Статуси запиту | UC-09 / UC-10 | OK | `Requested` → `Approved` / `Rejected` → `Downloaded`; `Expired` за `access_until`. |
| Причини воріт публікації | raw-критерії SCRUM-57 | OK | `no_clean_version`, `pii_not_processed`, `hmac_without_legal_basis`, `retention_required`. |
| Причини відмови через згоду | SCRUM-58 | OK | `no_legal_basis`, `revoked`, `expired`, `purpose_mismatch`. |
| Назви подій аудиту | UC-09 / UC-10 + governance 3.4 | OK / Чернетка | `REQUEST`, `REQUEST_APPROVED`, `REQUEST_REJECTED`, `DOWNLOAD`, `DENY`; governance 3.4 доповнити разом із SCRUM-58. |
| Поля класів і кратності | `backend/app/models.py` + міграції SCRUM-55/57/58 | Чернетка | `DatasetVersion`, поля публікації та згоди — цільовий стан Спринту 3; перевірити після merge. |
| Назви ендпоінтів | raw-критерії SCRUM-57 | OK | `POST /api/datasets/{id}/anonymize/preview`, `POST /api/datasets/{id}/anonymize`, `GET /api/datasets/{id}/publish/check?retention_until=YYYY-MM-DD`, `POST /api/datasets/{id}/publish`, `POST /api/legal-basis/{id}/revoke`. |
| `GET /publish/check` не змінює стан | REST + SCRUM-55/57 | OK | Лише читання; `retention_until` передається параметром, бо до публікації поле набору ще порожнє; створення clean-версії — окремий `POST /anonymize`. |
| Місце exchange flow у проєкті | SCRUM-56 (Назар, backend) | OK | Flow не видалено; `sequence-exchange.puml` — контракт для SCRUM-56, а не дублювання реалізації. |


## Спринт 4 — звірка з кодом (SCRUM-99)

Дата: 02.12.2026. База: `main` після злиття SCRUM-81 (PR #57), SCRUM-82 (PR #61, злиття 9cdf0cc), SCRUM-84, SCRUM-86; контракт API v1.1 (SCRUM-76), ADR-002. PNG відрендерено PlantUML 1.2026.9.

> SCRUM-82 потрапив у `main` окремим злиттям (9cdf0cc): `routers/catalog.py` (`GET /api/catalog`, `GET /api/catalog/{id}`), `PATCH /api/datasets/{id}/metadata`, `Dataset.description` і `column_semantics` (міграція `c3f8a6e2d4b1`) звірено з кодом.

| Діаграма | Що змінено | Статус |
|---|---|---|
| `class-diagram.puml` | Класи відповідають таблицям `models.py`: `Dataset` з `expired_at`, `expired_by`, `description`, `column_semantics`; `DatasetStatus` (`uploaded → published → expired`); `ExchangeRequestStatus.expired`; `LegalBasis` з enum-ами та property `is_active` / `status`; `DatasetVersion.kind`, `AnonymizationMethod` з фактичними полями. Прибрано сутності без таблиць (`Policy`, `RuleViolation`, `AuditEvent`); правила якості показано як YAML, профіль і PII — як JSON у `Dataset`. Класи даних — лише `Internal` / `Confidential` / `Personal`. `PiiFinding` з `detection_method`, `user_confirmed`, `corrected_pii_type` (підтвердження PII, UC-05). | OK |
| `sequence-uc13-expire.puml` (нова) | Планувальник → вибір наборів → видалення файлів → `expired` → запити `expired` → `DELETE` / `EXPIRE`; AC1 Steward (`POST /expire`, 403 / 404 / 409 / 500 / 200); EX1–EX3, 410 на завантаження. | OK |
| `component.puml` | Додано роутери `quality`, `publication`, `exchange`, `catalog`; сервіси `anonymizer`, `publication_gate`, `exchange_service`, `retention`; планувальник APScheduler у backend; усі сім таблиць БД. | OK |
| `deployment.puml` | Планувальник у процесі backend; змінні `HMAC_KEY`, `RETENTION_*`; обмеження: один екземпляр backend, uploads без volume. | OK |
| `sequence-exchange.puml` | Перемальовано за `routers/exchange.py`: статуси `pending → approved / rejected → downloaded`, усі гілки відмов у порядку коду (завантаження: 404 → 410 → 403 статус → 403 підстава), 409 на схвалення / відхилення `expired`-набору, повторне завантаження зі статусу `downloaded` (SCRUM-74), події аудиту з фактичними `object`. Відмови обміну в аудиті (ADR-002, рішення 3, SCRUM-83): дублікат — `REQUEST_DATASET` / `FAILURE`, 404 при схваленні чи відхиленні — `REQUEST_APPROVED` / `REQUEST_REJECTED` з `FAILURE`, запит не `pending` — `CONFLICT`. | OK |
| `sequence-publish.puml` | Відкидання reject-рядків перед анонімізацією і `rejected_rows` у відповіді й аудиті `ANONYMIZE` (SCRUM-79); причина воріт `quality_blocked`; 409 для `expired`-набору й повторної публікації; `POST /anonymize` повертає 200. 409 на попередній перегляд і анонімізацію опублікованого набору, аудит `ANONYMIZE` / `CONFLICT` (ADR-002, рішення 2, SCRUM-80). | OK |
| `activity-*.drawio` | Гілка `Expired` і відмова при простроченій / відкликаній підставі — узгодити з Ангеліною (SCRUM-64). | Узгоджується |
| `zachman-matrix.md` | Версія 1.0: усі 36 клітинок звірено з `main`; When — статуси за кодом, планувальник APScheduler, `retention_until` / `expired_at`, 410; Why — ворота з `quality_blocked`, мета підстави, рішення ADR-002; прогалини версії 0.2 закрито, обмеження прототипу зведено в розділ 6. | OK |
