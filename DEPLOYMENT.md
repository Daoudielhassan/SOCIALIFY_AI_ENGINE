# 🚀 Socialify AI Engine - Production Deployment Guide

This guide covers deploying the Socialify AI Engine from Docker Hub to production environments.

## 📋 Table of Contents

- [🔧 Prerequisites](#-prerequisites)
- [🐳 Docker Deployment](#-docker-deployment)
- [☸️ Kubernetes Deployment](#️-kubernetes-deployment)
- [🏗️ Docker Compose Setup](#️-docker-compose-setup)
- [🔍 Health Monitoring](#-health-monitoring)
- [📊 Scaling & Load Balancing](#-scaling--load-balancing)
- [🛡️ Security & SSL](#️-security--ssl)
- [🔧 Configuration Management](#-configuration-management)
- [📈 Performance Tuning](#-performance-tuning)
- [🚨 Troubleshooting](#-troubleshooting)

## 🔧 Prerequisites

### Hardware Requirements

**Minimum (CPU-only):**
- 4 CPU cores
- 8GB RAM
- 20GB storage

**Recommended (GPU):**
- 8+ CPU cores
- 16GB+ RAM
- NVIDIA GPU with 6GB+ VRAM
- 50GB+ storage

### Software Requirements

- Docker 20.10+ with NVIDIA Container Runtime
- Linux/Windows Server with GPU drivers
- (Optional) Kubernetes 1.20+
- (Optional) Docker Compose 2.0+

### GPU Setup (NVIDIA)

```bash
# Install NVIDIA Container Runtime
curl -s -L https://nvidia.github.io/nvidia-container-runtime/gpgkey | sudo apt-key add -
distribution=$(. /etc/os-release;echo $ID$VERSION_ID)
curl -s -L https://nvidia.github.io/nvidia-container-runtime/$distribution/nvidia-container-runtime.list | sudo tee /etc/apt/sources.list.d/nvidia-container-runtime.list

sudo apt-get update
sudo apt-get install nvidia-container-runtime

# Restart Docker
sudo systemctl restart docker

# Test GPU access
docker run --rm --gpus all nvidia/cuda:12.1-runtime-ubuntu22.04 nvidia-smi
```

## 🐳 Docker Deployment

### Quick Start (Single Container)

```bash
# Pull the latest image
docker pull daoudielhassan/socialify-ai-engine:latest

# Run with GPU support (recommended)
docker run -d \
  --name socialify-ai \
  --gpus all \
  -p 8000:8000 \
  --restart unless-stopped \
  --memory=8g \
  --cpus=4 \
  -e LOG_LEVEL=INFO \
  daoudielhassan/socialify-ai-engine:latest

# Run CPU-only (fallback)
docker run -d \
  --name socialify-ai-cpu \
  -p 8000:8000 \
  --restart unless-stopped \
  --memory=6g \
  --cpus=4 \
  -e LOG_LEVEL=INFO \
  daoudielhassan/socialify-ai-engine:latest
```

### With Persistent Storage

```bash
# Create volumes for logs and models
docker volume create socialify-logs
docker volume create socialify-models

# Run with persistent storage
docker run -d \
  --name socialify-ai \
  --gpus all \
  -p 8000:8000 \
  --restart unless-stopped \
  -v socialify-logs:/app/logs \
  -v socialify-models:/app/models \
  -v socialify-data:/app/data/processed \
  -e LOG_LEVEL=INFO \
  -e MODEL_PATH=/app/models/bert-prioritization \
  daoudielhassan/socialify-ai-engine:latest
```

### Environment Variables

```bash
# Available environment variables
-e LOG_LEVEL=INFO                    # DEBUG, INFO, WARNING, ERROR
-e MODEL_PATH=/app/models/bert-prioritization
-e CUDA_VISIBLE_DEVICES=0           # GPU device selection
-e MAX_SEQUENCE_LENGTH=256          # Token length limit
-e BATCH_SIZE=32                    # Inference batch size
-e WORKERS=1                        # Uvicorn workers (keep at 1 for GPU)
```

## ☸️ Kubernetes Deployment

### 1. Create Namespace

```yaml
# namespace.yaml
apiVersion: v1
kind: Namespace
metadata:
  name: socialify-ai
  labels:
    name: socialify-ai
```

### 2. Deployment Configuration

```yaml
# deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: socialify-ai-engine
  namespace: socialify-ai
  labels:
    app: socialify-ai-engine
spec:
  replicas: 3
  selector:
    matchLabels:
      app: socialify-ai-engine
  template:
    metadata:
      labels:
        app: socialify-ai-engine
    spec:
      containers:
      - name: ai-engine
        image: daoudielhassan/socialify-ai-engine:latest
        ports:
        - containerPort: 8000
        env:
        - name: LOG_LEVEL
          value: "INFO"
        - name: CUDA_VISIBLE_DEVICES
          value: "0"
        resources:
          requests:
            memory: "4Gi"
            cpu: "1000m"
            nvidia.com/gpu: 1
          limits:
            memory: "8Gi"
            cpu: "4000m"
            nvidia.com/gpu: 1
        livenessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 60
          periodSeconds: 30
          timeoutSeconds: 10
        readinessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 30
          periodSeconds: 10
          timeoutSeconds: 5
        volumeMounts:
        - name: logs-volume
          mountPath: /app/logs
        - name: models-volume
          mountPath: /app/models
      volumes:
      - name: logs-volume
        persistentVolumeClaim:
          claimName: socialify-logs-pvc
      - name: models-volume
        persistentVolumeClaim:
          claimName: socialify-models-pvc
      nodeSelector:
        accelerator: nvidia-tesla-k80  # Adjust for your GPU type
```

### 3. Service Configuration

```yaml
# service.yaml
apiVersion: v1
kind: Service
metadata:
  name: socialify-ai-service
  namespace: socialify-ai
spec:
  selector:
    app: socialify-ai-engine
  ports:
  - protocol: TCP
    port: 80
    targetPort: 8000
  type: LoadBalancer
```

### 4. Ingress Configuration

```yaml
# ingress.yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: socialify-ai-ingress
  namespace: socialify-ai
  annotations:
    kubernetes.io/ingress.class: nginx
    cert-manager.io/cluster-issuer: letsencrypt-prod
    nginx.ingress.kubernetes.io/rate-limit: "100"
    nginx.ingress.kubernetes.io/rate-limit-window: "1m"
spec:
  tls:
  - hosts:
    - ai.socialify.com
    secretName: socialify-ai-tls
  rules:
  - host: ai.socialify.com
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: socialify-ai-service
            port:
              number: 80
```

### Deploy to Kubernetes

```bash
# Apply all configurations
kubectl apply -f namespace.yaml
kubectl apply -f deployment.yaml
kubectl apply -f service.yaml
kubectl apply -f ingress.yaml

# Check deployment status
kubectl get pods -n socialify-ai
kubectl get services -n socialify-ai
kubectl logs -f deployment/socialify-ai-engine -n socialify-ai
```

## 🏗️ Docker Compose Setup

### Production Docker Compose

```yaml
# docker-compose.prod.yml
version: '3.8'

services:
  ai-engine:
    image: daoudielhassan/socialify-ai-engine:latest
    container_name: socialify-ai-engine
    restart: unless-stopped
    ports:
      - "8000:8000"
    environment:
      - LOG_LEVEL=INFO
      - CUDA_VISIBLE_DEVICES=0
      - MODEL_PATH=/app/models/bert-prioritization
    volumes:
      - socialify_logs:/app/logs
      - socialify_models:/app/models
      - socialify_data:/app/data/processed
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 60s

  # Optional: Monitoring with Prometheus
  prometheus:
    image: prom/prometheus:latest
    container_name: socialify-prometheus
    restart: unless-stopped
    ports:
      - "9090:9090"
    volumes:
      - ./monitoring/prometheus.yml:/etc/prometheus/prometheus.yml
      - prometheus_data:/prometheus

  # Optional: Visualization with Grafana
  grafana:
    image: grafana/grafana:latest
    container_name: socialify-grafana
    restart: unless-stopped
    ports:
      - "3000:3000"
    environment:
      - GF_SECURITY_ADMIN_PASSWORD=your_secure_password
    volumes:
      - grafana_data:/var/lib/grafana

  # Optional: Reverse proxy with Nginx
  nginx:
    image: nginx:alpine
    container_name: socialify-nginx
    restart: unless-stopped
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf:ro
      - ./nginx/ssl:/etc/nginx/ssl:ro
    depends_on:
      - ai-engine

volumes:
  socialify_logs:
  socialify_models:
  socialify_data:
  prometheus_data:
  grafana_data:

networks:
  default:
    name: socialify-network
```

### Start Production Stack

```bash
# Start the full stack
docker-compose -f docker-compose.prod.yml up -d

# Check status
docker-compose -f docker-compose.prod.yml ps

# View logs
docker-compose -f docker-compose.prod.yml logs -f ai-engine
```

## 🔍 Health Monitoring

### Health Check Endpoints

```bash
# Basic health check
curl http://localhost:8000/health

# GPU status
curl http://localhost:8000/gpu-status

# Model information
curl http://localhost:8000/model-info

# Performance metrics (Prometheus format)
curl http://localhost:8000/metrics
```

### Monitoring Script

```bash
#!/bin/bash
# monitor.sh - Simple monitoring script

check_health() {
    response=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/health)
    if [ $response -eq 200 ]; then
        echo "✅ AI Engine is healthy"
        return 0
    else
        echo "❌ AI Engine is unhealthy (HTTP $response)"
        return 1
    fi
}

# Run health check
if check_health; then
    exit 0
else
    # Restart container if unhealthy
    echo "🔄 Restarting AI Engine..."
    docker restart socialify-ai
    sleep 30
    check_health
fi
```

## 📊 Scaling & Load Balancing

### Horizontal Scaling

```bash
# Scale up replicas in Kubernetes
kubectl scale deployment socialify-ai-engine --replicas=5 -n socialify-ai

# Scale with Docker Compose
docker-compose -f docker-compose.prod.yml up -d --scale ai-engine=3
```

### Load Balancer Configuration (Nginx)

```nginx
# nginx/nginx.conf
upstream socialify_ai {
    least_conn;
    server ai-engine-1:8000 max_fails=3 fail_timeout=30s;
    server ai-engine-2:8000 max_fails=3 fail_timeout=30s;
    server ai-engine-3:8000 max_fails=3 fail_timeout=30s;
}

server {
    listen 80;
    server_name ai.socialify.com;

    # Rate limiting
    limit_req_zone $binary_remote_addr zone=api:10m rate=10r/s;
    limit_req zone=api burst=20 nodelay;

    location / {
        proxy_pass http://socialify_ai;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_connect_timeout 30s;
        proxy_send_timeout 30s;
        proxy_read_timeout 30s;
    }

    location /health {
        proxy_pass http://socialify_ai/health;
        access_log off;
    }
}
```

## 🛡️ Security & SSL

### SSL Certificate Setup

```bash
# Using Certbot for Let's Encrypt
sudo apt install certbot python3-certbot-nginx
sudo certbot --nginx -d ai.socialify.com

# Renew automatically
echo "0 12 * * * /usr/bin/certbot renew --quiet" | sudo crontab -
```

### Security Headers (Nginx)

```nginx
# Security headers
add_header X-Frame-Options DENY;
add_header X-Content-Type-Options nosniff;
add_header X-XSS-Protection "1; mode=block";
add_header Strict-Transport-Security "max-age=31536000; includeSubDomains";
add_header Content-Security-Policy "default-src 'self'";

# Hide server information
server_tokens off;
```

## 🔧 Configuration Management

### Environment-specific Configurations

```bash
# Production environment file
# .env.production
LOG_LEVEL=WARNING
MODEL_PATH=/app/models/bert-prioritization
CUDA_VISIBLE_DEVICES=0,1
MAX_SEQUENCE_LENGTH=256
BATCH_SIZE=64
WORKERS=1

# Staging environment file  
# .env.staging
LOG_LEVEL=INFO
MODEL_PATH=/app/models/bert-prioritization
CUDA_VISIBLE_DEVICES=0
MAX_SEQUENCE_LENGTH=128
BATCH_SIZE=32
WORKERS=1
```

### Configuration Validation

```bash
# validate-config.sh
#!/bin/bash

echo "🔍 Validating configuration..."

# Check required environment variables
required_vars=("LOG_LEVEL" "MODEL_PATH")
for var in "${required_vars[@]}"; do
    if [ -z "${!var}" ]; then
        echo "❌ Missing required environment variable: $var"
        exit 1
    fi
done

# Check GPU availability
if command -v nvidia-smi &> /dev/null; then
    echo "✅ NVIDIA GPU detected"
    nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
else
    echo "⚠️  No GPU detected, will run on CPU"
fi

# Check disk space
available_space=$(df /app --output=avail | tail -1)
if [ $available_space -lt 10485760 ]; then  # 10GB in KB
    echo "⚠️  Low disk space: ${available_space}KB available"
fi

echo "✅ Configuration validation complete"
```

## 📈 Performance Tuning

### GPU Memory Optimization

```bash
# Run with specific GPU memory limit
docker run -d \
  --name socialify-ai \
  --gpus '"device=0"' \
  --memory=8g \
  --shm-size=2g \
  -e CUDA_VISIBLE_DEVICES=0 \
  -e PYTORCH_CUDA_ALLOC_CONF=max_split_size_mb:512 \
  daoudielhassan/socialify-ai-engine:latest
```

### CPU-only Optimization

```bash
# Optimize for CPU-only deployment
docker run -d \
  --name socialify-ai-cpu \
  --cpus=8 \
  --memory=12g \
  -e OMP_NUM_THREADS=8 \
  -e MKL_NUM_THREADS=8 \
  daoudielhassan/socialify-ai-engine:latest
```

### Performance Monitoring

```bash
# Monitor container resources
docker stats socialify-ai

# Monitor GPU usage
watch -n 1 nvidia-smi

# Check API performance
curl -w "@curl-format.txt" -o /dev/null -s http://localhost:8000/predict \
  -H "Content-Type: application/json" \
  -d '{"message": "test performance"}'

# curl-format.txt content:
#      time_namelookup:  %{time_namelookup}\n
#         time_connect:  %{time_connect}\n
#      time_appconnect:  %{time_appconnect}\n
#     time_pretransfer:  %{time_pretransfer}\n
#        time_redirect:  %{time_redirect}\n
#   time_starttransfer:  %{time_starttransfer}\n
#                     ----------\n
#           time_total:  %{time_total}\n
```

## 🚨 Troubleshooting

### Common Issues

#### 1. Out of Memory (GPU)

```bash
# Check GPU memory usage
nvidia-smi

# Restart with lower batch size
docker run -e BATCH_SIZE=16 daoudielhassan/socialify-ai-engine:latest
```

#### 2. Model Loading Issues

```bash
# Check model files
docker exec socialify-ai ls -la /app/models/bert-prioritization/

# Run training to create model
docker run --gpus all -v $(pwd)/models:/app/models \
  daoudielhassan/socialify-ai-engine:v1.0-train
```

#### 3. Network Connectivity

```bash
# Test container networking
docker exec socialify-ai curl -f http://localhost:8000/health

# Check port binding
netstat -tlnp | grep 8000
```

#### 4. Performance Issues

```bash
# Check container logs
docker logs socialify-ai --tail 100

# Monitor resource usage
docker exec socialify-ai htop

# Check API response times
time curl -X POST http://localhost:8000/predict \
  -H "Content-Type: application/json" \
  -d '{"message": "test"}'
```

### Debugging Commands

```bash
# Get shell access
docker exec -it socialify-ai /bin/bash

# Check Python environment
docker exec socialify-ai python -c "import torch; print(f'PyTorch: {torch.__version__}'); print(f'CUDA: {torch.cuda.is_available()}')"

# View configuration
docker exec socialify-ai env | grep -E "(LOG_LEVEL|MODEL_PATH|CUDA)"

# Test GPU inside container
docker exec socialify-ai nvidia-smi

# Check disk usage
docker exec socialify-ai df -h
```

## 📞 Support & Maintenance

### Backup Strategy

```bash
# Backup models and data
docker run --rm -v socialify_models:/data -v $(pwd):/backup alpine \
  tar czf /backup/models-backup-$(date +%Y%m%d).tar.gz -C /data .

# Backup logs
docker run --rm -v socialify_logs:/data -v $(pwd):/backup alpine \
  tar czf /backup/logs-backup-$(date +%Y%m%d).tar.gz -C /data .
```

### Update Strategy

```bash
# Pull new version
docker pull daoudielhassan/socialify-ai-engine:latest

# Rolling update (zero downtime)
docker-compose -f docker-compose.prod.yml up -d --no-deps ai-engine

# Rollback if needed
docker-compose -f docker-compose.prod.yml up -d --no-deps \
  -e IMAGE_TAG=v1.0 ai-engine
```

### Monitoring Checklist

- [ ] Health endpoint responding (200 OK)
- [ ] GPU utilization < 90%
- [ ] Memory usage < 80%
- [ ] API response time < 500ms
- [ ] Error rate < 1%
- [ ] Disk space > 10GB available
- [ ] SSL certificate valid
- [ ] Backup completed successfully

---

## 🎯 Quick Start Commands Summary

```bash
# 1. Quick test deployment
docker run -d --name test-ai --gpus all -p 8000:8000 daoudielhassan/socialify-ai-engine:latest

# 2. Production deployment
docker-compose -f docker-compose.prod.yml up -d

# 3. Kubernetes deployment
kubectl apply -f k8s/

# 4. Health check
curl http://localhost:8000/health

# 5. Test prediction
curl -X POST http://localhost:8000/predict -H "Content-Type: application/json" -d '{"message": "urgent meeting tomorrow"}'
```

**🚀 Your Socialify AI Engine is now ready for production!**

For additional support, check the logs or open an issue in the repository.
