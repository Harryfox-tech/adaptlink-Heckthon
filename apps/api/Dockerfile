FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    SIMULATOR_V2_ENABLED=true \
    SKILL_SHARED_TRAINING_ENABLED=true

WORKDIR /app

# Runtime libraries for local OCR of student practice screenshots.
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-bin libgomp1 \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir --upgrade pip

COPY apps/api/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# copy app source
COPY apps/api/app /app/app
COPY apps/api/migrations /app/migrations
COPY apps/api/scripts /app/scripts

# Railway public networking needs a fixed port.
EXPOSE 8080

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port 8080 --app-dir /app"]

