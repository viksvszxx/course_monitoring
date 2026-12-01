# course_monitoring — ЛР15–18

Навчальний Django-проєкт моніторингу температури обладнання (лабораторні роботи 15–18).

## Варіант 5 — Кімната мережевого обладнання

| Device | serial | Паспорт | Мітки |
|---|---|---|---|
| Мережа стійка | V05-A | Стійка А | Мережеве, Вентиляція |
| Мережа шафа | V05-B | Шафа Б | Мережеве |
| Офіс | V05-C | — | Резерв (без вимірювань) |

Пошук `q = "Мережа"` → V05-A, V05-B. Поріг 35 °C.
Додатковий критерій (ЛР18): на сторінці пристрою вимірювання з `temperature > 35` позначаються
«ПЕРЕВИЩЕННЯ ПОРОГА»; рівно 35 °C перевищенням не вважається.

## Що реалізовано

- ЛР15: середовище, проєкт `config`, застосунок `monitoring`.
- ЛР16: модель `Device` (унікальний `serial`), admin, сторінки переліку й деталі, пошук `?q=`.
- ЛР17: `Tag` (M:N), `Passport` (1:1, CASCADE), `Measurement` (1:N, PROTECT, Decimal, −80…150 через
  валідатори й CheckConstraint), annotate на головній, команди `load_profile` і `orm_demo`.
- ЛР18: `Device.owner` (PROTECT, null=True), форма `/measurements/new/` лише для власних пристроїв
  (login_required + `queryset(owner=user)` + csrf_token), критерій > 35, 42 автоматичні тести.

Міграції: `0001_initial` → `0002_tag_passport_device_tags_measurement` → `0003_device_owner`.

## Середовище

Windows, Python 3.12.10 (64 bit), Django 6.1.2, SQLite 3.49.1. Повний список — `requirements-lock.txt`.

## Відтворення з чистої бази (Windows, PowerShell)

```
git clone https://github.com/viksvszxx/course_monitoring.git
cd course_monitoring
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe manage.py test monitoring -v 2
.\.venv\Scripts\python.exe manage.py load_profile --variant 5
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

Власників пристроїв (`owner`) призначає адміністратор у `/admin/`. Нічийні пристрої (owner = NULL)
лишаються в базі, але форма не дозволяє додавати їм вимірювання. Вхід до форми — через
`/admin/login/` навчальним staff-обліковим записом (LOGIN_URL).

## Порівняльні приклади Flask / FastAPI

```
.\.venv\Scripts\python.exe -m flask --app framework_examples.flask_app run --host 127.0.0.1 --port 5000
.\.venv\Scripts\python.exe -m uvicorn framework_examples.fastapi_app:app --host 127.0.0.1 --port 8001
.\.venv\Scripts\python.exe -m unittest framework_examples.test_frameworks -v
```

## Що не зберігається в репозиторії

`.venv/`, `__pycache__/`, `db.sqlite3` та інші `*.sqlite3`, резервні копії `*.bak`, `.env`.
Паролі навчальних облікових записів у репозиторій не додаються.
