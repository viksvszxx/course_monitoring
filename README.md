# course_monitoring — ЛР15

Навчальний Django-проєкт для лабораторних робіт 15–18: моніторинг температури обладнання.
У ЛР15 налаштовано середовище, створено проєкт `config` і застосунок `monitoring`.
Моделі, маршрути й дані додаються в наступних роботах.

## Варіант

**Варіант 5 — Кімната мережевого обладнання**

| Параметр | Значення |
|---|---|
| Пристрої (Device) | Мережа стійка; Мережа шафа; Офіс |
| Пошуковий запит `q` | Мережа |
| Поріг температури | 35 °C |

### План даних (для ЛР16–18)

Повний профіль варіанта береться з `profiles_15_18.json` (запис з `"variant": 5`):

- три пристрої (Device), пов'язані через `serial`;
- два паспорти пристроїв;
- три мітки та зв'язки міток з пристроями;
- десять вимірювань: `temperature` як десяткове число (`Decimal`, не `float`), `measured_at` у форматі ISO 8601 в UTC (`+00:00`);
- пошук за `q = "Мережа"`, поріг 35 °C і додатковий критерій з профілю.

У ЛР15 моделі, паспорти й вимірювання ще **не** створюються.

## Середовище

| Компонент | Версія |
|---|---|
| ОС | Windows |
| Python | 3.12.10 (64 bit) |
| Django | 6.1.2 |
| asgiref | 3.13.0 |
| sqlparse | 0.6.1 |
| tzdata | 2026.6 |
| SQLite | 3.49.1 |

- `requirements.txt` — прямі залежності (Django, Flask, FastAPI, HTTPX2, Uvicorn);
- `requirements-lock.txt` — повний перевірений список версій (`pip freeze`).

Налаштування: `LANGUAGE_CODE = "uk"`, `TIME_ZONE = "Europe/Kyiv"`, база даних SQLite.

## Запуск (Windows, PowerShell)

```
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -VV
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

Після запуску відкрити http://127.0.0.1:8000/ у браузері. Зупинка сервера: `Ctrl+C`.

## Запуск (Linux / macOS)

```
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-lock.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py check
.venv/bin/python manage.py runserver 127.0.0.1:8000
```

## Що не зберігається в репозиторії

`.venv/`, `__pycache__/`, `db.sqlite3`, `.env` — середовище, кеші, локальна база даних і секрети.
База створюється заново командою `migrate`.
