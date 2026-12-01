"""Мінімальний Flask-приклад для порівняння з Django (ЛР15, варіант 5).

Дані зберігаються в пам'яті, база даних SQLite не використовується.
Запуск з кореня проєкту:
    .\.venv\Scripts\python.exe -m flask --app framework_examples.flask_app run --host 127.0.0.1 --port 5000
"""
from flask import Flask, abort, jsonify

app = Flask(__name__)
app.json.ensure_ascii = False  # показувати кирилицю в JSON без \u-кодів

# Невеликий навчальний набір пристроїв (варіант 5 — Кімната мережевого обладнання)
DEVICES = {
    1: {"id": 1, "name": "Мережа стійка"},
    2: {"id": 2, "name": "Мережа шафа"},
    3: {"id": 3, "name": "Офіс"},
}


@app.get("/")
def index():
    # Маршрут "/" для методу GET повертає HTML-рядок
    return "<h1>Моніторинг обладнання</h1>"


@app.get("/devices/<int:device_id>")
def device_detail(device_id):
    # Маршрут з параметром: повертає JSON або 404, якщо пристрою немає
    device = DEVICES.get(device_id)
    if device is None:
        abort(404)
    return jsonify(device)
