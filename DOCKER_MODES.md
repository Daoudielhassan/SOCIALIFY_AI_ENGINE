# 🚀 Docker Container Modes Guide

Your Socialify AI Engine Docker container supports multiple modes of operation. Here's how to use them:

## 📋 Available Modes

### 1. **SERVE Mode** (Default)
- **Purpose**: Run the FastAPI server for inference/prediction
- **Default**: Yes (if no MODE is specified)
- **Port**: 8000
- **Use Case**: Production API serving, making predictions

### 2. **TRAIN Mode**
- **Purpose**: Train/retrain the AI model
- **Default**: No
- **Use Case**: Model training, updating with new data

---

## 🛠️ How to Run Different Modes

### **SERVE Mode (API Server)**

```bash
# Option 1: Default mode (serve)
docker run -d -p 8000:8000 --name socialify-api daoudielhassan/socialify-ai-engine:latest

# Option 2: Explicitly specify serve mode
docker run -d -p 8000:8000 --name socialify-api -e MODE=serve daoudielhassan/socialify-ai-engine:latest

# Option 3: With GPU support
docker run -d -p 8000:8000 --gpus all --name socialify-api daoudielhassan/socialify-ai-engine:latest
```

**What happens:**
- FastAPI server starts on port 8000
- API endpoints become available at `http://localhost:8000`
- Swagger docs at `http://localhost:8000/docs`

### **TRAIN Mode (Model Training)**

```bash
# Basic training mode
docker run --name socialify-training -e MODE=train daoudielhassan/socialify-ai-engine:latest

# Training with GPU support (recommended)
docker run --gpus all --name socialify-training -e MODE=train daoudielhassan/socialify-ai-engine:latest

# Training with custom data volume mounted
docker run --gpus all -v /path/to/your/data:/app/data --name socialify-training -e MODE=train daoudielhassan/socialify-ai-engine:latest
```

**What happens:**
- Model training script starts
- Uses data from `/app/data` directory
- Saves trained model to `/app/models/bert-prioritization`

---

## 🔄 Switching Between Modes

### Method 1: Stop and Restart
```bash
# Stop current container
docker stop socialify-api

# Start in different mode
docker run -d -p 8000:8000 --gpus all -e MODE=serve --name socialify-api-new daoudielhassan/socialify-ai-engine:latest
```

### Method 2: Docker Compose (Recommended)
Create a `docker-compose.yml` file:

```yaml
version: '3.8'
services:
  socialify-api:
    image: daoudielhassan/socialify-ai-engine:latest
    ports:
      - "8000:8000"
    environment:
      - MODE=serve  # Change this to 'train' when needed
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: all
              capabilities: [gpu]
```

Then use:
```bash
# Start in serve mode
docker-compose up -d

# For training, edit docker-compose.yml (change MODE to 'train') then:
docker-compose down && docker-compose up -d
```

---

## 🎯 Quick Commands for First-Time Users

### 1. **First Time Setup - API Server**
```bash
# Pull the image
docker pull daoudielhassan/socialify-ai-engine:latest

# Run API server (default mode)
docker run -d -p 8000:8000 --name socialify-api daoudielhassan/socialify-ai-engine:latest

# Check if it's running
docker logs socialify-api

# Test the API
curl http://localhost:8000/health
```

### 2. **First Time Setup - With GPU Support**
```bash
# Pull the image
docker pull daoudielhassan/socialify-ai-engine:latest

# Run with GPU support
docker run -d -p 8000:8000 --gpus all --name socialify-api daoudielhassan/socialify-ai-engine:latest

# Check GPU usage
docker exec socialify-api nvidia-smi
```

### 3. **Training Your Model**
```bash
# Pull the image
docker pull daoudielhassan/socialify-ai-engine:latest

# Run training mode
docker run --gpus all --name socialify-training -e MODE=train daoudielhassan/socialify-ai-engine:latest

# Monitor training logs
docker logs -f socialify-training
```

---

## 🔍 Monitoring and Debugging

### Check Container Status
```bash
# See running containers
docker ps

# Check container logs
docker logs socialify-api

# Execute commands inside container
docker exec -it socialify-api bash
```

### Health Checks
```bash
# API health endpoint
curl http://localhost:8000/health

# Container resource usage
docker stats socialify-api

# GPU usage (if GPU-enabled)
docker exec socialify-api nvidia-smi
```

---

## 🚨 Troubleshooting

### Container Won't Start
1. Check logs: `docker logs socialify-api`
2. Verify image: `docker images | grep socialify`
3. Check ports: `netstat -tlnp | grep 8000`

### Training Mode Issues
1. **"No such file or directory" error for train.py**: 
   - This means you're using an old image that excluded training files
   - Solution: Rebuild the image or pull the latest version
   ```bash
   docker pull daoudielhassan/socialify-ai-engine:latest
   # OR rebuild locally:
   docker build -t daoudielhassan/socialify-ai-engine:latest .
   ```
2. Check GPU availability: `docker run --gpus all --rm nvidia/cuda:11.0-base nvidia-smi`
3. Monitor training: `docker logs -f socialify-training`
4. Check data directory: `docker exec socialify-training ls -la /app/data`

### API Mode Issues
1. Test health endpoint: `curl http://localhost:8000/health`
2. Check API docs: Open `http://localhost:8000/docs`
3. Verify model loading: Check logs for model initialization

---

## 📚 Next Steps

1. **For API Users**: Visit `http://localhost:8000/docs` to explore endpoints
2. **For Trainers**: Mount your data directory and run training mode
3. **For Developers**: Use `docker exec -it socialify-api bash` to explore inside

## 🎛️ Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `MODE` | `serve` | Container mode: `serve` or `train` |
| `CUDA_VISIBLE_DEVICES` | `all` | GPU devices to use |
| `PORT` | `8000` | FastAPI server port (serve mode only) |

---

**💡 Pro Tip**: Use Docker Compose for easier mode switching and environment management!
