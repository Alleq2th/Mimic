FROM python:3.11-slim

# Install system dependencies: ffmpeg, fonts, build tools
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    fonts-dejavu-core \
    fonts-liberation \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install python dependencies
COPY backend/requirements.txt requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend code
COPY backend/ /app/

# Copy static frontend files into /app/static
RUN mkdir -p /app/static
COPY index.html /app/static/
COPY director.js /app/static/
COPY engine.js /app/static/
COPY extractor.js /app/static/
COPY metaphors.js /app/static/
COPY music.js /app/static/
COPY sfx.js /app/static/
COPY tts.js /app/static/
COPY videogen.js /app/static/

# Create outputs and temp directories
RUN mkdir -p /app/outputs /app/temp

# Environment configuration
ENV PORT=10000
ENV PYTHONUNBUFFERED=1
ENV STATIC_DIR=/app/static

EXPOSE 10000

CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-10000}"]
