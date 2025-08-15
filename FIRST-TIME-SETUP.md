# 🚀 First-Time Setup Guide - Socialify AI Engine

## After `docker pull daoudielhassan/socialify-ai-engine:latest`

### Step 1: Environment Configuration 📝

1. **Create your environment file:**
   ```bash
   # Copy the example environment file
   cp .env.example .env
   
   # Edit with your preferred settings
   nano .env  # or use your preferred editor
   ```

2. **Key settings to configure in `.env`:**
   ```bash
   # Logging
   LOG_LEVEL=INFO  # Change to DEBUG for detailed logs

   # GPU Configuration
   CUDA_VISIBLE_DEVICES=0  # Set to your GPU ID (0 for first GPU)

   # Performance Settings
   BATCH_SIZE=32           # Adjust based on your GPU memory
   MAX_SEQUENCE_LENGTH=256 # Adjust based on your text length needs
   ```

### Step 2: Quick Test Run 🧪

**Option A: Simple Docker Run (Recommended for testing)**
```bash
docker run -d \
  --name socialify-ai-test \
  --gpus all \
  -p 8000:8000 \
  -e LOG_LEVEL=INFO \
  daoudielhassan/socialify-ai-engine:latest
```

**Option B: With Volume Mounts (Recommended for production)**
```bash
docker run -d \
  --name socialify-ai-production \
  --gpus all \
  -p 8000:8000 \
  --env-file .env \
  -v $(pwd)/logs:/app/logs \
  -v $(pwd)/models:/app/models \
  -v $(pwd)/data:/app/data \
  daoudielhassan/socialify-ai-engine:latest
```

### Step 3: Verify Installation ✅

1. **Check container status:**
   ```bash
   docker ps
   ```

2. **Check logs:**
   ```bash
   docker logs socialify-ai-test  # or socialify-ai-production
   ```

3. **Test the API:**
   ```bash
   # Health check
   curl http://localhost:8000/health
   
   # API documentation
   curl http://localhost:8000/docs  # Open in browser
   ```

4. **Test priority prediction:**
   ```bash
   curl -X POST http://localhost:8000/predict \
     -H "Content-Type: application/json" \
     -d '{
       "text": "Urgent: Server is down, need immediate assistance!",
       "sender": "admin@company.com"
     }'
   ```

### Step 4: Production Deployment 🏭

For production, use Docker Compose:

```bash
# Start production services
docker-compose -f docker-compose.prod.yml up -d

# Check status
docker-compose -f docker-compose.prod.yml ps

# View logs
docker-compose -f docker-compose.prod.yml logs -f socialify-ai
```

### Step 5: Model Management 🤖

1. **Check if model needs downloading:**
   ```bash
   docker exec -it socialify-ai-production ls -la /app/models/bert-prioritization/
   ```

2. **If model directory is empty, the container will auto-download on first prediction**

3. **For faster startup, pre-download models:**
   ```bash
   # Run a test prediction to trigger model download
   curl -X POST http://localhost:8000/predict \
     -H "Content-Type: application/json" \
     -d '{"text": "test message", "sender": "test@example.com"}'
   ```

### Step 6: Monitoring & Maintenance 📊

1. **Monitor container resources:**
   ```bash
   docker stats socialify-ai-production
   ```

2. **Check GPU usage (if nvidia-smi available):**
   ```bash
   nvidia-smi
   ```

3. **View application logs:**
   ```bash
   docker logs -f socialify-ai-production
   ```

4. **Update the container:**
   ```bash
   # Pull latest version
   docker pull daoudielhassan/socialify-ai-engine:latest
   
   # Restart with new image
   docker-compose -f docker-compose.prod.yml up -d --force-recreate
   ```

### Troubleshooting 🔧

**Common Issues:**

1. **Container exits immediately:**
   ```bash
   # Check logs for errors
   docker logs socialify-ai-production
   
   # Check if GPU is available
   docker run --rm --gpus all nvidia/cuda:11.8-base-ubuntu22.04 nvidia-smi
   ```

2. **Port already in use:**
   ```bash
   # Change port in docker run command
   -p 8001:8000  # Use port 8001 instead
   ```

3. **GPU not detected:**
   ```bash
   # Install NVIDIA Container Toolkit
   # Check Docker GPU support: docker run --rm --gpus all nvidia/cuda:11.8-base-ubuntu22.04 nvidia-smi
   ```

4. **Model loading issues:**
   ```bash
   # Check model directory permissions
   docker exec -it socialify-ai-production ls -la /app/models/
   
   # Clear model cache and restart
   docker exec -it socialify-ai-production rm -rf /app/models/cache/*
   docker restart socialify-ai-production
   ```

### API Endpoints 🌐

Once running, access these endpoints:

- **Health Check:** `GET http://localhost:8000/health`
- **API Documentation:** `GET http://localhost:8000/docs`
- **Priority Prediction:** `POST http://localhost:8000/predict`
- **Feedback:** `POST http://localhost:8000/feedback`
- **Metrics:** `GET http://localhost:8000/metrics`

### Next Steps 🎯

1. **Integrate with your application** using the API endpoints
2. **Set up monitoring** with the `/metrics` endpoint
3. **Configure feedback collection** to improve model performance
4. **Schedule model retraining** using the training mode
5. **Set up log rotation** for long-term operation

### Quick Commands Reference 📋

```bash
# Start production
docker-compose -f docker-compose.prod.yml up -d

# Stop services
docker-compose -f docker-compose.prod.yml down

# View logs
docker-compose -f docker-compose.prod.yml logs -f

# Update and restart
docker pull daoudielhassan/socialify-ai-engine:latest
docker-compose -f docker-compose.prod.yml up -d --force-recreate

# Test API
curl http://localhost:8000/health
curl http://localhost:8000/docs

# Check container status
docker ps
docker stats
```

---

🎉 **You're all set!** The Socialify AI Engine should now be running and ready to handle priority predictions.

For detailed configuration options, see the full documentation in `README.md` and `DEPLOYMENT.md`.
