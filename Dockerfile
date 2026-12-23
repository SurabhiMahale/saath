# The API alone, to run anywhere that takes a container. The live site runs on Vercel and doesn't use this file.
FROM python:3.12-slim

# Print logs at once. Traces go to the log instead of a file, and never hold her words.
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 TRACE_FILE=-

WORKDIR /srv
# Packages first: Docker keeps this slow step until requirements.txt changes.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt "uvicorn>=0.38"
COPY app app
COPY data data

# Not the root user, so a break-in can do less.
RUN useradd --system app
USER app

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s \
  CMD ["python", "-c", "import os, urllib.request as u; u.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", 8000)}/api/health')"]
# Cloud hosts choose the port through PORT. The Gemini key is given when it starts, and is never in the image.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --no-access-log"]
