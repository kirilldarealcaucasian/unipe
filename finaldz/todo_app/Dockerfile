FROM ghcr.io/astral-sh/uv:0.9.13 AS uv
FROM python:3.13-slim
WORKDIR /app
COPY --from=uv /uv /uvx /bin/
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY todo_app/__init__.py todo_app/app.py todo_app/storage.py ./todo_app/
RUN mkdir -p /app/data
ENV DATABASE_PATH=/app/data/database.sqlite3
ENV PATH="/app/.venv/bin:$PATH"
VOLUME /app/data
EXPOSE 80
CMD ["uvicorn", "todo_app.app:app", "--host", "0.0.0.0", "--port", "80"]
