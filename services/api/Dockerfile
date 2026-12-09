FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

EXPOSE 8000
# Boot path: create the schema, run the seed step, then serve.
# create_all is idempotent, and the seed step only creates the demo
# accounts when SEED_DEMO_ACCOUNTS=true (render.yaml sets it for the
# evaluation window; the code default is off), so restarts and
# redeploys never duplicate rows and never silently gain demo logins.
# $PORT is injected by Render; it defaults to 8000 for local/compose
# use (compose overrides this CMD with the same sequence).
CMD ["sh", "-c", "python -m app.db.init_db && python -m app.seed.seed_data && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
