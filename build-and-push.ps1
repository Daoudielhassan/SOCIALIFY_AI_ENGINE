# Docker Build & Push Script for Socialify AI Engine
# Builds both training and serving images and pushes to Docker Hub

# Configuration - Edit this section
$DOCKER_USERNAME = "daoudielhassan"
$IMAGE_NAME = "socialify-ai-engine"
$TAG = "v1.0"
$BUILD_DATE = Get-Date -Format "yyyy-MM-dd"

# Colors for output
function Write-Info { param($Message) Write-Host "INFO: $Message" -ForegroundColor Blue }
function Write-Success { param($Message) Write-Host "SUCCESS: $Message" -ForegroundColor Green }
function Write-Error { param($Message) Write-Host "ERROR: $Message" -ForegroundColor Red }
function Write-Warning { param($Message) Write-Host "WARNING: $Message" -ForegroundColor Yellow }

Write-Host "Building Socialify AI Engine for Docker Hub" -ForegroundColor Cyan
Write-Host "=============================================" -ForegroundColor Cyan

# Pre-flight checks
Write-Info "Running pre-flight checks..."

# Check if Docker is running
try {
    docker version | Out-Null
    Write-Success "Docker is running"
} catch {
    Write-Error "Docker is not running. Please start Docker Desktop and try again."
    exit 1
}

# Check if Dockerfile exists
if (-not (Test-Path "Dockerfile")) {
    Write-Error "Dockerfile not found in current directory"
    exit 1
}

# Check if requirements.txt exists
if (-not (Test-Path "requirements.txt")) {
    Write-Error "requirements.txt not found in current directory"
    exit 1
}

$SERVING_IMAGE = "$DOCKER_USERNAME/$IMAGE_NAME`:$TAG"
$TRAINING_IMAGE = "$DOCKER_USERNAME/$IMAGE_NAME`:$TAG-train"
$LATEST_IMAGE = "$DOCKER_USERNAME/$IMAGE_NAME`:latest"

Write-Info "Building images:"
Write-Host "  Serving:  $SERVING_IMAGE" -ForegroundColor Green
Write-Host "  Training: $TRAINING_IMAGE" -ForegroundColor Green
Write-Host "  Latest:   $LATEST_IMAGE" -ForegroundColor Green
Write-Host

# Step 1: Build serving image (default)
Write-Info "Step 1: Building serving image..."
try {
    docker build -t $SERVING_IMAGE --build-arg MODE=serve --label "build-date=$BUILD_DATE" --label "version=$TAG" .
    Write-Success "Serving image built successfully!"
} catch {
    Write-Error "Failed to build serving image. Check logs above."
    exit 1
}

# Step 2: Build training image
Write-Info "Step 2: Building training image..."
try {
    docker build -t $TRAINING_IMAGE --build-arg MODE=train --label "build-date=$BUILD_DATE" --label "version=$TAG" .
    Write-Success "Training image built successfully!"
} catch {
    Write-Error "Failed to build training image. Check logs above."
    exit 1
}

# Step 3: Tag serving image as latest
Write-Info "Step 3: Tagging serving image as latest..."
docker tag $SERVING_IMAGE $LATEST_IMAGE

# Step 4: Login to Docker Hub
Write-Info "Step 4: Logging into Docker Hub..."
Write-Warning "Please enter your Docker Hub credentials when prompted"
try {
    docker login
    Write-Success "Logged in successfully!"
} catch {
    Write-Error "Failed to login to Docker Hub"
    exit 1
}

# Step 5: Push all images
Write-Info "Step 5: Pushing images to Docker Hub..."
try {
    Write-Info "Pushing serving image..."
    docker push $SERVING_IMAGE
    
    Write-Info "Pushing training image..."
    docker push $TRAINING_IMAGE
    
    Write-Info "Pushing latest tag..."
    docker push $LATEST_IMAGE
    
    Write-Success "All images pushed successfully!"
} catch {
    Write-Error "Failed to push images"
    exit 1
}

# Success!
Write-Host
Write-Success "Build and deployment completed successfully!"
Write-Host
Write-Info "Images available on Docker Hub:"
Write-Host "  Serving:  $SERVING_IMAGE" -ForegroundColor Green
Write-Host "  Training: $TRAINING_IMAGE" -ForegroundColor Green  
Write-Host "  Latest:   $LATEST_IMAGE" -ForegroundColor Green
Write-Host
Write-Info "Quick deployment commands:"
Write-Host "  # Pull latest serving image" -ForegroundColor Cyan
Write-Host "  docker pull $LATEST_IMAGE" -ForegroundColor Yellow
Write-Host
Write-Host "  # Run with GPU support" -ForegroundColor Cyan
Write-Host "  docker run --gpus all -p 8000:8000 --name socialify-ai $LATEST_IMAGE" -ForegroundColor Yellow
Write-Host
Write-Host "  # Run for training (with volume mount)" -ForegroundColor Cyan
Write-Host "  docker run --gpus all -v `$(pwd)/models:/app/models $TRAINING_IMAGE" -ForegroundColor Yellow
Write-Host
Write-Info "Next steps: Check DEPLOYMENT.md for production deployment guide"
Write-Host
