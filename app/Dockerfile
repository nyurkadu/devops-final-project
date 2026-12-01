FROM python:3.12-slim

# Print logs immediately, without buffering
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Dependencies first: this layer is cached while requirements.txt does not change
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "1", "--threads", "4", "--access-logfile", "-", "app:app"]
