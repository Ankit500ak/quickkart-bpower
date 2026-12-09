FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

EXPOSE 8000
# Boot path: create the schema and seed the demo data, then serve.
# Both steps are idempotent (create_all is a no-op on existing tables;
# seed() skips when the demo data is already present), so restarts and
# redeploys never duplicate rows. $PORT is injected by Render; it
# defaults to 8000 for local/compose use (compose overrides this CMD
# with the same sequence).
CMD ["sh", "-c", "python -m app.db.init_db && python -m app.seed.seed_data && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
