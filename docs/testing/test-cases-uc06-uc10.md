# Тест-кейси: UC-06 «Анонімізувати набір», UC-07 «Опублікувати набір», UC-08 «Подати запит», UC-09 «Розглянути запит», UC-10 «Завантажити очищений набір», UC-14 «Відкликати згоду»

Документ містить тест-кейси до прецедентів обміну даними (SCRUM-67). Формат той самий, що в `test-cases-uc01-uc02.md` і `test-cases-uc03-uc05.md`. Додано наскрізний сценарій обов'язкового демо (методичні вказівки, розділ 5.1).

> **Статус.** Кейси складено за специфікаціями UC-06 – UC-10 і UC-14 (`UC_Specifications_DCR.docx`, PR #38), governance 3.3 – 3.5, Activity- і Sequence-діаграмами та кодом `main` на коміті `05e0707` (22.11.2026: PR #41 – #46). Очікувані результати описують поведінку за специфікацією. Якщо код поводиться інакше, кейс фіксує дефект. Позначка **⚠** означає відому розбіжність коду зі специфікацією (розділ 9).
>
> **Оновлення 29.11.2026 (SCRUM-89).** Очікувані результати приведено у відповідність до [ADR-002](../adr/ADR-002-discrepancies-uc06-uc10.md): reject-рядки відкидаються (484 / 950), анонімізація опублікованого набору дає 409 (новий кейс TC-N5.5), відмови в запитах пишуться в аудит. Розбіжності розділу 9 тепер мають рішення і задачі Спринта 4. Позначки ⚠ знімаються, коли задачу злито. Тест-кейси UC-11 – UC-13 — у [test-cases-uc11-uc13.md](test-cases-uc11-uc13.md).
>
> **Оновлення 10.12.2026 (SCRUM-90).** Злито SCRUM-74, 78, 79, 80, 83 (розділ 9): позначки ⚠ знято, крім TC-07.2 (п. 4, «Прийнято як є»). Для кожного кейсу вказано автотест або причину ручної перевірки.

## 0. Відповідність плану проєкту

Нумерація продовжує `test-cases-uc03-uc05.md`. Негативні кейси мають префікс TC-N з тим самим номером.

| ID плану | Прецедент | Кейси в документі |
| --- | --- | --- |
| TC-05 | UC-06 Анонімізація | TC-05.1 – TC-05.5, TC-N5.1 – TC-N5.5 |
| TC-06 | UC-07 Публікація (ворота) | TC-06.1 – TC-06.4, TC-N6.1 – TC-N6.6 |
| TC-07 | UC-08 Запит на набір | TC-07.1 – TC-07.2, TC-N7.1 – TC-N7.4 |
| TC-08 | UC-09 Розгляд запиту | TC-08.1 – TC-08.2, TC-N8.1 – TC-N8.4 |
| TC-09 | UC-10 Завантаження | TC-09.1 – TC-09.2, TC-N9.1 – TC-N9.4 |
| TC-10 | UC-14 Відкликання згоди | TC-10.1 – TC-10.3, TC-N10.1 – TC-N10.3 |
| TC-E2E | Обов'язковий сценарій демо | TC-E2E.1 – TC-E2E.2 |

Разом **46 кейсів**: 18 позитивних, 26 негативних, 2 наскрізні. Для кожного прецедента є щонайменше один позитивний і один негативний кейс (вимога вказівок, етап 6).

## 1. Середовище і дані

**Запуск:** як у `test-cases-uc01-uc02.md`, розділ 1. Перед запуском створити `.env` з `.env.example` і заповнити `HMAC_KEY` (`python -c "import secrets; print(secrets.token_hex(32))"`). Після оновлення з версії без Alembic один раз виконати `docker compose down -v`.

**Акаунти** (пароль `password123`):

| Роль | Акаунт |
| --- | --- |
| Data Provider (власник наборів) | `provider@example.com` |
| Data Provider (інший) | створюється вручну або фікстурою (`provider2@example.com`) |
| Data Consumer | `consumer@example.com` |
| Data Consumer (інший) | створюється вручну або фікстурою (`consumer2@example.com`) |
| Data Steward | `steward@example.com` |

**Набори і PII** (з `test-cases-uc03-uc05.md`, TC-04.1, TC-04.2):

| Набір | Рядків | PII-колонки | Клас після сканування |
| --- | --- | --- | --- |
| `data/payroll.csv` | 500 (у clean-версії 484) | `full_name`, `ipn`, `iban` | Personal |
| `data/customers.json` | 1000 (у clean-версії 950) | `full_name`, `email`, `phone` | Personal |

Рядки, що порушують правила якості з дією `reject`, у clean-версію не потрапляють (ADR-002, рішення 1): у `payroll.csv` 16 таких рядків (`amount_uah ≤ 0` або `payment_date` у майбутньому), у `customers.json` — 50 (`age` поза 0–120 або `registration_date` у майбутньому). Рядки з дією `flag` лишаються.
| `data/pii/traps.csv` | — | немає | Internal |

**Методи анонімізації** (`backend/app/services/anonymizer.py`):

| Метод | API | Приклад | Клас після публікації |
| --- | --- | --- | --- |
| Маскування | `mask` | `ivan.petrenko@domain.com` → `i***@d***.com`; `+380501234567` → `+380*****67`; ІПН/IBAN → `******` + останні 4 символи; ім'я → перша літера + `***` + остання | Confidential |
| Узагальнення | `generalize` | дата → рік; вік → десятиліття (`34` → `30-39`); адреса → частина до першої коми. Лише для колонок з датою, віком, адресою чи містом | Confidential |
| HMAC-SHA256 | `hmac` | 64 hex-символи, детерміновано для одного ключа | Personal (псевдонімізація) |

**Мета обробки:** `analytics`, `research`, `reporting`, `publication` (enum `LegalBasisPurpose`). У запиті Consumer мета — текст від 10 символів. UI передає її у форматі `analytics: <опис>`, а бекенд виділяє категорію за ключовим словом.

**Ендпоінти:**

| Дія | Ендпоінт |
| --- | --- |
| Прев'ю / застосування анонімізації | `POST /api/datasets/{id}/anonymize/preview`, `POST /api/datasets/{id}/anonymize` |
| Правова підстава | `POST`/`GET /api/datasets/{id}/legal-basis`, `POST /api/legal-basis/{id}/revoke` |
| Ворота / публікація | `GET /api/datasets/{id}/publish/check`, `POST /api/datasets/{id}/publish` |
| Каталог | `GET /api/catalog` |
| Запити | `POST`/`GET /api/requests`, `POST /api/requests/{id}/approve`, `/reject`, `GET /api/requests/{id}/download` |

**Події аудиту** (governance 3.4): `UPLOAD_DATASET`, `PII_SCAN`, `ANONYMIZE`, `PUBLISH`, `DENY`, `REQUEST`, `REQUEST_APPROVED`, `REQUEST_REJECTED`, `DOWNLOAD`, `CONSENT_REVOKED`, `REVOKE_LEGAL_BASIS`, `ACCESS_DENIED`. Значення PII, HMAC-ключ і номер документа правової підстави в журнал потрапляти не повинні.

---

## 2. UC-06. Анонімізація набору

### TC-05.1 Прев'ю маскування (payroll.csv) · P1 · авто + вручну
- **Передумови:** `payroll.csv` завантажено і проскановано від імені `provider@example.com`.
- **Кроки:** на сторінці «Анонімізація» обрати `mask` для `full_name`, `ipn`, `iban` і натиснути «Попередній перегляд».
- **Очікуваний результат:**
  - Для кожної з трьох колонок показано 10 пар «до → після».
  - `ipn` і `iban` мають вигляд `******` + останні 4 символи; `full_name` — перша літера, `***`, остання літера.
  - Інші колонки у відповіді не повертаються.
  - Очищена версія не створюється: у `dataset_versions` немає запису `clean`, подія `ANONYMIZE` не пишеться.
- **Автотест:** `test_anonymizer.py::test_preview_anonymize`.

### TC-05.2 Застосування анонімізації створює clean-версію · P1 · авто + вручну
- **Передумови:** TC-05.1.
- **Кроки:** натиснути «Застосувати» з тими самими методами.
- **Очікуваний результат:**
  - Відповідь містить `clean_sha256`, `row_count = 484`, `applied_columns = [full_name, ipn, iban]`.
  - У clean-файлі немає рядків з `amount_uah ≤ 0` і з `payment_date` у майбутньому; рядки з порожнім `ipn` (flag) лишаються.
  - У `dataset_versions` є запис `kind = clean` з SHA-256 файлу.
  - Сирий файл не змінився: SHA-256 версії `raw` такий самий, як до анонімізації.
  - У `anonymization_methods` три записи, по одному на колонку.
  - В аудиті `ANONYMIZE` з actor `provider@example.com`, без значень PII.
- **Автотест:** `test_anonymizer.py::test_apply_anonymize_creates_clean_version`.

### TC-05.3 Маскування контактів (customers.json) · P1 · авто + вручну
- **Кроки:** для `customers.json` застосувати `mask` до `full_name`, `email`, `phone`.
- **Очікуваний результат:**
  - `email` у форматі `x***@y***.domain`, `phone` у форматі `+380*****NN`.
  - Clean-версія зберігається у форматі JSON (`row_count = 950`).
- **Автотест:** `test_anonymizer.py::test_mask_phone_from_json_keeps_plus_prefix`, `test_exchange_negative.py::test_json_dataset_end_to_end_without_raw_pii`.

### TC-05.4 Узагальнення дати і віку · P2 · авто
- **Кроки:** для `customers.json` виконати прев'ю з `generalize` для `birth_date` і `age`.
- **Очікуваний результат:** `1977-09-15` → `1977`; `49` → `40-49`; порожні значення лишаються порожніми.
- **Автотест:** `test_anonymizer.py::test_anonymizer_generalize_val`.

### TC-05.5 HMAC детермінований і залежить від ключа · P1 · авто
- **Кроки:**
  1. Застосувати `hmac` до `ipn` у `payroll.csv`.
  2. Повторити анонімізацію з тим самим ключем.
  3. Повторити з іншим `HMAC_KEY` (лише в тестовому середовищі).
- **Очікуваний результат:**
  - Значення `ipn` — 64 hex-символи; однакові ІПН дають однаковий хеш.
  - Крок 2: хеші ті самі. Крок 3: хеші інші.
  - Порожні ІПН (15 рядків) лишаються порожніми.
  - HMAC-ключ не з'являється ні у відповіді API, ні в аудиті, ні в логах.
- **Автотест:** `test_anonymizer.py::test_anonymizer_hmac_deterministic`.

### TC-N5.1 Доступ за ролями · P1 · авто
- **Кроки:** викликати preview і apply для набору `provider@example.com`:
  - (a) від `provider2@example.com`;
  - (b) від Consumer;
  - (c) від Steward;
  - (d) без токена.
- **Очікуваний результат** (рішення PO 8): (a) 404; (b) 403; (c) 403; (d) 401. Відмови (a)–(c) записано в аудит як `ACCESS_DENIED`. Clean-версія не створюється.
- **Автотест:** `test_anonymizer.py::test_anonymize_rbac_denials`.

### TC-N5.2 Узагальнення непідтримуваної колонки · P1 · авто
- **Кроки:** preview і apply з `generalize` для `full_name` або `ipn`.
- **Очікуваний результат:** 422 «Generalization is not supported for column …». Clean-версія не створюється, методи не записуються.
- **Автотест:** `test_anonymizer.py::test_generalize_unsupported_column_raises_422`.

### TC-N5.3 Невідомий метод або неіснуюча колонка · P2 · авто
- **Кроки:** (a) метод `redact`; (b) колонка `salary`, якої немає в наборі.
- **Очікуваний результат:** обидва 422 з поясненням. Clean-версія не створюється.
- **Автотест:** `test_exchange_negative.py::test_invalid_anonymization_request_returns_422`.

### TC-N5.4 Сервер без HMAC-ключа · P1 · вручну
- **Кроки:** видалити `HMAC_KEY` з `.env` і виконати `docker compose up`.
- **Очікуваний результат:** compose зупиняється з повідомленням «Set HMAC_KEY in .env». Сервіс не стартує з ключем за замовчуванням.
- **Ручний:** потрібен запуск `docker compose` без `HMAC_KEY`.

### TC-N5.5 Анонімізація опублікованого набору · P1 · авто
- **Передумови:** `payroll.csv` опубліковано (TC-06.1).
- **Кроки:** від власника викликати preview і apply з іншими методами (наприклад, `hmac` для `ipn` замість `mask`).
- **Очікуваний результат (ADR-002, рішення 2):**
  - Обидва виклики — 409 «Dataset is already published; the published version is immutable».
  - Clean-файл, його SHA-256 і записи `anonymization_methods` не змінились.
  - В аудиті `ANONYMIZE` / `CONFLICT`.
  - Порядок перевірок не змінився: інший Provider — 404, Consumer і Steward — 403, без токена — 401.
- **Автотест:** `test_publication_gate.py::test_anonymize_is_locked_after_publication`.

---

## 3. UC-07. Публікація (ворота)

### TC-06.1 Повністю замаскований набір → Confidential · P1 · авто + вручну
- **Передумови:** TC-05.2 (усі PII замасковано).
- **Кроки:**
  1. Відкрити «Публікація», вказати термін зберігання (дата в майбутньому).
  2. Переглянути чек-лист воріт.
  3. Натиснути «Опублікувати».
- **Очікуваний результат:**
  - Крок 2: усі 5 пунктів ✔ (очищена версія, PII оброблено, HMAC без підстави — не застосовно, термін, правила якості). `GET /publish/check` нічого не змінює в БД.
  - Крок 3: статус `published`, клас **Confidential**, заповнено `published_at`, `published_by`, `retention_until`.
  - В аудиті `PUBLISH` з класом і терміном.
  - Набір з'явився в каталозі Consumer.
- **Автотест:** `test_publication_gate.py::test_publish_masked_dataset_as_confidential`.

### TC-06.2 HMAC з чинною правовою підставою → Personal · P1 · авто + вручну
- **Передумови:** `payroll.csv`: `full_name`, `iban` — `mask`, `ipn` — `hmac`.
- **Кроки:**
  1. Додати правову підставу: тип «згода», мета `analytics`, документ, дійсна до — дата в майбутньому.
  2. Опублікувати з терміном зберігання.
- **Очікуваний результат:** публікація успішна, клас **Personal**. Мета підстави на публікації не перевіряється (рішення PO, governance 3.5).
- **Автотест:** `test_publication_gate.py::test_publish_hmac_requires_active_legal_basis`.

### TC-06.3 Набір без PII → Internal · P2 · авто
- **Дані:** `data/pii/traps.csv` (PII немає).
- **Кроки:** застосувати анонімізацію без колонок (`columns = {}`), опублікувати.
- **Очікуваний результат:** клас **Internal**, публікація успішна.
- **Автотест:** `test_publication_gate.py::test_publish_without_pii_is_internal`.

### TC-06.4 Підказка про правову підставу для обміну · P2 · вручну
- **Кроки:** відкрити «Публікація» для набору без правової підстави.
- **Очікуваний результат:** видно підказку «Без правової підстави запити на цей набір не можна буде схвалити» (UC-07, примітка).
- **Ручний:** перевірка тексту підказки в UI.

### TC-N6.1 Немає очищеної версії · P1 · авто
- **Кроки:** опублікувати одразу після завантаження, без анонімізації.
- **Очікуваний результат:** 422, причина `no_clean_version`; статус лишається `uploaded`; в аудиті `DENY` з причиною.
- **Автотест:** `test_publication_gate.py::test_gate_requires_clean_version_and_processed_pii`.

### TC-N6.2 Не всі PII-колонки оброблено · P1 · авто + вручну
- **Кроки:** застосувати `mask` лише до `full_name` і `iban` (без `ipn`), опублікувати.
- **Очікуваний результат:** 422, причина `pii_not_processed` з колонкою `ipn`; у чек-листі UI пункт «PII оброблено» ✘ з назвою колонки; `DENY` в аудиті.
- **Автотест:** `test_publication_gate.py::test_gate_requires_pii_methods_even_with_clean_version`.

### TC-N6.3 HMAC без чинної підстави · P1 · авто
- **Кроки:** (a) `ipn` — `hmac`, правової підстави немає; (b) підстава є, але відкликана; (c) підстава прострочена.
- **Очікуваний результат:** 422, причина `hmac_without_legal_basis`; у (b) і (c) з уточненням `revoked` / `expired`; `DENY` в аудиті.
- **Автотест:** `test_publication_gate.py::test_gate_denies_hmac_without_legal_basis`, `test_publication_gate.py::test_gate_denies_hmac_with_revoked_legal_basis`.

### TC-N6.4 Немає терміну зберігання або він у минулому · P1 · авто
- **Кроки:** опублікувати з `retention_until` вчора.
- **Очікуваний результат:** 422, причина `retention_required`.
- **Автотест:** `test_publication_gate.py::test_publish_denies_past_retention_and_audits_deny`.

### TC-N6.5 Повторна публікація · P2 · авто
- **Кроки:** опублікувати вже опублікований набір.
- **Очікуваний результат:** 409 «Dataset is already published»; клас і дати не змінюються.
- **Автотест:** `test_publication_gate.py::test_publish_twice_returns_conflict`.

### TC-N6.6 Доступ за ролями · P1 · авто
- **Кроки:** `publish/check` і `publish` від іншого Provider, Consumer, Steward, без токена.
- **Очікуваний результат:** 404, 403, 403, 401. Відмови в аудиті.
- **Автотест:** `test_publication_gate.py::test_publish_and_check_reject_non_provider_roles`, `test_publication_gate.py::test_publish_and_check_hide_foreign_provider_dataset`.

---

## 4. UC-08. Запит на набір

### TC-07.1 Каталог показує лише опубліковані набори · P1 · авто + вручну
- **Передумови:** `payroll.csv` опубліковано (TC-06.1), `customers.json` завантажено, але не опубліковано.
- **Кроки:** від імені Consumer відкрити «Каталог».
- **Очікуваний результат:**
  - Видно лише `payroll.csv`: назва, клас, кількість рядків, Quality Score, методи анонімізації.
  - У картці немає значень PII і профілю сирого файлу.
  - `customers.json` не видно ні в каталозі, ні в `GET /datasets` (SCRUM-52).
- **Автотест:** `test_exchange.py::test_full_exchange_workflow`.

### TC-07.2 Подати запит з метою · P1 · авто + вручну
- **Кроки:** «Запросити доступ» → мета `analytics`, опис → надіслати.
- **Очікуваний результат:** 201, статус `pending`; запит видно в «Мої запити» Consumer і в черзі власника; в аудиті `REQUEST`.
- **Автотест:** `test_exchange.py::test_full_exchange_workflow`.

### TC-N7.1 Запит на неопублікований або неіснуючий набір · P1 · авто
- **Кроки:** `POST /api/requests` для `customers.json` (не опубліковано) і для `dataset_id = 99999`.
- **Очікуваний результат:** 404 в обох випадках; запит не створюється.
- **Автотест:** `test_exchange_negative.py::test_request_for_unpublished_dataset_returns_404`.

### TC-N7.2 Запит не від Consumer · P1 · авто
- **Кроки:** `POST /api/requests` від Provider і від Steward.
- **Очікуваний результат:** 403; `ACCESS_DENIED` в аудиті.
- **Автотест:** `test_exchange_negative.py::test_only_consumer_can_create_request`.

### TC-N7.3 Дублікат очікуючого запиту · P2 · авто
- **Кроки:** повторити TC-07.2 для того самого набору.
- **Очікуваний результат:**
  - 409 «A pending request already exists»; другий запит не створюється.
  - В аудиті `REQUEST_DATASET` / `FAILURE`, `object=dataset:{id}:duplicate` (ADR-002, рішення 3).
- **Автотест:** `test_exchange_negative.py::test_duplicate_pending_request_returns_409`, `test_exchange.py::test_exchange_refusals_are_audited_once`.

### TC-N7.4 Мета коротша за 10 символів · P3 · авто
- **Кроки:** `purpose = "аналіз"`.
- **Очікуваний результат:** 422.
- **Автотест:** `test_exchange_negative.py::test_short_purpose_is_rejected`.

---

## 5. UC-09. Розгляд запиту

### TC-08.1 Власник схвалює запит · P1 · авто + вручну
- **Передумови:** TC-07.2, для набору є чинна підстава з метою `analytics`.
- **Кроки:** від `provider@example.com` відкрити «Запити на доступ», «Схвалити» з коментарем.
- **Очікуваний результат:**
  - Статус `approved`, заповнено `reviewed_by`, `reviewed_at`, коментар.
  - В аудиті `REQUEST_APPROVED`.
  - Consumer бачить статус «Схвалено» і кнопку «Завантажити».
- **Автотест:** `test_exchange.py::test_full_exchange_workflow`.

### TC-08.2 Власник відхиляє запит · P1 · авто
- **Кроки:** «Відхилити» з коментарем.
- **Очікуваний результат:** статус `rejected`, коментар видно Consumer; в аудиті `REQUEST_REJECTED`; кнопки завантаження немає.
- **Автотест:** `test_exchange_negative.py::test_rejected_request_cannot_be_downloaded`.

### TC-N8.1 Схвалення не власником · P1 · авто + вручну
- **Кроки:** approve / reject від (a) `provider2@example.com`; (b) Steward; (c) Consumer.
- **Очікуваний результат:**
  - (a) 404 (рішення PO 8), в аудиті `REQUEST_APPROVED` / `REQUEST_REJECTED` з `FAILURE`, `object=request:{id}` — так само, як для неіснуючого запиту (ADR-002, рішення 3).
  - (b), (c) 403, `ACCESS_DENIED` в аудиті.
  - В UI Steward бачить сторінку «Запити на доступ» лише для перегляду, без кнопок «Схвалити/Відхилити».
- **Автотест:** `test_exchange.py::test_exchange_foreign_provider_cannot_review`, `test_rbac_matrix.py::test_denied_review_keeps_request_pending`.

### TC-N8.2 Правова підстава недійсна при схваленні · P1 · авто
- **Кроки:** схвалити запит, коли (a) підстави немає; (b) підставу відкликано; (c) вона прострочена; (d) мета запиту `research`, а підстава лише на `analytics`.
- **Очікуваний результат:**
  - 409 з причиною: (a) `no_legal_basis`, (b) `revoked`, (c) `expired`, (d) `purpose_mismatch`.
  - Запит лишається `pending`, а не `rejected` (рішення PO, `sequence-exchange.puml`).
  - В аудиті `DENY`.
- **Примітка:** підстава потрібна при кожному схваленні, навіть для класу Confidential чи Internal (рішення PO від 15.11, UC-09).
- **Автотест:** `test_exchange_negative.py::test_approve_without_valid_basis_is_blocked`, `test_exchange.py::test_exchange_purpose_mismatch_fails_approval`.

### TC-N8.3 Повторне рішення · P2 · авто
- **Кроки:** схвалити вже схвалений або відхилений запит.
- **Очікуваний результат:** 409; статус не змінюється; в аудиті `REQUEST_APPROVED` / `REQUEST_REJECTED` з `CONFLICT` (ADR-002, рішення 3).
- **Автотест:** `test_exchange_negative.py::test_repeated_decision_returns_409`, `test_exchange.py::test_exchange_refusals_are_audited_once`.

### TC-N8.4 Неіснуючий запит · P3 · авто
- **Кроки:** approve і reject для `request_id = 99999`.
- **Очікуваний результат:** 404, `detail` такий самий, як для чужого запиту (TC-N8.1 (a)); в аудиті `REQUEST_APPROVED` / `REQUEST_REJECTED` з `FAILURE`.
- **Автотест:** `test_exchange_negative.py::test_review_missing_request_returns_404`, `test_exchange.py::test_exchange_refusals_are_audited_once`.

---

## 6. UC-10. Завантаження очищеного набору

### TC-09.1 Завантаження clean-версії CSV · P1 · авто + вручну
- **Передумови:** TC-08.1 (`payroll.csv`, усі PII замасковано).
- **Кроки:** від Consumer натиснути «Завантажити».
- **Очікуваний результат:**
  - Файл `payroll_clean.csv`, `Content-Type: text/csv`, 484 рядки без заголовка.
  - У файлі **немає жодного** сирого ІПН, IBAN чи ПІБ з `data/payroll.csv` (перевірити пошуком 3–5 значень з оригіналу).
  - SHA-256 файлу збігається з версією `clean`.
  - Статус запиту `downloaded`; в аудиті `DOWNLOAD`.
- **Автотест:** `test_exchange.py::test_full_exchange_workflow`, `test_publication_gate.py::test_full_publication_and_exchange_flow`.

### TC-09.2 Завантаження clean-версії JSON · P2 · авто + вручну
- **Передумови:** `customers.json` замасковано, опубліковано, запит схвалено.
- **Очікуваний результат:** файл `customers_clean.json`, `Content-Type: application/json`, валідний JSON з 950 записами без сирих email і телефонів; телефони у форматі `+380*****NN`.
- **Автотест:** `test_exchange_negative.py::test_json_dataset_end_to_end_without_raw_pii`.

### TC-N9.1 Завантаження без схвалення · P1 · авто
- **Кроки:** download для запиту в статусі (a) `pending`; (b) `rejected`.
- **Очікуваний результат:** 403; в аудиті `DENY`; файл не віддається.
- **Автотест:** `test_exchange_negative.py::test_download_of_not_approved_request_is_denied`.

### TC-N9.2 Чужий запит · P1 · авто
- **Кроки:** download від `consumer2@example.com`, від Provider і від Steward.
- **Очікуваний результат:** 404 (рішення PO 8); з відповіді не видно, що запит існує.
- **Автотест:** `test_exchange.py::test_exchange_foreign_consumer_cannot_download`.

### TC-N9.3 Згоду відкликано після схвалення · P1 · авто + вручну
- **Кроки:**
  1. Запит схвалено (TC-08.1).
  2. Власник відкликає згоду (TC-10.1).
  3. Consumer натискає «Завантажити».
- **Очікуваний результат:** 403 з причиною `revoked`; в аудиті `DENY`; UI показує «Згоду відкликано — завантаження неможливе».
- **Автотест:** `test_exchange.py::test_exchange_revoked_legal_basis_blocks_download`.

### TC-N9.4 Повторне завантаження · P2 · авто
- **Кроки:** після TC-09.1 завантажити файл ще раз.
- **Очікуваний результат (UC-10, AC2):** повторне завантаження дозволено, поки підстава чинна і термін зберігання не минув; кожне завантаження пишеться в аудит.
- **Виправлено в SCRUM-74:** `download` дозволено для статусів `approved` і `downloaded` за чинної підстави; кожне завантаження — окремий `DOWNLOAD` в аудиті.
- **Автотест:** `test_exchange_negative.py::test_repeat_download_is_allowed_while_basis_is_valid`, `test_exchange.py::test_full_exchange_workflow`.

---

## 7. UC-14. Відкликання згоди

### TC-10.1 Власник відкликає згоду · P1 · авто + вручну
- **Кроки:** від `provider@example.com` на сторінці публікації натиснути «Відкликати згоду», вказати причину, підтвердити в модальному вікні.
- **Очікуваний результат:**
  - Заповнено `revoked_at`, `revoked_by`, `revoked_reason`; статус підстави «Відкликано».
  - В аудиті `CONSENT_REVOKED`, у записі немає номера документа і тексту причини.
  - Нові схвалення і завантаження за цією підставою блокуються (TC-N8.2 b, TC-N9.3).
- **Автотест:** `test_legal_basis_revocation.py::test_owner_can_revoke_and_audit_has_no_document_ref`.

### TC-10.2 Steward відкликає згоду · P1 · авто + вручну
- **Кроки:** від Steward на сторінці «Запити на доступ» відкликати підставу набору.
- **Очікуваний результат:** як у TC-10.1, actor — `steward@example.com`.
- **Автотест:** `test_legal_basis_revocation.py::test_steward_can_revoke_via_api_alias`.

### TC-10.3 Відкликання договору чи закону через API · P3 · авто
- **Кроки:** `POST /api/legal-basis/{id}/revoke` для підстави типу `contract`.
- **Очікуваний результат:** 200, підставу відкликано (UC-14: будь-який тип через API; кнопка в UI лише для згоди).
- **Автотест:** `test_legal_basis_revocation.py::test_contract_basis_can_be_revoked_via_api`.

### TC-N10.1 Consumer не може відкликати · P1 · авто
- **Очікуваний результат:** 403; `REVOKE_LEGAL_BASIS` з результатом відмови в аудиті.
- **Автотест:** `test_legal_basis_revocation.py::test_consumer_cannot_revoke`.

### TC-N10.2 Інший Provider або неіснуюча підстава · P1 · авто
- **Очікуваний результат:** 404 з **однаковим** текстом «Legal basis not found» в обох випадках (рішення PO 8); `dataset_id` у відповіді немає.
- **Автотест:** `test_legal_basis_revocation.py::test_unknown_and_foreign_revoke_share_404_detail`.

### TC-N10.3 Повторне відкликання · P2 · авто
- **Очікуваний результат:** 409 «Legal basis is already revoked»; повторного `CONSENT_REVOKED` в аудиті немає (UC-14, EX1).
- **Автотест:** `test_legal_basis_revocation.py::test_repeated_revoke_returns_409`.

---

## 8. Наскрізний сценарій демо (методичні вказівки, 5.1)

### TC-E2E.1 Обмін зарплатною відомістю · P1 · вручну (UI) + авто
Пройти в UI одним проходом, без ручних змін у БД. Перед проходом `docker compose down -v && docker compose up --build -d`.

| # | Роль | Дія | Очікування |
| --- | --- | --- | --- |
| 1 | Provider | Увійти, завантажити `data/payroll.csv` | Набір у списку, профіль і Quality Score **91,8** |
| 2 | Provider | Відкрити PII | `full_name`, `ipn`, `iban`, клас Personal |
| 3 | Provider | Анонімізація: усі три — маскування, прев'ю, «Застосувати» | Очищена версія створена |
| 4 | Provider | Публікація: правова підстава (згода, `analytics`, до 31.12.2027), термін зберігання 31.12.2027 | Чек-лист 5/5 ✔, клас **Confidential**, статус «Опубліковано» |
| 5 | Consumer | Каталог → `payroll` → «Запросити доступ», мета «Аналітика» | Запит «Очікує» |
| 6 | Provider | «Запити на доступ» → «Схвалити» | Статус «Схвалено» |
| 7 | Consumer | «Мої запити» → «Завантажити» | Файл `payroll_clean.csv` без сирих ІПН, IBAN і ПІБ |
| 8 | Steward | «Журнал аудиту» | Послідовність `PII_SCAN` → `UPLOAD_DATASET` → `ANONYMIZE` → `PUBLISH` → `CREATE_LEGAL_BASIS` → `REQUEST` → `REQUEST_APPROVED` → `DOWNLOAD` (сканування PII пишеться ще під час завантаження, тому йде першим), у записах немає значень PII |
- **Автотест:** `test_publication_gate.py::test_full_publication_and_exchange_flow`, `test_exchange_negative.py::test_json_dataset_end_to_end_without_raw_pii`.

### TC-E2E.2 Негативна гілка для демо: відкликання згоди · P1 · вручну
| # | Роль | Дія | Очікування |
| --- | --- | --- | --- |
| 1 | — | Повторити TC-E2E.1, кроки 1–6, для `customers.json` | Запит схвалено |
| 2 | Provider | Відкликати згоду | Підстава «Відкликано», `CONSENT_REVOKED` в аудиті |
| 3 | Consumer | «Завантажити» | Відмова «Згоду відкликано», файл не віддається, `DENY` в аудиті |
- **Ручний:** демо в UI.

---

## 9. Розбіжності специфікації та реалізації (знайдено на `05e0707`, рішення на 29.11)

Рішення PO щодо пп. 1, 3, 4, 5 зафіксовано в [ADR-002](../adr/ADR-002-discrepancies-uc06-uc10.md). Коли задачу злито, позначку ⚠ у кейсах знімаємо, а «Статус» міняємо на «Закрито».

| # | Кейс | Специфікація | Код | Рішення | Задача | Статус |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | TC-05.2, TC-N5.5, TC-N6.5 | Після публікації очищена версія не змінюється | `POST /anonymize` для опублікованого набору дозволено, clean-версія перезаписується мовчки | 409 для `anonymize` і `anonymize/preview`, аудит `CONFLICT` (ADR-002, рішення 2) | SCRUM-80 | Виправлено (SCRUM-80, PR #70, #74) |
| 2 | TC-N9.4 | UC-10, AC2: повторне завантаження дозволено, поки підстава чинна | Після першого завантаження статус `downloaded`, повтор дає 403 | Дозволити `download` для `approved` і `downloaded` (баг) | SCRUM-74 | Виправлено (SCRUM-74, PR #66, #75) |
| 3 | TC-05.2, TC-05.3, TC-09.1, TC-09.2, TC-E2E.1 | Reject-рядки в clean-версію не потрапляють (500 → 484, 1000 → 950) | Анонімізація копіює всі рядки | Відкидати reject-рядки, flag лишати (ADR-002, рішення 1) | SCRUM-79 | Виправлено (SCRUM-79, PR #67) |
| 4 | TC-07.2 | Мета запиту — категорія з переліку | Вільний текст ≥ 10 символів, категорія вгадується за ключовим словом | Прийнятно для MVP, не змінюємо (ADR-002, контекст) | — | Прийнято як є |
| 5 | TC-N7.3, TC-N8.1, TC-N8.4 | Governance 3.4: кожна відмова — в аудит | Дублікат запиту (409) і 404 на `approve` / `reject` в аудит не пишуться | `REQUEST_DATASET` / `FAILURE` для дубліката; `REQUEST_APPROVED` / `REQUEST_REJECTED` з `FAILURE` для 404 (ADR-002, рішення 3) | SCRUM-83 | Виправлено (SCRUM-83, PR #71) |
| 6 | TC-05.3, TC-09.2 | Маска телефону `+380*****NN` | `pd.read_json` читає `phone` як число: `+` губиться, маска `******0963` | Читати JSON без виведення типів (баг) | SCRUM-78 | Виправлено (SCRUM-78, PR #65) |

## 10. Зведена таблиця виконання

Колонку «Статус» заповнюйте під час тестування: `Не виконано`, `Пройдено`, `Не пройдено`, `Заблоковано`. У «Дефект» — ключ задачі Bug у Jira.

| ID | Назва | P | Виконання | ⚠ | Автотест | Статус | Дефект |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TC-05.1 | Прев'ю маскування | P1 | авто + вручну |  | `test_anonymizer.py::test_preview_anonymize` | Не виконано |  |
| TC-05.2 | Clean-версія створюється | P1 | авто + вручну |  | `test_anonymizer.py::test_apply_anonymize_creates_clean_version` | Не виконано | SCRUM-79 |
| TC-05.3 | Маскування контактів | P1 | авто + вручну |  | `test_anonymizer.py::test_mask_phone_from_json_keeps_plus_prefix`, `test_exchange_negative.py::test_json_dataset_end_to_end_without_raw_pii` | Не виконано | SCRUM-78, SCRUM-79 |
| TC-05.4 | Узагальнення дати й віку | P2 | авто |  | `test_anonymizer.py::test_anonymizer_generalize_val` | Не виконано |  |
| TC-05.5 | HMAC детермінований | P1 | авто |  | `test_anonymizer.py::test_anonymizer_hmac_deterministic` | Не виконано |  |
| TC-N5.1 | Ролі при анонімізації | P1 | авто |  | `test_anonymizer.py::test_anonymize_rbac_denials` | Не виконано |  |
| TC-N5.2 | Узагальнення непідтримуваної колонки | P1 | авто |  | `test_anonymizer.py::test_generalize_unsupported_column_raises_422` | Не виконано |  |
| TC-N5.3 | Невідомий метод / колонка | P2 | авто |  | `test_exchange_negative.py::test_invalid_anonymization_request_returns_422` | Не виконано |  |
| TC-N5.4 | Без HMAC-ключа | P1 | вручну |  | Ручний: потрібен запуск `docker compose` без `HMAC_KEY` | Не виконано |  |
| TC-N5.5 | Анонімізація опублікованого | P1 | авто |  | `test_publication_gate.py::test_anonymize_is_locked_after_publication` | Не виконано | SCRUM-80 |
| TC-06.1 | Confidential | P1 | авто + вручну |  | `test_publication_gate.py::test_publish_masked_dataset_as_confidential` | Не виконано |  |
| TC-06.2 | Personal з підставою | P1 | авто + вручну |  | `test_publication_gate.py::test_publish_hmac_requires_active_legal_basis` | Не виконано |  |
| TC-06.3 | Internal | P2 | авто |  | `test_publication_gate.py::test_publish_without_pii_is_internal` | Не виконано |  |
| TC-06.4 | Підказка UC-07 | P2 | вручну |  | Ручний: перевірка тексту підказки в UI | Не виконано |  |
| TC-N6.1 | Немає clean-версії | P1 | авто |  | `test_publication_gate.py::test_gate_requires_clean_version_and_processed_pii` | Не виконано |  |
| TC-N6.2 | Не всі PII оброблено | P1 | авто + вручну |  | `test_publication_gate.py::test_gate_requires_pii_methods_even_with_clean_version` | Не виконано |  |
| TC-N6.3 | HMAC без підстави | P1 | авто |  | `test_publication_gate.py::test_gate_denies_hmac_without_legal_basis`, `test_publication_gate.py::test_gate_denies_hmac_with_revoked_legal_basis` | Не виконано |  |
| TC-N6.4 | Термін зберігання | P1 | авто |  | `test_publication_gate.py::test_publish_denies_past_retention_and_audits_deny` | Не виконано |  |
| TC-N6.5 | Повторна публікація | P2 | авто |  | `test_publication_gate.py::test_publish_twice_returns_conflict` | Не виконано |  |
| TC-N6.6 | Ролі при публікації | P1 | авто |  | `test_publication_gate.py::test_publish_and_check_reject_non_provider_roles`, `test_publication_gate.py::test_publish_and_check_hide_foreign_provider_dataset` | Не виконано |  |
| TC-07.1 | Каталог | P1 | авто + вручну |  | `test_exchange.py::test_full_exchange_workflow` | Не виконано |  |
| TC-07.2 | Запит з метою | P1 | авто + вручну | ⚠ | `test_exchange.py::test_full_exchange_workflow` | Не виконано |  |
| TC-N7.1 | Неопублікований набір | P1 | авто |  | `test_exchange_negative.py::test_request_for_unpublished_dataset_returns_404` | Не виконано |  |
| TC-N7.2 | Запит не від Consumer | P1 | авто |  | `test_exchange_negative.py::test_only_consumer_can_create_request` | Не виконано |  |
| TC-N7.3 | Дублікат запиту | P2 | авто |  | `test_exchange_negative.py::test_duplicate_pending_request_returns_409`, `test_exchange.py::test_exchange_refusals_are_audited_once` | Не виконано | SCRUM-83 |
| TC-N7.4 | Коротка мета | P3 | авто |  | `test_exchange_negative.py::test_short_purpose_is_rejected` | Не виконано |  |
| TC-08.1 | Власник схвалює | P1 | авто + вручну |  | `test_exchange.py::test_full_exchange_workflow` | Не виконано |  |
| TC-08.2 | Власник відхиляє | P1 | авто |  | `test_exchange_negative.py::test_rejected_request_cannot_be_downloaded` | Не виконано |  |
| TC-N8.1 | Схвалення не власником | P1 | авто + вручну |  | `test_exchange.py::test_exchange_foreign_provider_cannot_review`, `test_rbac_matrix.py::test_denied_review_keeps_request_pending` | Не виконано | SCRUM-83 |
| TC-N8.2 | Недійсна підстава | P1 | авто |  | `test_exchange_negative.py::test_approve_without_valid_basis_is_blocked`, `test_exchange.py::test_exchange_purpose_mismatch_fails_approval` | Не виконано |  |
| TC-N8.3 | Повторне рішення | P2 | авто |  | `test_exchange_negative.py::test_repeated_decision_returns_409`, `test_exchange.py::test_exchange_refusals_are_audited_once` | Не виконано |  |
| TC-N8.4 | Неіснуючий запит | P3 | авто |  | `test_exchange_negative.py::test_review_missing_request_returns_404`, `test_exchange.py::test_exchange_refusals_are_audited_once` | Не виконано | SCRUM-83 |
| TC-09.1 | Завантаження CSV | P1 | авто + вручну |  | `test_exchange.py::test_full_exchange_workflow`, `test_publication_gate.py::test_full_publication_and_exchange_flow` | Не виконано | SCRUM-79 |
| TC-09.2 | Завантаження JSON | P2 | авто + вручну |  | `test_exchange_negative.py::test_json_dataset_end_to_end_without_raw_pii` | Не виконано | SCRUM-78, SCRUM-79 |
| TC-N9.1 | Без схвалення | P1 | авто |  | `test_exchange_negative.py::test_download_of_not_approved_request_is_denied` | Не виконано |  |
| TC-N9.2 | Чужий запит | P1 | авто |  | `test_exchange.py::test_exchange_foreign_consumer_cannot_download` | Не виконано |  |
| TC-N9.3 | Згоду відкликано | P1 | авто + вручну |  | `test_exchange.py::test_exchange_revoked_legal_basis_blocks_download` | Не виконано |  |
| TC-N9.4 | Повторне завантаження | P2 | авто |  | `test_exchange_negative.py::test_repeat_download_is_allowed_while_basis_is_valid`, `test_exchange.py::test_full_exchange_workflow` | Не виконано | SCRUM-74 |
| TC-10.1 | Власник відкликає | P1 | авто + вручну |  | `test_legal_basis_revocation.py::test_owner_can_revoke_and_audit_has_no_document_ref` | Не виконано |  |
| TC-10.2 | Steward відкликає | P1 | авто + вручну |  | `test_legal_basis_revocation.py::test_steward_can_revoke_via_api_alias` | Не виконано |  |
| TC-10.3 | Договір через API | P3 | авто |  | `test_legal_basis_revocation.py::test_contract_basis_can_be_revoked_via_api` | Не виконано |  |
| TC-N10.1 | Consumer не відкликає | P1 | авто |  | `test_legal_basis_revocation.py::test_consumer_cannot_revoke` | Не виконано |  |
| TC-N10.2 | Чужа / неіснуюча підстава | P1 | авто |  | `test_legal_basis_revocation.py::test_unknown_and_foreign_revoke_share_404_detail` | Не виконано |  |
| TC-N10.3 | Повторне відкликання | P2 | авто |  | `test_legal_basis_revocation.py::test_repeated_revoke_returns_409` | Не виконано |  |
| TC-E2E.1 | Наскрізний обмін | P1 | вручну + авто |  | `test_publication_gate.py::test_full_publication_and_exchange_flow`, `test_exchange_negative.py::test_json_dataset_end_to_end_without_raw_pii` | Не виконано | SCRUM-79; крок 8 в UI — розділ 6, п. 1 у `test-cases-uc11-uc13.md` |
| TC-E2E.2 | Демо відкликання | P1 | вручну |  | Ручний: демо в UI | Не виконано |  |

## 11. Зв'язок з автотестами

- Покриті раніше (32 з 45 кейсів першої версії, повністю або частково; TC-N5.4 — через compose smoke у CI): `test_anonymizer.py`, `test_publication_gate.py`, `test_exchange.py`, `test_legal_basis_revocation.py`, `test_legal_basis_service.py`.
- Додано в **SCRUM-68**, файл `backend/tests/test_exchange_negative.py`:

| Кейс | Тест |
| --- | --- |
| TC-N5.3 | `test_invalid_anonymization_request_returns_422` (невідомий метод, відсутня колонка, недопустиме узагальнення; preview і застосування) |
| TC-N7.1 | `test_request_for_unpublished_dataset_returns_404` |
| TC-N7.2 | `test_only_consumer_can_create_request` |
| TC-N7.3 | `test_duplicate_pending_request_returns_409` |
| TC-N7.4 | `test_short_purpose_is_rejected` |
| TC-08.2 | `test_rejected_request_cannot_be_downloaded` |
| TC-N8.2 (a–c) | `test_approve_without_valid_basis_is_blocked` |
| TC-N8.3 | `test_repeated_decision_returns_409` |
| TC-N8.4 | `test_review_missing_request_returns_404` |
| TC-N9.1 | `test_download_of_not_approved_request_is_denied` |
| TC-N9.4 | `test_repeat_download_is_allowed_while_basis_is_valid` (SCRUM-74 виправлено) |
| TC-09.1, TC-09.2, TC-E2E.1 крок 8 | `test_json_dataset_end_to_end_without_raw_pii` |

- Разом автотестами покрито **44 з 46** кейсів. TC-N9.4 (дефект SCRUM-74) виправлено, `xfail` знято. TC-E2E.2 (UI-демо відкликання) лишається ручним прогоном перед захистом.
- Що треба змінити в автотестах після задач Спринта 4 (SCRUM-90):
  - SCRUM-79: `test_json_dataset_end_to_end_without_raw_pii` чекає 1000 записів → 950; перевірити `row_count` у `test_apply_anonymize_creates_clean_version` і `test_full_publication_and_exchange_flow`;
  - SCRUM-80: новий тест для TC-N5.5;
  - SCRUM-83: перевірка `FAILURE` в аудиті для TC-N7.3, TC-N8.1 (a), TC-N8.4;
  - SCRUM-78: перевірка маски `+380*****NN` у наскрізному тесті на `customers.json`.
- Ролеві перевірки нових ендпоінтів Спринту 3 (п'ять ролей, включно з чужим Provider) — у `RESOURCE_MATRIX` у `test_rbac_matrix.py` (SCRUM-51), опис у `docs/testing/rbac-matrix.md`.
