# UNTESTED in the build sandbox (no Docker there). Minimal image for a hosted private beta; terminate HTTPS in front of it (see docker-compose.yml).
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OFTLY_DATA=/data
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend ./backend
COPY frontend ./frontend
RUN useradd -m oftly && mkdir /data && chown oftly /data
USER oftly
WORKDIR /app/backend
EXPOSE 8000
# The app decides which proxies to trust (OFTLY_TRUSTED_PROXIES); uvicorn must not rewrite client addresses itself.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-proxy-headers"]
