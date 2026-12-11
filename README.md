# ToDo и Short URL

1. Перейдите в каталог проекта: `cd finaldz`.
2. Запустите оба сервиса через Docker: `docker compose up --build -d`. Для запуска без Docker выполните `uv sync --frozen`, затем в двух терминалах — `uv run uvicorn todo_app.app:app --port 8000` и `uv run uvicorn shorturl_app.app:app --port 8001`.
3. Откройте документацию: [ToDo](http://localhost:8000/docs) и [Short URL](http://localhost:8001/docs). Команды для ручной проверки есть в [CURL.md](finaldz/CURL.md). Остановить контейнеры: `docker compose down`.
