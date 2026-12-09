# Тест-кейси: UC-11 «Переглянути журнал аудиту», UC-12 «Переглянути картку набору в каталозі», UC-13 «Видалити версії після терміну зберігання»

Документ закриває останні три прецеденти без тест-кейсів (SCRUM-89). Формат той самий, що в `test-cases-uc06-uc10.md`.

> **Статус.** Кейси складено за специфікаціями UC-11 – UC-13 (`UC_Specifications_DCR.docx`), [ADR-002](../adr/ADR-002-discrepancies-uc06-uc10.md) (рішення 3 і 5), контрактом API Спринта 4 ([`docs/api/contract-sprint-4-uc12-uc13.md`](../api/contract-sprint-4-uc12-uc13.md), PR #54) і кодом `main` на коміті `8f53b53` (28.11.2026).
>
> - **UC-11** у бекенді реалізовано частково (лише `GET /api/audit` без фільтрів), сторінка в UI — заглушка. Позначка **⚠** — розбіжність зі специфікацією (розділ 6).
> - **UC-12** (картка, пошук, фільтр) і **UC-13** (видалення) реалізуються в Спринті 4 (SCRUM-81, 82, 84, 85, 86). Кейси написано наперед за контрактом. До злиття відповідних PR їхній статус — `Заблоковано`.
>
> **Оновлення 10.12.2026 (SCRUM-90).** Злито SCRUM-81 (PR #57), SCRUM-82 (PR #61), SCRUM-84 (PR #56), SCRUM-85 (PR #64), SCRUM-86 (PR #60), SCRUM-102 (PR #72), SCRUM-103 (PR #79). Позначки ⚠ і статуси «Заблоковано» знято, для кожного кейсу вказано автотест або причину ручної перевірки.

## 0. Відповідність плану проєкту

Нумерація продовжує `test-cases-uc06-uc10.md` і збігається з номером прецедента. У специфікаціях UC-11 – UC-13 є посилання на ID з початкового плану: вони відповідають кейсам цього документа так.

| ID у документі | Прецедент | Посилання в специфікації | Кейси |
| --- | --- | --- | --- |
| TC-11 | UC-11 Журнал аудиту | TC-N4 (EX1) | TC-11.1 – TC-11.5, TC-N11.1 – TC-N11.4 |
| TC-12 | UC-12 Картка набору | TC-07 | TC-12.1 – TC-12.6, TC-N12.1 – TC-N12.5 |
| TC-13 | UC-13 Видалення після терміну | TC-N5 (EX3) | TC-13.1 – TC-13.7, TC-N13.1 – TC-N13.6 |
| TC-E2E | Демо видалення | — | TC-E2E.3 |

Разом **34 кейси**: 18 позитивних, 15 негативних, 1 наскрізний. Для кожного прецедента є щонайменше один позитивний і один негативний кейс (вимога вказівок, етап 6).

## 1. Середовище і дані

**Запуск і акаунти:** як у `test-cases-uc06-uc10.md`, розділ 1. Пароль усіх тестових акаунтів — `password123`. Для кейсів з чужим Provider створити `provider2@example.com` вручну або фікстурою.

**Набори:** `data/payroll.csv` (500 рядків, після відкидання reject-рядків — 484, ADR-002, рішення 1) і `data/customers.json` (1000 / 950). Для UC-12 і UC-13 потрібен опублікований набір: пройти TC-E2E.1 з `test-cases-uc06-uc10.md`, кроки 1–4.

**Ендпоінти:**

| Дія | Ендпоінт | Стан у `ef4849e` |
| --- | --- | --- |
| Журнал аудиту | `GET /api/audit` (аліас `/audit`) | є; фільтр `?dataset_id=` (SCRUM-102, PR #72), фільтри й експорт CSV в UI (SCRUM-103, PR #79) |
| Каталог з пошуком і фільтром | `GET /api/catalog?q=…&data_class=…` | є, з параметрами `q` і `data_class` (SCRUM-82, PR #61) |
| Картка набору | `GET /api/catalog/{id}` | є (SCRUM-82, PR #61) |
| Опис і семантика колонок | `PATCH /api/datasets/{id}/metadata` | є (SCRUM-82, PR #61) |
| Дострокове видалення | `POST /api/datasets/{id}/expire` | є (SCRUM-81, PR #57) |
| Один прохід планувальника | `docker compose exec backend python -m app.services.retention` | є (SCRUM-81, PR #57) |

**Налаштування планувальника** (контракт, розділ 3): `RETENTION_SCHEDULER_ENABLED` (за замовчуванням `true`, у тестах `false`), `RETENTION_CHECK_INTERVAL_SECONDS` (за замовчуванням `3600`).

**Як отримати прострочений набір для ручного тесту.** Ворота публікації не дозволяють `retention_until` у минулому, тому після публікації термін зсувають у БД:

```bash
docker compose exec db psql -U postgres -d app_db \
  -c "UPDATE datasets SET retention_until = current_date - 1 WHERE id = <id>;"
docker compose exec backend python -m app.services.retention
```

Для дострокового видалення (AC1) зсувати термін не потрібно.

**Формат подій аудиту:** `actor`, `action`, `object`, `result`, `timestamp`. Нові події UC-12 і UC-13 (контракт, розділи 5 і 6):

| `action` | `object` | Коли |
| --- | --- | --- |
| `DELETE` | `dataset:{id}:version:{version_id}:{raw\|clean}` | Видалено файл версії (або `FAILURE`, якщо не вдалося) |
| `EXPIRE` | `dataset:{id}` або `request:{id}` | Набір або запит перейшов у `expired` |
| `DENY` | `request:{id}:expired` | Завантаження після видалення (410) |
| `UPDATE_METADATA` | `dataset:{id}` | Збережено опис або семантику |
| `VIEW_CARD` | `dataset:{id}` | Відмова 404 на картку |

---

## 2. UC-11. Журнал аудиту

### TC-11.1 Steward переглядає журнал · P1 · авто + вручну
- **Передумови:** у журналі є події з TC-E2E.1 (`test-cases-uc06-uc10.md`).
- **Кроки:** увійти як `steward@example.com`, відкрити «Журнал аудиту».
- **Очікуваний результат:**
  - `GET /api/audit` → 200. Кожен запис має `id`, `timestamp`, `actor`, `action`, `object`, `result`; найновіші події першими.
  - В UI таблиця з колонками «Час», «Хто», «Дія», «Об'єкт», «Результат».
  - Сам перегляд пишеться в аудит: `GET_AUDIT`, actor — email Steward.
- **Автотест:** `test_audit.py::test_get_audit_as_data_steward`.

### TC-11.2 Фільтри за користувачем, дією, датою і результатом · P1 · авто + вручну
- **Кроки:** у журналі задати по черзі:
  - (a) користувач `consumer@example.com`;
  - (b) дія `DENY`;
  - (c) діапазон дат «сьогодні»;
  - (d) результат `FORBIDDEN`;
  - (e) комбінацію (a) + (b).
- **Очікуваний результат:** показано лише події, що відповідають усім заданим фільтрам; скидання фільтрів повертає повний список.
- **Ручний:** фільтри застосовуються в UI (браузер), API їх не має.

### TC-11.3 AC2. Ланцюжок подій одного набору · P1 · вручну
- **Передумови:** для `payroll.csv` пройдено TC-E2E.1 і TC-13.4 (дострокове видалення).
- **Кроки:** у журналі відфільтрувати за набором `payroll`.
- **Очікуваний результат:** ланцюжок у хронологічному порядку:
  1. `PII_SCAN`, `UPLOAD_DATASET` — завантаження;
  2. `ANONYMIZE`;
  3. `PUBLISH`;
  4. `CREATE_LEGAL_BASIS`;
  5. `REQUEST`;
  6. `REQUEST_APPROVED`;
  7. `DOWNLOAD`;
  8. `DELETE` × 2, `EXPIRE` — видалення.
- **Автотест:** `test_audit.py::test_audit_filter_by_dataset`, `test_exchange_negative.py::test_json_dataset_end_to_end_without_raw_pii`.

### TC-11.4 AC1. Експорт відфільтрованих подій у CSV · P2 · вручну
- **Кроки:** застосувати фільтр з TC-11.2 (b), натиснути «Експорт CSV».
- **Очікуваний результат:**
  - Завантажено файл `audit_<дата>.csv` у UTF-8 із заголовком `timestamp,actor,action,object,result`.
  - Рядків стільки ж, скільки подій на екрані.
  - Експорт пишеться в аудит (`EXPORT_AUDIT`).
- **Зараз у коді:** експорт CSV формує браузер (SCRUM-103, PR #79); подія `EXPORT_AUDIT` не пишеться.
- **Ручний:** CSV формує браузер, файл перевіряється в Excel.

### TC-11.5 У журналі немає PII і секретів · P1 · авто + вручну
- **Передумови:** пройдено TC-E2E.1 і TC-E2E.2 (`test-cases-uc06-uc10.md`).
- **Кроки:** переглянути всі події журналу (або вивантажити `GET /api/audit`) і шукати:
  - 3–5 сирих значень з `data/payroll.csv` (ІПН, IBAN, ПІБ) і `data/customers.json` (email, телефон);
  - номер документа правової підстави (`document_ref`);
  - значення `HMAC_KEY`, паролі, JWT.
- **Очікуваний результат:** жодного збігу. Об'єкти подій містять лише ідентифікатори (`dataset:{id}`, `request:{id}`), назви наборів і колонок.
- **Автотест:** частково — `test_legal_basis_revocation.py::test_owner_can_revoke_and_audit_has_no_document_ref`, `test_exchange_negative.py::test_json_dataset_end_to_end_without_raw_pii` (перевірка email і телефонів).

### TC-N11.1 EX1. Журнал відкриває не Steward · P1 · авто
- **Кроки:** `GET /api/audit` від Provider, Consumer і без токена; у UI Provider відкриває `/audit` за прямим посиланням.
- **Очікуваний результат:**
  - Provider і Consumer — 403, в аудиті `ACCESS_DENIED` / `FORBIDDEN` з actor-користувачем.
  - Без токена — 401, в аудиті `UNAUTHORIZED_ACCESS` / `UNAUTHORIZED` з actor `unauthenticated`.
  - У меню Provider і Consumer пункту «Журнал аудиту» немає; за прямим посиланням — сторінка «Доступ заборонено».
- **Автотест:** `test_audit.py::test_get_audit_forbidden_for_other_roles`, `test_audit.py::test_get_audit_unauthenticated`, `test_rbac_matrix.py::test_rbac_matrix`.

### TC-N11.2 EX2. За фільтрами подій немає · P3 · вручну
- **Кроки:** у фільтрі «Користувач» ввести `nobody@example.com`.
- **Очікуваний результат:** таблиця порожня, повідомлення «Подій не знайдено»; експорт неактивний або дає файл лише із заголовком.
- **Ручний:** перевірка повідомлення і кнопки експорту в UI.

### TC-N11.3 EX3. Steward не отримує вмісту наборів · P1 · авто
- **Кроки:** від Steward:
  - `POST /api/datasets` (завантаження);
  - `GET /api/requests/{id}/download` для схваленого запиту Consumer;
  - `GET /api/datasets/{id}/pii` і `/profile`.
- **Очікуваний результат:**
  - Завантаження — 403; download — 404 (запит не його).
  - PII і профіль — 200, але лише метадані: статистика колонок і масковані приклади. Жодного сирого значення.
  - Відмови пишуться в аудит.
- **Автотест:** `test_rbac_matrix.py::test_rbac_matrix`, `test_rbac_matrix.py::test_resource_rbac_matrix`.

### TC-N11.4 Журнал не можна змінити через API · P2 · авто
- **Кроки:** від Steward `PUT`, `PATCH` і `DELETE` на `/api/audit` і `/api/audit/1`.
- **Очікуваний результат:** 405 або 404; кількість записів у журналі не зменшилась.
- **Ручний:** автотесту немає, перевірити запитами `PUT`, `PATCH`, `DELETE` до `/api/audit`.

---

## 3. UC-12. Картка набору в каталозі

### TC-12.1 Пошук за назвою і фільтр за класом · P1 · авто + вручну
- **Передумови:** опубліковано `payroll` (клас Personal, HMAC для `ipn`) і `customers` (Confidential, лише маскування).
- **Кроки:** від Consumer у каталозі:
  - (a) пошук `PAY`;
  - (b) фільтр «Confidential»;
  - (c) пошук `pay` + фільтр «Personal»;
  - (d) пошук `pay` + фільтр «Confidential»;
  - (e) порожній пошук без фільтра.
- **Очікуваний результат:**
  - (a) лише `payroll` — пошук без урахування регістру;
  - (b) лише `customers`;
  - (c) лише `payroll`;
  - (d) порожній список;
  - (e) обидва набори, від нових до старих за `published_at`.
  - API: `GET /api/catalog?q=PAY&data_class=Personal` → 200.
- **Автотест:** `test_catalog_card.py::test_catalog_search_and_filter`, `test_catalog_card.py::test_catalog_sorted_by_published_at_desc`.

### TC-12.2 Картка набору для Consumer · P1 · авто + вручну
- **Передумови:** TC-12.5 (опис і семантику заповнено), `payroll` опубліковано з підставою `contract`, `reporting`, до 31.12.2027.
- **Кроки:** Consumer відкриває картку `payroll` (`GET /api/catalog/{id}`).
- **Очікуваний результат:**
  - Опис набору, клас, Quality Score (91,8, у UI як 92 %), власник, дата публікації, термін зберігання.
  - Таблиця колонок: назва, тип, семантика, метод. Для `full_name`, `ipn`, `iban` тип `string`, методи `mask` / `hmac` / `mask`; для колонок без методу — вихідний тип.
  - Правова підстава: тип `contract`, мета `reporting`, чинна до 31.12.2027, статус «чинна». **Немає** `document_ref`, `revoked_reason`, `entered_by`.
  - Версії: **лише `clean`** з `row_count = 484`; немає `raw`, `file_path`, `sha256` (UC-12, AC3).
  - У відповіді немає `profile_json`, `pii_json`, значень PII.
  - Кнопка «Подати запит» веде в сценарій UC-08.
- **Автотест:** `test_catalog_card.py::test_card_for_consumer_hides_raw_and_secrets`.

### TC-12.3 AC1. Provider бачить власний неопублікований набір · P1 · авто
- **Передумови:** `customers.json` завантажено, але не опубліковано.
- **Кроки:** Provider відкриває «Набори» і картку `GET /api/catalog/{id}`; потім каталог `GET /api/catalog`.
- **Очікуваний результат:**
  - У «Набори» набір є зі статусом `uploaded`.
  - Картка — 200, `status: "uploaded"`, у `versions` лише `raw` (очищеної версії ще немає).
  - У списку каталогу набору **немає**: каталог показує лише опубліковані для всіх ролей (контракт, 6.2).
- **Автотест:** `test_catalog_card.py::test_card_hidden_from_consumer_and_foreign`, `test_catalog_card.py::test_catalog_lists_only_published_with_new_fields`.

### TC-12.4 AC2. Steward бачить лише метадані · P1 · авто
- **Кроки:** Steward відкриває картку опублікованого `payroll` і неопублікованого `customers`.
- **Очікуваний результат:**
  - Обидві картки — 200.
  - У `versions` є `raw` і `clean`, але без `file_path` і `sha256`.
  - Кнопок завантаження файлу і подання запиту немає.
- **Автотест:** `test_catalog_card.py::test_card_owner_and_steward_see_raw_version`, `test_catalog_card.py::test_card_hidden_from_consumer_and_foreign`.

### TC-12.5 Provider вводить опис і семантику колонок · P1 · авто + вручну
- **Кроки:** Provider на екрані публікації (або через `PATCH /api/datasets/{id}/metadata`) вводить:
  - опис «Виплати працівникам за 2026 р. для зовнішнього аудиту»;
  - семантику для `employee_id`, `full_name`, `ipn`, `amount_uah`;
  - зберігає і повторно відкриває екран.
- **Очікуваний результат:**
  - 200; у відповіді збережені значення.
  - Після повторного відкриття поля заповнені.
  - Картка в каталозі (TC-12.2) показує ті самі опис і семантику; для колонок без семантики — порожньо.
  - Повторний `PATCH` з неповною мапою `column_semantics` **замінює** мапу повністю.
  - В аудиті `UPDATE_METADATA`, `object=dataset:{id}`, `SUCCESS`; тексту опису в журналі немає.
  - Редагування працює і для опублікованого набору.
- **Автотест:** `test_catalog_card.py::test_patch_metadata_owner_success`, `test_catalog_card.py::test_patch_metadata_partial_and_clear`.

### TC-12.6 Статус правової підстави в списку і картці · P2 · авто
- **Кроки:** для трьох опублікованих наборів:
  - (a) одна чинна підстава;
  - (b) підставу відкликано (UC-14);
  - (c) підстава прострочена (`valid_until` у минулому — через БД, як у розділі 1);
  - (d) підстави немає.
- **Очікуваний результат:**
  - `legal_basis_status` у списку: `active`, `revoked`, `expired`, `none`.
  - У картці статус кожного запису обчислено так само, як у `legal_basis_service`: спочатку `revoked`, потім `expired`, інакше `active`.
- **Автотест:** `test_catalog_card.py::test_catalog_legal_basis_status`.

### TC-N12.1 EX1. Неіснуючий або видалений набір · P1 · авто
- **Кроки:** `GET /api/catalog/99999` від усіх ролей; `GET /api/catalog/{id}` від Consumer для набору `expired` (TC-13.1).
- **Очікуваний результат:**
  - 404 `Dataset not found.` у всіх випадках для Consumer і для неіснуючого набору.
  - Набору `expired` немає в списку каталогу.
  - Owner і Steward для `expired` отримують 200 зі `status: "expired"` і заповненим `expired_at`.
  - Відмова пишеться в аудит: `VIEW_CARD`, `FAILURE`.
- **Автотест:** `test_catalog_card.py::test_card_not_found_is_audited`, `test_catalog_card.py::test_card_hidden_from_consumer_and_foreign`.

### TC-N12.2 EX2. Неопублікований набір недоступний Consumer і чужому Provider · P1 · авто
- **Кроки:** `GET /api/catalog/{id}` неопублікованого `customers` від Consumer і від `provider2@example.com`; ті самі користувачі відкривають каталог.
- **Очікуваний результат:** 404, однаковий для «не існує» і «не опубліковано» (рішення PO №8); у списку набору немає.
- **Автотест:** `test_catalog_card.py::test_card_hidden_from_consumer_and_foreign`.

### TC-N12.3 Валідація параметрів каталогу · P2 · авто
- **Кроки:** `GET /api/catalog?q=<101 символ>`; `?data_class=Public`; `?data_class=personal` (нижній регістр).
- **Очікуваний результат:**
  - 422 у всіх трьох випадках.
  - Класу `Public` у системі немає; дозволені лише `Internal`, `Confidential`, `Personal`.
- **Автотест:** `test_catalog_card.py::test_catalog_invalid_params_422`.

### TC-N12.4 Валідація і доступ при редагуванні метаданих · P1 · авто
- **Кроки:** `PATCH /api/datasets/{id}/metadata`:
  - (a) семантика для колонки `xyz`, якої немає в наборі;
  - (b) семантика `""` або довша за 300 символів;
  - (c) опис довший за 2000 символів;
  - (d) від Consumer і Steward;
  - (e) від `provider2@example.com`;
  - (f) для набору `expired`.
- **Очікуваний результат:**
  - (a)–(c) 422;
  - (d) 403 + `ACCESS_DENIED`;
  - (e) 404;
  - (f) 409 `Dataset is expired`.
  - Збережені значення не змінюються.
- **Автотест:** `test_catalog_card.py::test_patch_metadata_validation_422`, `test_catalog_card.py::test_patch_metadata_access`, `test_catalog_card.py::test_patch_metadata_expired_409`.

### TC-N12.5 Каталог і картка без токена · P1 · авто
- **Кроки:** `GET /api/catalog`, `GET /api/catalog/{id}` без заголовка `Authorization`.
- **Очікуваний результат:** 401; в аудиті `UNAUTHORIZED_ACCESS` з actor `unauthenticated`.
- **Автотест:** `test_rbac_matrix.py::test_resource_rbac_matrix`, `test_rbac_matrix.py::test_resource_denial_is_audited`.

---

## 4. UC-13. Видалення після терміну зберігання

### TC-13.1 Планувальник видаляє прострочений набір · P1 · авто + вручну
- **Передумови:**
  - `payroll` опубліковано;
  - є запити Consumer у статусах `pending`, `approved`, `downloaded` і `rejected` (від різних Consumer або послідовно);
  - `retention_until` зсунуто на вчора (розділ 1).
- **Кроки:** запустити один прохід планувальника.
- **Очікуваний результат:**
  - Файли сирої та очищеної версій видалено зі сховища (перевірити шляхи з `dataset_versions.file_path`).
  - Набір: `status = expired`, заповнено `expired_at`, `expired_by = scheduler`.
  - Запити `pending`, `approved`, `downloaded` → `expired`; `rejected` не змінився.
  - Аудит, усі з actor `scheduler`:
    - `DELETE` / `SUCCESS` для `dataset:{id}:version:{vid}:raw` і `…:clean`;
    - `EXPIRE` / `SUCCESS` для `dataset:{id}`;
    - `EXPIRE` / `SUCCESS` для кожного запиту, що перейшов у `expired`.
- **Автотест:** `test_retention.py::test_run_retention_expires_past_dataset`.

### TC-13.2 Метадані, lineage і аудит зберігаються · P1 · авто
- **Передумови:** TC-13.1.
- **Кроки:** від Owner і Steward:
  - відкрити картку `GET /api/catalog/{id}`;
  - `GET /api/datasets/{id}/profile`, `/pii`, `/quality-rules`, `/legal-basis`;
  - перевірити таблиці `dataset_versions`, `anonymization_methods`, `audit_logs`.
- **Очікуваний результат:**
  - Картка 200 з колонками, класом, Quality Score, правовою підставою, версіями (`row_count` raw 500, clean 484).
  - Профіль, PII, правила й підстава — 200; профіль і PII віддаються з БД, файл не перечитується.
  - Записи `dataset_versions` і `anonymization_methods` на місці. Жоден запис аудиту не видалено.
- **Автотест:** `test_retention.py::test_run_retention_expires_past_dataset`, `test_retention.py::test_profile_and_pii_stored_before_expiry_still_served`.

### TC-13.3 Межа терміну: сьогодні і в майбутньому · P1 · авто
- **Кроки:** запустити планувальник для наборів з `retention_until` (a) = сьогодні; (b) = завтра.
- **Очікуваний результат:** обидва набори лишаються `published`, файли на місці, нових подій `DELETE` / `EXPIRE` немає. `retention_until` — останній день, коли дані ще доступні (ADR-002, рішення 5).
- **Автотест:** `test_retention.py::test_run_retention_keeps_dataset_retained_until_today`, `test_retention.py::test_run_retention_keeps_dataset_retained_until_future`.

### TC-13.4 AC1. Steward видаляє набір достроково · P1 · авто + вручну
- **Передумови:** `customers` опубліковано, термін ще не минув; є схвалений запит Consumer.
- **Кроки:** Steward у списку наборів натискає «Видалити зараз», підтверджує у вікні (`POST /api/datasets/{id}/expire`).
- **Очікуваний результат:**
  - 200; у відповіді `status: "expired"`, `expired_by: "steward@example.com"`, `deleted_versions` з `raw` і `clean`, `expired_requests` з id схваленого запиту.
  - UI оновлює статус без перезавантаження сторінки; модальне вікно попереджає, що дія незворотна.
  - Аудит — як у TC-13.1, але actor `steward@example.com`.
- **Автотест:** `test_retention.py::test_manual_expire_steward_success`.

### TC-13.5 Steward бачить видалення в журналі · P2 · вручну
- **Передумови:** TC-13.1 і TC-13.4.
- **Кроки:** Steward у журналі фільтрує за дією `EXPIRE`.
- **Очікуваний результат:** видно обидва видалення; за полем «Хто» (`scheduler` або `steward@example.com`) автоматичне видалення відрізняється від дострокового.
- **Ручний:** фільтр журналу за дією є лише в UI.

### TC-13.6 Повторний запуск нічого не змінює · P2 · авто
- **Передумови:** TC-13.1.
- **Кроки:** запустити планувальник ще раз.
- **Очікуваний результат:** набір `expired` не обробляється повторно; нових подій `DELETE` / `EXPIRE` немає; `expired_at` не змінився.
- **Автотест:** `test_retention.py::test_run_retention_is_idempotent`.

### TC-13.7 Планувальник під час старту і його вимкнення · P3 · вручну
- **Кроки:**
  1. Зсунути термін набору на вчора і перезапустити `backend` з `RETENTION_SCHEDULER_ENABLED=true`.
  2. Повторити для іншого набору з `RETENTION_SCHEDULER_ENABLED=false`.
- **Очікуваний результат:**
  - (1) одразу після старту набір у статусі `expired`.
  - (2) набір лишається `published`, доки планувальник не запустять вручну.
  - Змінні описано в `.env.example` і README.
- **Автотест:** `test_retention.py::test_scheduler_disabled_by_env`, `test_retention.py::test_scheduler_runs_first_pass_at_startup`.

### TC-N13.1 EX1. Сховище недоступне · P1 · авто
- **Кроки:** в автотесті підмінити `os.remove`, щоб він кидав `OSError`; запустити планувальник і, окремо, `POST /expire` від Steward.
- **Очікуваний результат:**
  - Набір лишається `published`, запити не змінились.
  - В аудиті `DELETE` / `FAILURE`.
  - `POST /expire` → 500 `Storage error: dataset files were not deleted`.
  - Інші прострочені набори в тому самому проході обробляються.
  - Після відновлення `os.remove` наступний прохід видаляє набір.
- **Автотест:** `test_retention.py::test_expire_file_delete_failure_ex1`, `test_retention.py::test_run_retention_continues_after_failure`, `test_retention.py::test_manual_expire_storage_error`.

### TC-N13.2 EX2. Файлів уже немає · P2 · авто
- **Кроки:** вручну видалити файли версій простроченого набору, запустити планувальник.
- **Очікуваний результат:** без помилки; набір і відкриті запити → `expired`; подій `DELETE` немає (видаляти нічого), `EXPIRE` є; у відповіді `POST /expire` — порожній `deleted_versions`.
- **Автотест:** `test_retention.py::test_expire_missing_files_ex2`.

### TC-N13.3 EX3. Завантаження після видалення · P1 · авто + вручну
- **Передумови:** TC-13.4 (запит Consumer був `approved`, став `expired`).
- **Кроки:** Consumer у «Моїх запитах» натискає «Завантажити».
- **Очікуваний результат:**
  - 410 `Dataset expired: retention period ended, files were deleted`.
  - В аудиті `DENY`, `object=request:{id}:expired`, `FAILURE`.
  - UI показує «Набір видалено після терміну зберігання», а не загальну помилку; кнопки дій для запиту неактивні.
  - Для чужого запиту — як і раніше 404 (404 перевіряється раніше за 410).
- **Автотест:** `test_retention.py::test_download_expired_returns_410`.

### TC-N13.4 Доступ до дострокового видалення · P1 · авто
- **Кроки:** `POST /api/datasets/{id}/expire` без токена, від Owner, від `provider2@example.com`, від Consumer; від Steward для неіснуючого набору.
- **Очікуваний результат:**
  - 401, 403, 403, 403 — роль перевіряється до пошуку набору, тому Owner і чужий Provider отримують однаковий 403 (контракт, розділ 2).
  - Steward для неіснуючого набору — 404, `EXPIRE` / `FAILURE`.
  - 403 пишеться як `ACCESS_DENIED` / `FORBIDDEN`. Набір не змінився.
  - Кнопки «Видалити зараз» немає в UI Provider і Consumer.
- **Автотест:** `test_retention.py::test_manual_expire_forbidden_for_non_steward`, `test_retention.py::test_manual_expire_not_found_is_audited`, `test_rbac_matrix.py::test_resource_rbac_matrix`.

### TC-N13.5 Дострокове видалення в недопустимому стані · P2 · авто
- **Кроки:** Steward `POST /expire` для (a) неопублікованого набору; (b) набору, що вже `expired`.
- **Очікуваний результат:** 409 `Only published datasets can be expired` і `Dataset is already expired`; в аудиті `EXPIRE` / `CONFLICT`; файли не видалено.
- **Автотест:** `test_retention.py::test_manual_expire_conflict`.

### TC-N13.6 Дії над видаленим набором заблоковано · P1 · авто
- **Передумови:** TC-13.1.
- **Кроки:**
  - Owner: `anonymize/preview`, `anonymize`, `publish/check`, `publish`, `POST /legal-basis`, `GET /quality-violations`;
  - Steward: `POST /legal-basis`, `GET /quality-violations`;
  - Owner: `approve` / `reject` для запиту `expired`;
  - Consumer: новий `POST /api/requests` на набір.
- **Очікуваний результат:**
  - Дії з набором: 409 `Dataset is expired` (для `quality-violations` — теж 409, а не 404 «файл не знайдено»).
  - Рішення по запиту: 409 `Request is already resolved with status expired`.
  - Новий запит: 404, як для неопублікованого набору.
- **Автотест:** `test_retention.py::test_owner_actions_on_expired_dataset_409`, `test_retention.py::test_steward_actions_on_expired_dataset_409`, `test_retention.py::test_review_expired_dataset_conflict`.

---

## 5. Наскрізний сценарій демо видалення

### TC-E2E.3 Демо UC-13: дострокове видалення і відмова в завантаженні · P1 · вручну
Сценарій кроку 9 демо-відео (SCRUM-88) і живого демо.

| # | Роль | Дія | Очікування |
| --- | --- | --- | --- |
| 1 | — | Пройти TC-E2E.1 (`test-cases-uc06-uc10.md`), кроки 1–7 | Consumer завантажив `payroll_clean.csv` |
| 2 | Steward | «Набори» → `payroll` → «Видалити зараз» → підтвердити | Статус «Видалено (термін зберігання минув)» |
| 3 | Consumer | «Мої запити» → «Завантажити» | «Набір видалено після терміну зберігання», файл не віддається |
| 4 | Consumer | «Каталог» | `payroll` у каталозі немає |
| 5 | Provider | Картка `payroll` | Метадані, колонки, версії на місці; статус `expired` |
| 6 | Steward | «Журнал аудиту», фільтр за набором | `DELETE` × 2, `EXPIRE` (набір і запит), `DENY` від Consumer; у записах немає PII |
- **Ручний:** демо в UI.


---

## 6. Розбіжності специфікації та реалізації (стан `8f53b53`)

| # | Кейс | Специфікація | Код | Що робити | Статус |
| --- | --- | --- | --- | --- | --- |
| 1 | TC-11.1, TC-11.2, TC-11.4, TC-N11.2, TC-13.5, TC-E2E.1 крок 8, TC-E2E.3 крок 6 | UC-11: Steward бачить журнал у вигляді таблиці | `frontend/src/pages/AuditPage.tsx` — заглушка `StubPage`, таблиці немає | **Не заплановано в Спринті 4.** Потрібна задача frontend (Софія). Без неї крок 8 обов'язкового демо (аудит) не можна показати в UI | Виправлено (SCRUM-103, PR #79) |
| 2 | TC-11.2, TC-11.4, TC-N11.2 | UC-11: фільтри за користувачем, дією, датою, результатом; AC1 — експорт CSV | `GET /api/audit` повертає всі записи без параметрів, пагінації й експорту | **Не заплановано в Спринті 4.** Потрібна задача backend (Назар): query-параметри `actor`, `action`, `result`, `date_from`, `date_to`, `dataset_id`; `GET /api/audit/export` у CSV. Як варіант — фільтрувати й експортувати на клієнті, якщо записів мало | Виправлено (SCRUM-103, PR #79; `dataset_id` — SCRUM-102, PR #72) |
| 3 | TC-11.3 | UC-11, AC2: ланцюжок подій одного набору | `object` у подіях неоднорідний: `UPLOAD_DATASET` → назва файлу; `REQUEST`, `DOWNLOAD` → `dataset:{id}`; `REQUEST_APPROVED`, `REQUEST_REJECTED`, `DENY` → `request:{id}` без id набору | Для фільтра за набором бекенд має зіставляти `request:{id}` з набором (join з `exchange_requests`) або всі події мають містити `dataset:{id}`. Вирішити разом з п. 2 | Виправлено (SCRUM-102, PR #72) |
| 4 | TC-12.x, TC-13.x | UC-12, UC-13 | Не реалізовано | Заплановано: SCRUM-81, 82, 84, 85, 86 (контракт PR #54) | Виправлено (SCRUM-81, PR #57; SCRUM-82, PR #61; SCRUM-84, PR #56; SCRUM-85, PR #64; SCRUM-86, PR #60) |

## 7. Зведена таблиця виконання

Колонку «Статус» заповнюйте під час тестування: `Не виконано`, `Пройдено`, `Не пройдено`, `Заблоковано`. У «Дефект» — ключ задачі Bug у Jira. «Автотест» — наявний тест або задача, де його буде додано.

| ID | Назва | P | Виконання | ⚠ | Автотест | Статус | Дефект |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TC-11.1 | Steward переглядає журнал | P1 | авто + вручну |  | `test_audit.py::test_get_audit_as_data_steward` | Не виконано |  |
| TC-11.2 | Фільтри журналу | P1 | авто + вручну |  | Ручний: фільтри застосовуються в UI (браузер), API їх не має | Не виконано |  |
| TC-11.3 | Ланцюжок подій набору | P1 | вручну |  | `test_audit.py::test_audit_filter_by_dataset`, `test_exchange_negative.py::test_json_dataset_end_to_end_without_raw_pii` | Не виконано |  |
| TC-11.4 | Експорт CSV | P2 | вручну |  | Ручний: CSV формує браузер, файл перевіряється в Excel | Не виконано |  |
| TC-11.5 | Немає PII і секретів | P1 | авто + вручну |  | частково — `test_legal_basis_revocation.py::test_owner_can_revoke_and_audit_has_no_document_ref`, `test_exchange_negative.py::test_json_dataset_end_to_end_without_raw_pii` (перевірка email і телефонів) | Не виконано |  |
| TC-N11.1 | Журнал не для Steward | P1 | авто |  | `test_audit.py::test_get_audit_forbidden_for_other_roles`, `test_audit.py::test_get_audit_unauthenticated`, `test_rbac_matrix.py::test_rbac_matrix` | Не виконано |  |
| TC-N11.2 | Подій не знайдено | P3 | вручну |  | Ручний: перевірка повідомлення і кнопки експорту в UI | Не виконано |  |
| TC-N11.3 | Steward без вмісту наборів | P1 | авто |  | `test_rbac_matrix.py::test_rbac_matrix`, `test_rbac_matrix.py::test_resource_rbac_matrix` | Не виконано |  |
| TC-N11.4 | Журнал незмінний | P2 | авто |  | Ручний: автотесту немає, перевірити запитами `PUT`, `PATCH`, `DELETE` до `/api/audit` | Не виконано |  |
| TC-12.1 | Пошук і фільтр | P1 | авто + вручну |  | `test_catalog_card.py::test_catalog_search_and_filter`, `test_catalog_card.py::test_catalog_sorted_by_published_at_desc` | Не виконано |  |
| TC-12.2 | Картка для Consumer | P1 | авто + вручну |  | `test_catalog_card.py::test_card_for_consumer_hides_raw_and_secrets` | Не виконано |  |
| TC-12.3 | Неопублікований набір Provider | P1 | авто |  | `test_catalog_card.py::test_card_hidden_from_consumer_and_foreign`, `test_catalog_card.py::test_catalog_lists_only_published_with_new_fields` | Не виконано |  |
| TC-12.4 | Steward — лише метадані | P1 | авто |  | `test_catalog_card.py::test_card_owner_and_steward_see_raw_version`, `test_catalog_card.py::test_card_hidden_from_consumer_and_foreign` | Не виконано |  |
| TC-12.5 | Опис і семантика | P1 | авто + вручну |  | `test_catalog_card.py::test_patch_metadata_owner_success`, `test_catalog_card.py::test_patch_metadata_partial_and_clear` | Не виконано |  |
| TC-12.6 | Статус правової підстави | P2 | авто |  | `test_catalog_card.py::test_catalog_legal_basis_status` | Не виконано |  |
| TC-N12.1 | Неіснуючий / видалений набір | P1 | авто |  | `test_catalog_card.py::test_card_not_found_is_audited`, `test_catalog_card.py::test_card_hidden_from_consumer_and_foreign` | Не виконано |  |
| TC-N12.2 | Неопублікований для Consumer | P1 | авто |  | `test_catalog_card.py::test_card_hidden_from_consumer_and_foreign` | Не виконано |  |
| TC-N12.3 | Валідація каталогу | P2 | авто |  | `test_catalog_card.py::test_catalog_invalid_params_422` | Не виконано |  |
| TC-N12.4 | Валідація метаданих | P1 | авто |  | `test_catalog_card.py::test_patch_metadata_validation_422`, `test_catalog_card.py::test_patch_metadata_access`, `test_catalog_card.py::test_patch_metadata_expired_409` | Не виконано |  |
| TC-N12.5 | Без токена | P1 | авто |  | `test_rbac_matrix.py::test_resource_rbac_matrix`, `test_rbac_matrix.py::test_resource_denial_is_audited` | Не виконано |  |
| TC-13.1 | Планувальник видаляє | P1 | авто + вручну |  | `test_retention.py::test_run_retention_expires_past_dataset` | Не виконано |  |
| TC-13.2 | Метадані зберігаються | P1 | авто |  | `test_retention.py::test_run_retention_expires_past_dataset`, `test_retention.py::test_profile_and_pii_stored_before_expiry_still_served` | Не виконано |  |
| TC-13.3 | Межа терміну | P1 | авто |  | `test_retention.py::test_run_retention_keeps_dataset_retained_until_today`, `test_retention.py::test_run_retention_keeps_dataset_retained_until_future` | Не виконано |  |
| TC-13.4 | Дострокове видалення | P1 | авто + вручну |  | `test_retention.py::test_manual_expire_steward_success` | Не виконано |  |
| TC-13.5 | Видалення в журналі | P2 | вручну |  | Ручний: фільтр журналу за дією є лише в UI | Не виконано |  |
| TC-13.6 | Повторний запуск | P2 | авто |  | `test_retention.py::test_run_retention_is_idempotent` | Не виконано |  |
| TC-13.7 | Старт і вимкнення планувальника | P3 | вручну |  | `test_retention.py::test_scheduler_disabled_by_env`, `test_retention.py::test_scheduler_runs_first_pass_at_startup` | Не виконано |  |
| TC-N13.1 | Сховище недоступне | P1 | авто |  | `test_retention.py::test_expire_file_delete_failure_ex1`, `test_retention.py::test_run_retention_continues_after_failure`, `test_retention.py::test_manual_expire_storage_error` | Не виконано |  |
| TC-N13.2 | Файлів уже немає | P2 | авто |  | `test_retention.py::test_expire_missing_files_ex2` | Не виконано |  |
| TC-N13.3 | Завантаження після видалення | P1 | авто + вручну |  | `test_retention.py::test_download_expired_returns_410` | Не виконано |  |
| TC-N13.4 | Доступ до видалення | P1 | авто |  | `test_retention.py::test_manual_expire_forbidden_for_non_steward`, `test_retention.py::test_manual_expire_not_found_is_audited`, `test_rbac_matrix.py::test_resource_rbac_matrix` | Не виконано |  |
| TC-N13.5 | Недопустимий стан | P2 | авто |  | `test_retention.py::test_manual_expire_conflict` | Не виконано |  |
| TC-N13.6 | Дії над видаленим набором | P1 | авто |  | `test_retention.py::test_owner_actions_on_expired_dataset_409`, `test_retention.py::test_steward_actions_on_expired_dataset_409`, `test_retention.py::test_review_expired_dataset_conflict` | Не виконано |  |
| TC-E2E.3 | Демо видалення | P1 | вручну |  | Ручний: демо в UI | Не виконано |  |

## 8. Зв'язок з автотестами

- Уже покрито автотестами: TC-11.1 (API), TC-11.5 (частково), TC-N11.1, TC-N11.3, TC-N12.5 (каталог) — 5 з 34.
- У SCRUM-90 (автотести Спринта 4) додаються: увесь розділ UC-13 (новий файл `backend/tests/test_retention.py`), картка й пошук UC-12, рядки `GET /api/catalog/{id}`, `PATCH /metadata`, `POST /expire` у `RESOURCE_MATRIX`, TC-N11.4.
- Ручними лишаються: TC-11.3, TC-11.4, TC-N11.2, TC-13.5, TC-13.7, TC-E2E.3.
- Покриття прецедентів UC-01 – UC-14 тест-кейсами після цього документа: **14 з 14**.
