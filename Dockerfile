# Dockerfile

# 🐍 Base image with Python and CUDA support for GPU training  
FROM pytorch/pytorch:2.1.0-cuda12.1-cudnn8-runtime

# 📂 Set working directory
WORKDIR /app

# 🔧 Install system dependencies
RUN apt-get update && apt-get install -y \
    curl \
    git \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install dependencies with retry logic
COPY requirements.txt .
COPY requirements-training.txt .

# Install with fallback to training requirements if main fails
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt || \
    pip install --no-cache-dir -r requirements-training.txt

# Copy the full project
COPY . .

# 📁 Create necessary directories
RUN mkdir -p data/processed models/bert-prioritization logs

# Set environment variable to switch between modes
ARG MODE=serve
ENV MODE=${MODE}

# Environment variables for configuration
ENV HOST=0.0.0.0
ENV PORT=8080
ENV LOG_LEVEL=INFO

# Expose port for FastAPI
EXPOSE 8080

# 🚀 Entry point: Intelligent startup with automatic fallback detection
CMD ["bash", "-c", "if [ \"$MODE\" = 'train' ]; then python training/train.py; else python start.py; fi"]
