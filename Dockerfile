FROM python:3.11-slim

# Install system dependencies: ffmpeg, tesseract-ocr, fonts, build tools
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    tesseract-ocr \
    fonts-dejavu-core \
    fonts-liberation \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install python dependencies
COPY backend/requirements.txt requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend application and authoritative static files
COPY backend/ /app/

# Create runtime directories
RUN mkdir -p /app/static /app/outputs /app/temp /app/data

# Environment configuration
ENV PORT=10000
ENV PYTHONUNBUFFERED=1
ENV STATIC_DIR=/app/static
ENV STORAGE_LOCAL_DIR=/app/outputs
ENV TEMP_DIR=/app/temp

EXPOSE 10000

CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-10000}"]
