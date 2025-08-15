#!/bin/bash
# 🚀 Quick Deploy Script for Socialify AI Engine
# Usage: ./deploy.sh [environment] [mode]
# Examples:
#   ./deploy.sh production serving
#   ./deploy.sh staging training
#   ./deploy.sh local serving

set -e

# Configuration
DOCKER_USERNAME="daoudielhassan"
IMAGE_NAME="socialify-ai-engine"
TAG="latest"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Functions
log_info() { echo -e "${BLUE}ℹ️  $1${NC}"; }
log_success() { echo -e "${GREEN}✅ $1${NC}"; }
log_warning() { echo -e "${YELLOW}⚠️  $1${NC}"; }
log_error() { echo -e "${RED}❌ $1${NC}"; }

# Parse arguments
ENVIRONMENT=${1:-local}
MODE=${2:-serving}

log_info "Deploying Socialify AI Engine"
log_info "Environment: $ENVIRONMENT"
log_info "Mode: $MODE"

# Validate environment
case $ENVIRONMENT in
    local|staging|production)
        log_success "Valid environment: $ENVIRONMENT"
        ;;
    *)
        log_error "Invalid environment. Use: local, staging, or production"
        exit 1
        ;;
esac

# Validate mode
case $MODE in
    serving|training)
        log_success "Valid mode: $MODE"
        ;;
    *)
        log_error "Invalid mode. Use: serving or training"
        exit 1
        ;;
esac

# Set image tag based on mode
if [ "$MODE" = "training" ]; then
    IMAGE_TAG="$TAG-train"
else
    IMAGE_TAG="$TAG"
fi

FULL_IMAGE="$DOCKER_USERNAME/$IMAGE_NAME:$IMAGE_TAG"

# Environment-specific configurations
case $ENVIRONMENT in
    local)
        CONTAINER_NAME="socialify-ai-local"
        PORT="8000"
        MEMORY="4g"
        CPUS="2"
        LOG_LEVEL="DEBUG"
        RESTART_POLICY="no"
        ;;
    staging)
        CONTAINER_NAME="socialify-ai-staging"
        PORT="8001"
        MEMORY="6g"
        CPUS="4"
        LOG_LEVEL="INFO"
        RESTART_POLICY="unless-stopped"
        ;;
    production)
        CONTAINER_NAME="socialify-ai-prod"
        PORT="8000"
        MEMORY="8g"
        CPUS="8"
        LOG_LEVEL="WARNING"
        RESTART_POLICY="unless-stopped"
        ;;
esac

# Pre-flight checks
log_info "Running pre-flight checks..."

# Check Docker
if ! command -v docker &> /dev/null; then
    log_error "Docker is not installed"
    exit 1
fi

# Check if Docker is running
if ! docker info &> /dev/null; then
    log_error "Docker is not running"
    exit 1
fi

# Check GPU availability
if command -v nvidia-smi &> /dev/null; then
    GPU_AVAILABLE=true
    log_success "NVIDIA GPU detected"
    nvidia-smi --query-gpu=name --format=csv,noheader | head -1
else
    GPU_AVAILABLE=false
    log_warning "No GPU detected, will run on CPU"
fi

# Stop existing container if running
if docker ps -q -f name=$CONTAINER_NAME | grep -q .; then
    log_info "Stopping existing container: $CONTAINER_NAME"
    docker stop $CONTAINER_NAME
    docker rm $CONTAINER_NAME
fi

# Pull latest image
log_info "Pulling image: $FULL_IMAGE"
docker pull $FULL_IMAGE

# Prepare Docker run command
DOCKER_CMD="docker run -d"
DOCKER_CMD="$DOCKER_CMD --name $CONTAINER_NAME"
DOCKER_CMD="$DOCKER_CMD --restart $RESTART_POLICY"
DOCKER_CMD="$DOCKER_CMD --memory=$MEMORY"
DOCKER_CMD="$DOCKER_CMD --cpus=$CPUS"

# Add GPU support if available
if [ "$GPU_AVAILABLE" = true ]; then
    DOCKER_CMD="$DOCKER_CMD --gpus all"
    DOCKER_CMD="$DOCKER_CMD -e CUDA_VISIBLE_DEVICES=0"
fi

# Add port mapping for serving mode
if [ "$MODE" = "serving" ]; then
    DOCKER_CMD="$DOCKER_CMD -p $PORT:8000"
fi

# Add environment variables
DOCKER_CMD="$DOCKER_CMD -e LOG_LEVEL=$LOG_LEVEL"
DOCKER_CMD="$DOCKER_CMD -e MODE=$MODE"

# Add volumes for persistence in production
if [ "$ENVIRONMENT" = "production" ]; then
    # Create volumes if they don't exist
    docker volume create socialify-logs-prod 2>/dev/null || true
    docker volume create socialify-models-prod 2>/dev/null || true
    docker volume create socialify-data-prod 2>/dev/null || true
    
    DOCKER_CMD="$DOCKER_CMD -v socialify-logs-prod:/app/logs"
    DOCKER_CMD="$DOCKER_CMD -v socialify-models-prod:/app/models"
    DOCKER_CMD="$DOCKER_CMD -v socialify-data-prod:/app/data/processed"
fi

# Add image
DOCKER_CMD="$DOCKER_CMD $FULL_IMAGE"

# Deploy container
log_info "Starting container with command:"
echo "$DOCKER_CMD"
eval $DOCKER_CMD

# Wait for container to start
sleep 5

# Check if container is running
if docker ps -q -f name=$CONTAINER_NAME | grep -q .; then
    log_success "Container started successfully: $CONTAINER_NAME"
    
    # Show container info
    log_info "Container details:"
    docker ps --filter name=$CONTAINER_NAME --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
    
    # Health check for serving mode
    if [ "$MODE" = "serving" ]; then
        log_info "Waiting for service to be ready..."
        sleep 10
        
        # Test health endpoint
        if curl -f -s "http://localhost:$PORT/health" > /dev/null; then
            log_success "Service is healthy and ready!"
            log_info "API available at: http://localhost:$PORT"
            log_info "Health check: http://localhost:$PORT/health"
            log_info "GPU status: http://localhost:$PORT/gpu-status"
            
            # Quick API test
            log_info "Testing API..."
            response=$(curl -s -X POST "http://localhost:$PORT/predict" \
                -H "Content-Type: application/json" \
                -d '{"message": "urgent meeting tomorrow"}' | jq -r '.priority' 2>/dev/null || echo "error")
            
            if [ "$response" != "error" ] && [ "$response" != "null" ]; then
                log_success "API test successful! Predicted priority: $response"
            else
                log_warning "API test failed, but service is running"
            fi
        else
            log_warning "Service is running but health check failed"
            log_info "Check logs: docker logs $CONTAINER_NAME"
        fi
    else
        log_info "Training mode - check logs for progress:"
        log_info "docker logs -f $CONTAINER_NAME"
    fi
    
    # Show useful commands
    echo
    log_info "Useful commands:"
    echo "  📋 View logs:     docker logs -f $CONTAINER_NAME"
    echo "  🔧 Shell access:  docker exec -it $CONTAINER_NAME /bin/bash"
    echo "  📊 Stats:         docker stats $CONTAINER_NAME"
    echo "  🛑 Stop:          docker stop $CONTAINER_NAME"
    echo "  🗑️  Remove:        docker rm $CONTAINER_NAME"
    
    if [ "$MODE" = "serving" ]; then
        echo "  🧪 Test API:      curl -X POST http://localhost:$PORT/predict -H 'Content-Type: application/json' -d '{\"message\": \"test\"}'"
    fi
    
else
    log_error "Failed to start container"
    log_info "Check logs: docker logs $CONTAINER_NAME"
    exit 1
fi

log_success "🎉 Deployment completed successfully!"
