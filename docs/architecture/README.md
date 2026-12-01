# Архітектурні діаграми

Діаграми Спринту 3 (SCRUM-59):

- [Послідовність обміну даними](sequence-exchange.puml) — [PNG](sequence-exchange.png)
- [Послідовність публікації](sequence-publish.puml) — [PNG](sequence-publish.png)
- [Діаграма класів](class-diagram.puml) — [PNG](class-diagram.png)
- [Послідовність UC-13: видалення після терміну](sequence-uc13-expire.puml) — [PNG](sequence-uc13-expire.png) (SCRUM-99)
- [Компоненти](component.puml) — [PNG](component.png), [розгортання](deployment.puml) — [PNG](deployment.png)

Файли `.puml` — джерело істини. PNG відрендерено PlantUML 1.2026.9.

## Матриця Захмана (SCRUM-60)

- [Матриця Захмана 6×6](zachman-matrix.md) — чернетка 0.2; версія 1.0 після merge SCRUM-59 (PR #28) і SCRUM-64 (Activity-діаграми в How, рядки 2–3).

Діаграма обміну даними описує наскрізний flow епіка E7, який реалізує SCRUM-56
(Назар, backend). У межах SCRUM-59 це архітектурний артефакт і контракт для SCRUM-56/57,
а не дублювання реалізації. Exchange flow **не видаляється** з проєкту: він залишається
частиною E7 і має бути узгоджений з реалізацією SCRUM-56.

Діаграма класів — цільовий стан Спринту 3. Її треба фіналізувати після merge
SCRUM-57 (поля публікації), SCRUM-55 (`DatasetVersion` / анонімізація) і SCRUM-58
(чинність правової підстави). Статус звірки — у [diagram-consistency.md](diagram-consistency.md).

## Звірка з кодом Спринту 4 (SCRUM-99)

Стан звірки кожної діаграми з кодом — у [diagram-consistency.md](diagram-consistency.md), розділ «Спринт 4».
