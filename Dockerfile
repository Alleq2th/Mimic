FROM python:3.11-slim

# Install system dependencies: ffmpeg, tesseract-ocr, fonts, build tools, nodejs, vulkan/lavapipe
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    tesseract-ocr \
    fonts-dejavu-core \
    fonts-liberation \
    build-essential \
    curl \
    ca-certificates \
    gnupg \
    libvulkan1 \
    mesa-vulkan-drivers \
    && mkdir -p /etc/apt/keyrings \
    && curl -fsSL https://deb.nodesource.com/gpgkey/nodesource-repo.gpg.key | gpg --dearmor -o /etc/apt/keyrings/nodesource.gpg \
    && echo "deb [signed-by=/etc/apt/keyrings/nodesource.gpg] https://deb.nodesource.com/node_20.x nodistro main" | tee /etc/apt/sources.list.d/nodesource.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends nodejs \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install python dependencies
COPY backend/requirements.txt requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Copy assets and backend application
COPY assets/ /app/assets/
COPY backend/ /app/

# Install motion engine dependencies
RUN if [ -d "/app/motion_engine" ]; then cd /app/motion_engine && npm ci --omit=dev; fi

# Create runtime directories
RUN mkdir -p /app/static /app/outputs /app/temp /app/data

# Environment configuration
ENV PORT=10000
ENV PYTHONUNBUFFERED=1
ENV STATIC_DIR=/app/static
ENV STORAGE_LOCAL_DIR=/app/outputs
ENV TEMP_DIR=/app/temp
ENV VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/lvp_icd.json
ENV MIMIC_REPO_ROOT=/app

EXPOSE 10000

CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-10000}"]
