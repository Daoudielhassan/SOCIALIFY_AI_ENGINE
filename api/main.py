import os
import logging
import json
import uuid
from datetime import datetime
from pathlib import Path
from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel
from typing import Literal, Optional
from contextlib import asynccontextmanager

# Import torch and transformers with error handling
try:
    import torch
    TORCH_AVAILABLE = True
except ImportError:
    print("⚠️  Warning: PyTorch not available, GPU features disabled")
    TORCH_AVAILABLE = False

try:
    from transformers import pipeline, AutoTokenizer, AutoModelForSequenceClassification
    TRANSFORMERS_AVAILABLE = True
except ImportError:
    print("⚠️  Warning: Transformers not available, using fallback classification")
    TRANSFORMERS_AVAILABLE = False

# Import GROQ API client for fallback
try:
    from groq import Groq
    GROQ_AVAILABLE = True
except ImportError:
    print("⚠️  Warning: GROQ API client not available")
    GROQ_AVAILABLE = False

# Configure logging
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO").upper())
logger = logging.getLogger(__name__)

# GROQ Configuration
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
groq_client = None

def setup_groq():
    """Setup GROQ API client"""
    global groq_client
    if not GROQ_AVAILABLE:
        logger.warning("⚠️  GROQ API client not available")
        return False
        
    if not GROQ_API_KEY:
        logger.warning("⚠️  GROQ_API_KEY not found in environment variables")
        return False
        
    try:
        groq_client = Groq(api_key=GROQ_API_KEY)
        logger.info("✅ GROQ API client initialized successfully")
        return True
    except Exception as e:
        logger.error(f"❌ Failed to initialize GROQ client: {e}")
        return False

async def predict_with_groq(text: str) -> dict:
    """Use GROQ API to predict priority when GPU is not available"""
    if not groq_client:
        raise Exception("GROQ client not initialized")
    
    try:
        # Create a prompt for priority classification
        prompt = f"""
You are a message priority classifier. Analyze the following message and classify its priority level.

Message: {text}

Return ONLY a JSON object with this exact format:
{{"priority": "low", "confidence": 0.75}}

Priority levels:
- "high": Urgent matters, deadlines, emergencies, important business
- "medium": Important but not urgent, scheduled items
- "low": General information, casual conversations

Confidence should be between 0.1 and 1.0.

JSON Response:"""

        completion = groq_client.chat.completions.create(
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            model="llama3-8b-8192",  # Updated to current GROQ model
            temperature=0.1,  # Low temperature for consistent classification
            max_tokens=100
        )
        
        response_text = completion.choices[0].message.content.strip()
        
        # Parse the JSON response
        try:
            # Try to extract JSON from the response
            response_text = response_text.strip()
            
            # Find JSON in the response (look for the first complete JSON object)
            import re
            json_match = re.search(r'\{[^}]*"priority"[^}]*\}', response_text)
            if json_match:
                json_str = json_match.group()
                result = json.loads(json_str)
            else:
                # Fallback: try to parse the entire response
                result = json.loads(response_text)
                
            priority = result.get("priority", "medium").lower()
            confidence = float(result.get("confidence", 0.5))
            
            # Validate priority value
            if priority not in ["low", "medium", "high"]:
                priority = "medium"
                
            # Validate confidence value
            if not (0 <= confidence <= 1):
                confidence = 0.5
                
            return {
                "label": priority,
                "score": confidence
            }
            
        except (json.JSONDecodeError, ValueError) as e:
            logger.warning(f"Failed to parse GROQ response as JSON: {response_text}")
            # Enhanced fallback: try to extract priority and confidence from text
            response_lower = response_text.lower()
            
            # Extract priority
            if any(word in response_lower for word in ["urgent", "high", "critical", "emergency"]):
                priority = "high"
            elif any(word in response_lower for word in ["medium", "moderate", "important"]):
                priority = "medium"
            else:
                priority = "low"
            
            # Try to extract confidence score
            import re
            conf_match = re.search(r'confidence["\s:]*(\d+\.?\d*)', response_lower)
            if conf_match:
                confidence = min(float(conf_match.group(1)), 1.0)
                if confidence > 1:  # Handle percentages
                    confidence = confidence / 100
            else:
                confidence = 0.6  # Default confidence
                
            return {
                "label": priority,
                "score": confidence
            }
            
    except Exception as e:
        logger.error(f"Error with GROQ API: {e}")
        raise Exception(f"GROQ API error: {e}")

# GPU Configuration
def setup_gpu():
    """Setup GPU configuration and logging"""
    if not TORCH_AVAILABLE:
        logger.warning("⚠️  PyTorch not available, using CPU")
        return -1
        
    if torch.cuda.is_available():
        gpu_count = torch.cuda.device_count()
        current_device = torch.cuda.current_device()
        gpu_name = torch.cuda.get_device_name(current_device)
        gpu_memory = torch.cuda.get_device_properties(current_device).total_memory / 1024**3
        
        logger.info(f"🚀 GPU Setup:")
        logger.info(f"   - Available GPUs: {gpu_count}")
        logger.info(f"   - Current GPU: {current_device} ({gpu_name})")
        logger.info(f"   - GPU Memory: {gpu_memory:.2f} GB")
        logger.info(f"   - CUDA Version: {torch.version.cuda}")
        logger.info(f"   - PyTorch Version: {torch.__version__}")
        
        # Set optimal settings for inference
        torch.backends.cudnn.benchmark = True
        torch.backends.cudnn.deterministic = False
        
        return current_device
    else:
        logger.warning("⚠️  CUDA not available, using CPU")
        return -1

# Initialize GPU and GROQ
device = setup_gpu() if TORCH_AVAILABLE else -1
groq_available = setup_groq()

class PredictionRequest(BaseModel):
    text: str = None
    message: str = None  # Alternative field for backend compatibility
    
    def get_text(self):
        """Get the text content, supporting both 'text' and 'message' fields"""
        return self.text or self.message

class PredictionResponse(BaseModel):
    # Original format
    label: Literal["low", "medium", "high"]
    score: float
    # Backend-compatible format
    priority: Literal["low", "medium", "high"] = None
    confidence: float = None
    context: str = "general"

class LogEntry(BaseModel):
    message_id: str
    timestamp: str
    message: str
    priority: str
    context: str
    confidence: float
    model_version: str

class FeedbackRequest(BaseModel):
    message_id: str
    feedback_priority: Optional[str] = None
    feedback_context: Optional[str] = None

class ContextClassifier:
    """Simple context classifier based on keywords"""
    
    def __init__(self):
        self.context_keywords = {
            "work": ["meeting", "project", "deadline", "task", "work", "office", "business", "client", "report"],
            "personal": ["family", "friend", "birthday", "vacation", "personal", "home", "weekend"],
            "finance": ["payment", "invoice", "bank", "money", "budget", "financial", "credit", "loan"],
            "shopping": ["order", "delivery", "purchase", "buy", "sale", "discount", "product", "shipping"],
            "health": ["doctor", "appointment", "health", "medical", "hospital", "medication", "insurance"],
            "travel": ["flight", "hotel", "booking", "trip", "travel", "vacation", "reservation"],
            "education": ["course", "class", "study", "exam", "university", "school", "learning"],
            "social": ["event", "party", "gathering", "social", "community", "club", "group"]
        }
    
    def classify_context(self, text: str) -> str:
        """Classify text into context categories"""
        text_lower = text.lower()
        context_scores = {}
        
        for context, keywords in self.context_keywords.items():
            score = sum(1 for keyword in keywords if keyword in text_lower)
            if score > 0:
                context_scores[context] = score
        
        if context_scores:
            return max(context_scores, key=context_scores.get)
        return "general"

# Initialize context classifier
context_classifier = ContextClassifier()

# Logging setup
LOG_FILE = Path("data/processed/predictions_log.jsonl")

def log_prediction(message: str, priority: str, context: str, confidence: float, message_id: str = None):
    """Log prediction to JSONL file for monitoring and feedback"""
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    
    entry = {
        "message_id": message_id or str(uuid.uuid4()),
        "timestamp": datetime.utcnow().isoformat(),
        "message": message,
        "priority": priority,
        "context": context,
        "confidence": confidence,
        "model_version": CURRENT_MODEL_VERSION,
        "feedback_priority": None,
        "feedback_context": None,
        "used_for_retrain": False
    }
    
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")

# --- FastAPI App Initialization ---
app = FastAPI(
    title="Socialtify Prioritization API",
    description="API for classifying email messages into priority categories (low, medium, high).",
    version="1.0.0"
)

# --- Global Classifier and Labels ---
classifier_pipeline = None
PRIORITY_LABELS = {
    0: "low",
    1: "medium",
    2: "high"
}
CURRENT_MODEL_VERSION = "bert-prioritization-v1.0"
USE_GROQ_FALLBACK = False  # Flag to indicate if we're using GROQ as fallback



@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("🚀 Starting up Socialify AI Engine...")

    # --- Model Loading with GPU Support ---
    global classifier_pipeline, USE_GROQ_FALLBACK, CURRENT_MODEL_VERSION
    
    model_path = os.getenv("MODEL_PATH", "models/bert-prioritization")
    
    # Check if GPU is available and model loading is possible
    gpu_available = device >= 0
    model_loading_possible = TORCH_AVAILABLE and TRANSFORMERS_AVAILABLE
    
    if not gpu_available or not model_loading_possible:
        logger.warning("⚠️  GPU not available or ML libraries missing")
        
        # Try to use GROQ as fallback
        if groq_available:
            logger.info("🤖 Using GROQ API as fallback for priority prediction")
            USE_GROQ_FALLBACK = True
            CURRENT_MODEL_VERSION = "groq-llama3-fallback-v1.0"
            
            # Test GROQ API connection
            try:
                test_result = await predict_with_groq("This is a test message")
                logger.info(f"🧪 GROQ API test result: {test_result}")
                logger.info("✅ GROQ API ready for inference!")
            except Exception as e:
                logger.error(f"❌ GROQ API test failed: {e}")
                raise Exception("Failed to initialize GROQ API fallback")
        else:
            logger.critical("❌ No GPU available and GROQ API not configured. Cannot proceed.")
            raise Exception("No inference method available")
    else:
        # Load the fine-tuned model on GPU
        try:
            logger.info("🤖 Loading AI model on GPU...")
            
            # Check if custom model exists, otherwise use fallback
            if os.path.exists(model_path):
                logger.info(f"📁 Loading custom model from: {model_path}")
                tokenizer = AutoTokenizer.from_pretrained(model_path)
                model = AutoModelForSequenceClassification.from_pretrained(model_path)
            else:
                logger.info("📦 Loading fallback model: DistilBERT")
                model_name = "distilbert-base-uncased-finetuned-sst-2-english"
                tokenizer = AutoTokenizer.from_pretrained(model_name)
                model = AutoModelForSequenceClassification.from_pretrained(model_name)
            
            # Move model to GPU
            model = model.to(f"cuda:{device}")
            logger.info(f"🔥 Model loaded on GPU:{device}")
            
            # Log GPU memory usage
            torch.cuda.empty_cache()
            memory_allocated = torch.cuda.memory_allocated(device) / 1024**3
            memory_reserved = torch.cuda.memory_reserved(device) / 1024**3
            logger.info(f"💾 GPU Memory - Allocated: {memory_allocated:.2f}GB, Reserved: {memory_reserved:.2f}GB")
            
            classifier_pipeline = pipeline(
                "text-classification",
                model=model,
                tokenizer=tokenizer,
                device=device,
                return_all_scores=False,
                truncation=True,
                max_length=512
            )
            
            # Update PRIORITY_LABELS based on the loaded model's config.id2label
            if classifier_pipeline.model.config.id2label:
                PRIORITY_LABELS = classifier_pipeline.model.config.id2label
                logger.info(f"📊 Using labels from model config: {PRIORITY_LABELS}")
            else:
                logger.warning("⚠️  Model config does not contain 'id2label'. Using default PRIORITY_LABELS.")
            
            logger.info("✅ AI model loaded and ready for inference!")
            
            # Test the model
            test_result = classifier_pipeline("This is a test message")
            logger.info(f"🧪 Model test result: {test_result}")
            
        except Exception as e:
            logger.error(f"❌ Failed to load model from {model_path}: {e}")
            
            # Fallback to GROQ if model loading fails
            if groq_available:
                logger.info("🔄 Falling back to GROQ API due to model loading failure")
                USE_GROQ_FALLBACK = True
                CURRENT_MODEL_VERSION = "groq-llama3-fallback-v1.0"
                
                try:
                    test_result = await predict_with_groq("This is a test message")
                    logger.info(f"🧪 GROQ API test result: {test_result}")
                    logger.info("✅ GROQ API fallback ready for inference!")
                except Exception as groq_error:
                    logger.critical(f"❌ GROQ fallback also failed: {groq_error}")
                    raise Exception("Both model loading and GROQ fallback failed")
            else:
                raise Exception(f"Model loading failed and no GROQ fallback available: {e}")
    
    yield 
    
    # Cleanup
    logger.info("🛑 Shutting down API...")
    if device >= 0 and not USE_GROQ_FALLBACK:
        torch.cuda.empty_cache()
        logger.info("🧹 GPU memory cleared")

# --- FastAPI App Initialization ---
app = FastAPI(
    title="Socialtify Prioritization API",
    description="API for classifying email messages into priority categories (low, medium, high).",
    version="1.0.0",
    lifespan=lifespan # Assign the lifespan context manager here
)


@app.post("/predict", response_model=PredictionResponse)
async def predict(request_body: PredictionRequest):
    """
    Receives an email message, predicts its priority, and logs the prediction.
    """
    # Check if any prediction method is available
    if not USE_GROQ_FALLBACK and classifier_pipeline is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Model not loaded yet. Please try again in a moment."
        )

    # Get text from either 'text' or 'message' field
    text = request_body.get_text()
    if not text:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Either 'text' or 'message' field is required."
        )
    
    logger.info(f"Received prediction request for text: '{text[:100]}...'")

    try:
        # Choose prediction method based on availability
        if USE_GROQ_FALLBACK:
            # Use GROQ API for prediction
            logger.info("Using GROQ API for prediction")
            prediction_output = await predict_with_groq(text)
            final_label = prediction_output['label']
            predicted_score = prediction_output['score']
        else:
            # Use fine-tuned model for prediction
            logger.info("Using fine-tuned model for prediction")
            prediction_output = classifier_pipeline(text)[0] 
            
            predicted_label_raw = prediction_output['label'] 
            predicted_score = prediction_output['score']
            final_label = PRIORITY_LABELS.get(
                int(predicted_label_raw.split('_')[-1]) if predicted_label_raw.startswith('LABEL_') else predicted_label_raw,
                predicted_label_raw # Fallback to raw label if mapping fails
            )
        
        # Predict context
        predicted_context = context_classifier.classify_context(text)
        
        # Generate message ID for logging
        message_id = str(uuid.uuid4())
        
        logger.info(f"Prediction result: Priority='{final_label}', Score={predicted_score:.4f}, Context='{predicted_context}', ID={message_id}, Method={'GROQ' if USE_GROQ_FALLBACK else 'Fine-tuned'}")

        # Log prediction for monitoring and feedback
        log_prediction(text, final_label, predicted_context, predicted_score, message_id)
        
        logger.info(f"📊 Prediction - Text: '{text[:50]}...', Priority: {final_label}, Score: {predicted_score:.3f}, Model: {CURRENT_MODEL_VERSION}")
     
        # Return response with both old and new format for compatibility
        return PredictionResponse(
            label=final_label, 
            score=predicted_score,
            priority=final_label,  # Backend compatibility
            confidence=predicted_score,  # Backend compatibility  
            context=predicted_context  # Backend compatibility
        )

    except Exception as e:
        logger.error(f"Error during prediction for text '{text[:100]}...': {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred during prediction."
        )

# Backend-compatible endpoint (alternative endpoint for explicit backend compatibility)
@app.post("/predict-message")
async def predict_message(request: dict):
    """
    Simplified endpoint that accepts {"message": "text"} and returns backend-compatible format.
    This is specifically for backend integration.
    """
    # Check if any prediction method is available
    if not USE_GROQ_FALLBACK and classifier_pipeline is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Model not loaded yet. Please try again in a moment."
        )
    
    message = request.get("message", "")
    if not message:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="'message' field is required."
        )
    
    try:
        # Choose prediction method based on availability
        if USE_GROQ_FALLBACK:
            # Use GROQ API for prediction
            prediction_output = await predict_with_groq(message)
            final_label = prediction_output['label']
            predicted_score = prediction_output['score']
        else:
            # Use fine-tuned model for prediction
            prediction_output = classifier_pipeline(message)[0] 
            predicted_label_raw = prediction_output['label'] 
            predicted_score = prediction_output['score']
            final_label = PRIORITY_LABELS.get(
                int(predicted_label_raw.split('_')[-1]) if predicted_label_raw.startswith('LABEL_') else predicted_label_raw,
                predicted_label_raw
            )
        
        # Predict context
        predicted_context = context_classifier.classify_context(message)
        
        # Generate message ID for logging
        message_id = str(uuid.uuid4())
        
        # Log prediction for monitoring and feedback
        log_prediction(message, final_label, predicted_context, predicted_score, message_id)
        
        # Return only backend-compatible format
        return {
            "priority": final_label,
            "confidence": predicted_score,
            "context": predicted_context,
            "message_id": message_id
        }
        
    except Exception as e:
        logger.error(f"Error during prediction: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred during prediction."
        )

@app.get("/health")
async def health_check():
    """
    Health check endpoint to verify API, model, and database status.
    """
    health_status = {
        "status": "ok", 
        "model_loaded": False, 
        "database_connected": False,
        "prediction_method": None,
        "groq_available": False,
        "gpu_available": device >= 0
    }

    # Check prediction methods
    if USE_GROQ_FALLBACK:
        health_status["model_loaded"] = True
        health_status["prediction_method"] = "groq_api"
        health_status["groq_available"] = True
    elif classifier_pipeline is not None:
        health_status["model_loaded"] = True
        health_status["prediction_method"] = "fine_tuned_model"
    else:
        health_status["model_loaded"] = False
        # If no prediction method is available, return 503
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No prediction method available (neither model nor GROQ API)."
        )

    # Health check (no database needed for stateless inference)
    health_status["database_connected"] = "N/A (stateless)"
    logger.info(f"🔍 Health check passed - AI engine ready with {health_status['prediction_method']}")
    
    return health_status

@app.get("/gpu-status")
async def gpu_status():
    """
    Get GPU status and memory information.
    """
    if not torch.cuda.is_available():
        return {
            "gpu_available": False,
            "message": "CUDA not available",
            "using_groq_fallback": USE_GROQ_FALLBACK
        }
    
    try:
        gpu_info = {}
        for i in range(torch.cuda.device_count()):
            props = torch.cuda.get_device_properties(i)
            memory_allocated = torch.cuda.memory_allocated(i) / 1024**3
            memory_reserved = torch.cuda.memory_reserved(i) / 1024**3
            memory_total = props.total_memory / 1024**3
            
            gpu_info[f"gpu_{i}"] = {
                "name": props.name,
                "compute_capability": f"{props.major}.{props.minor}",
                "total_memory_gb": round(memory_total, 2),
                "allocated_memory_gb": round(memory_allocated, 2),
                "reserved_memory_gb": round(memory_reserved, 2),
                "free_memory_gb": round(memory_total - memory_reserved, 2),
                "utilization_percent": round((memory_allocated / memory_total) * 100, 2)
            }
        
        return {
            "gpu_available": True,
            "cuda_version": torch.version.cuda,
            "pytorch_version": torch.__version__,
            "current_device": torch.cuda.current_device(),
            "device_count": torch.cuda.device_count(),
            "gpus": gpu_info,
            "using_groq_fallback": USE_GROQ_FALLBACK
        }
    except Exception as e:
        logger.error(f"Error getting GPU status: {e}")
        return {
            "gpu_available": True,
            "error": str(e),
            "using_groq_fallback": USE_GROQ_FALLBACK
        }

@app.post("/test-groq")
async def test_groq(request: dict):
    """
    Test GROQ API with a sample message (for debugging purposes).
    """
    if not groq_available:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="GROQ API not available or not configured."
        )
    
    message = request.get("message", "This is a test message for priority classification")
    
    try:
        result = await predict_with_groq(message)
        return {
            "message": message,
            "groq_result": result,
            "status": "success"
        }
    except Exception as e:
        logger.error(f"GROQ test failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"GROQ test failed: {str(e)}"
        )

@app.get("/model-info")
async def model_info():
    """
    Get information about the loaded model or prediction method.
    """
    if not USE_GROQ_FALLBACK and classifier_pipeline is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No prediction method loaded."
        )
    
    try:
        if USE_GROQ_FALLBACK:
            # Return GROQ API information
            return {
                "model_type": "groq_api",
                "model_name": "llama3-8b-8192",
                "labels": ["low", "medium", "high"],
                "max_sequence_length": "8192 tokens",
                "device": "groq_cloud",
                "version": CURRENT_MODEL_VERSION,
                "prediction_method": "groq_api",
                "fallback_reason": "gpu_not_available" if device < 0 else "model_loading_failed"
            }
        else:
            # Return fine-tuned model information
            model_config = classifier_pipeline.model.config
            
            return {
                "model_type": model_config.model_type,
                "model_name": getattr(model_config, '_name_or_path', 'unknown'),
                "labels": PRIORITY_LABELS,
                "max_sequence_length": getattr(model_config, 'max_position_embeddings', 'unknown'),
                "device": str(classifier_pipeline.device),
                "version": CURRENT_MODEL_VERSION,
                "prediction_method": "fine_tuned_model",
                "vocab_size": getattr(model_config, 'vocab_size', 'unknown'),
                "hidden_size": getattr(model_config, 'hidden_size', 'unknown'),
                "num_attention_heads": getattr(model_config, 'num_attention_heads', 'unknown'),
                "num_hidden_layers": getattr(model_config, 'num_hidden_layers', 'unknown')
            }
    except Exception as e:
        logger.error(f"Error getting model info: {e}")
        return {
            "error": str(e),
            "prediction_available": USE_GROQ_FALLBACK or (classifier_pipeline is not None),
            "method": "groq_api" if USE_GROQ_FALLBACK else "fine_tuned_model"
        }

@app.get("/logs")
async def get_logs(limit: int = 20):
    """
    Get recent prediction logs for monitoring and analysis.
    """
    if not LOG_FILE.exists():
        return {"logs": [], "total": 0}

    try:
        lines = LOG_FILE.read_text(encoding="utf-8").strip().splitlines()
        logs = [json.loads(line) for line in lines[-limit:]]
        return {"logs": logs, "total": len(lines)}
    except Exception as e:
        logger.error(f"Error reading logs: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error reading prediction logs"
        )

@app.post("/feedback")
async def submit_feedback(data: FeedbackRequest):
    """
    Submit feedback for a prediction to improve model performance.
    """
    if not LOG_FILE.exists():
        raise HTTPException(status_code=404, detail="Log file not found")

    try:
        new_lines = []
        updated = False

        with LOG_FILE.open("r", encoding="utf-8") as f:
            for line in f:
                entry = json.loads(line)
                if entry["message_id"] == data.message_id:
                    if data.feedback_priority:
                        entry["feedback_priority"] = data.feedback_priority
                    if data.feedback_context:
                        entry["feedback_context"] = data.feedback_context
                    entry["feedback_timestamp"] = datetime.utcnow().isoformat()
                    updated = True
                    logger.info(f"📝 Feedback received for message {data.message_id}")
                new_lines.append(json.dumps(entry))

        if not updated:
            raise HTTPException(status_code=404, detail="Message ID not found")

        with LOG_FILE.open("w", encoding="utf-8") as f:
            f.write("\n".join(new_lines) + "\n")

        return {
            "status": "success", 
            "message_id": data.message_id,
            "message": "Feedback recorded successfully"
        }
        
    except json.JSONDecodeError as e:
        logger.error(f"Error parsing log file: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error processing feedback"
        )
    except Exception as e:
        logger.error(f"Error submitting feedback: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error submitting feedback"
        )