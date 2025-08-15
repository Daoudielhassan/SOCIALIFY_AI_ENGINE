#!/usr/bin/env python3
"""
Startup script with automatic environment detection
"""

import os
import sys
import subprocess
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def check_gpu_availability():
    """Check if GPU is available"""
    try:
        import torch
        if torch.cuda.is_available():
            gpu_count = torch.cuda.device_count()
            gpu_name = torch.cuda.get_device_name(0)
            logger.info(f"🚀 GPU detected: {gpu_name} (Count: {gpu_count})")
            return True
        else:
            logger.warning("⚠️  CUDA not available")
            return False
    except ImportError:
        logger.warning("⚠️  PyTorch not available")
        return False

def check_groq_config():
    """Check if GROQ API is configured"""
    groq_key = os.getenv("GROQ_API_KEY")
    if groq_key:
        logger.info("✅ GROQ API key found")
        return True
    else:
        logger.warning("⚠️  GROQ_API_KEY not found in environment")
        return False

def check_dependencies():
    """Check if required dependencies are installed"""
    try:
        import fastapi
        import uvicorn
        logger.info("✅ Core dependencies available")
        return True
    except ImportError as e:
        logger.error(f"❌ Missing dependencies: {e}")
        return False

def main():
    """Main startup logic"""
    
    logger.info("🚀 Starting Socialify AI Engine...")
    logger.info("=" * 50)
    
    # Check dependencies
    if not check_dependencies():
        logger.error("❌ Please install dependencies: pip install -r requirements.txt")
        sys.exit(1)
    
    # Check available inference methods
    gpu_available = check_gpu_availability()
    groq_available = check_groq_config()
    
    if not gpu_available and not groq_available:
        logger.error("❌ No inference method available!")
        logger.error("   Please either:")
        logger.error("   1. Install CUDA and PyTorch for GPU support, OR")
        logger.error("   2. Set GROQ_API_KEY environment variable")
        sys.exit(1)
    
    # Determine deployment mode
    if gpu_available:
        logger.info("🎯 Deployment Mode: GPU (Fine-tuned model)")
        if groq_available:
            logger.info("🔄 GROQ fallback available")
    else:
        logger.info("☁️  Deployment Mode: Cloud (GROQ API)")
    
    # Set environment variables
    os.environ.setdefault("HOST", "0.0.0.0")
    os.environ.setdefault("PORT", "8080")
    os.environ.setdefault("LOG_LEVEL", "INFO")
    
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", 8080))
    
    logger.info(f"🌐 Starting server on http://{host}:{port}")
    logger.info("=" * 50)
    
    # Start the server
    try:
        import uvicorn
        uvicorn.run(
            "api.main:app",
            host=host,
            port=port,
            log_level=os.getenv("LOG_LEVEL", "info").lower(),
            reload=os.getenv("RELOAD", "false").lower() == "true"
        )
    except KeyboardInterrupt:
        logger.info("🛑 Server stopped by user")
    except Exception as e:
        logger.error(f"❌ Server error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
