# Python Automation Toolkit - Dockerfile

FROM python:3.11-slim

WORKDIR /app

# Instaluj system dependencies
RUN apt-get update && apt-get install -y \
    sqlite3 \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Kopíruj requirements
COPY requirements.txt .

# Instaluj Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Kopíruj aplikaci
COPY . .

# Health check
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import requests; requests.get('http://localhost:8000/health', timeout=2)" || exit 1

# Expose port
EXPOSE 8000

# Spuštění aplikace
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
