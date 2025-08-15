import pandas as pd
import torch
import numpy as np
import random
import os
import yaml
from transformers import BertTokenizer, BertForSequenceClassification, Trainer, TrainingArguments, EarlyStoppingCallback
from datasets import Dataset
from sklearn.metrics import classification_report, accuracy_score, f1_score
from sklearn.model_selection import train_test_split
from pathlib import Path
import warnings

# Suppress warnings for cleaner output
warnings.filterwarnings("ignore", category=FutureWarning)

def set_seed(seed: int = 42):
    """Set seeds for reproducibility"""
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False
    os.environ['PYTHONHASHSEED'] = str(seed)

def load_config():
    """Load training configuration"""
    config_path = Path("training/config.yaml")
    if not config_path.exists():
        config_path = Path("config.yaml")  # Fallback for running from training dir
    
    if not config_path.exists():
        raise FileNotFoundError("config.yaml not found in training/ or current directory")
    
    with open(config_path, "r") as f:
        return yaml.safe_load(f)

# 1. Load config
config = load_config()

GLOBAL_SEED = config.get("seed", 42)
set_seed(GLOBAL_SEED)

MODEL_NAME = config.get("model_name", "bert-base-uncased")
EPOCHS = config.get("epochs", 3)
BATCH_SIZE = config.get("batch_size", 8)
LEARNING_RATE = float(config.get("learning_rate", 2e-5)) # <-- THIS IS THE CRUCIAL FIX
MODEL_OUT_DIR = config.get("output_dir", "models/bert-prioritization")
FP16 = config.get("fp16", False)
EARLY_STOPPING_PATIENCE = config.get("early_stopping_patience", 5)
NUM_LABELS = config.get("num_labels", 2)
REPORT_TO = config.get("report_to", "none")

# Ensure output directory exists
os.makedirs(MODEL_OUT_DIR, exist_ok=True)

# 2. Load Data
def find_dataset():
    """Find the best available dataset"""
    dataset_options = [
        "data/processed/augmented_messages.csv",
        "data/raw/messages.csv"
    ]
    
    for dataset_path in dataset_options:
        if Path(dataset_path).exists():
            print(f"✅ Using dataset: {dataset_path}")
            return dataset_path
    
    # If no dataset found, create a sample one
    print("⚠️  No dataset found, creating sample dataset...")
    sample_data = {
        'message': [
            'Urgent meeting tomorrow at 9 AM',
            'Happy birthday! Have a great day',
            'Regular weekly update from the team',
            'Server is down, immediate attention needed',
            'Lunch plans for today?',
            'Project milestone completed successfully',
            'Critical system failure - please help immediately',
            'Thanks for the update, looks good',
            'Weekly team standup at 2 PM',
            'Emergency: Database connection lost'
        ],
        'labels': [2, 0, 1, 2, 0, 1, 2, 0, 1, 2]  # 0=low, 1=medium, 2=high
    }
    
    os.makedirs("data/raw", exist_ok=True)
    sample_path = "data/raw/sample_messages.csv"
    pd.DataFrame(sample_data).to_csv(sample_path, index=False)
    print(f"✅ Created sample dataset: {sample_path}")
    return sample_path

DATASET_PATH = find_dataset()
df = pd.read_csv(DATASET_PATH)
df['labels'] = df['labels'].astype(int)

# Verify that labels match NUM_LABELS
if df['labels'].nunique() != NUM_LABELS:
    raise ValueError(f"Number of unique labels in messages.csv ({df['labels'].nunique()}) "
                     f"does not match num_labels in config.yaml ({NUM_LABELS}). "
                     f"Please check your preprocessing and config.")

# 3. Tokenizer
tokenizer = BertTokenizer.from_pretrained(MODEL_NAME)

def tokenize_function(example):
    max_length = config.get("max_sequence_length", 256)
    return tokenizer(example["message"], padding="max_length", truncation=True, max_length=max_length)

# 4. Create Datasets
train_df, eval_df = train_test_split(df, test_size=config.get("test_size", 0.2),
                                     stratify=df["labels"], random_state=GLOBAL_SEED)

train_dataset = Dataset.from_pandas(train_df)
eval_dataset = Dataset.from_pandas(eval_df)

train_dataset = train_dataset.map(tokenize_function, batched=True)
eval_dataset = eval_dataset.map(tokenize_function, batched=True)

train_dataset.set_format(type="torch", columns=["input_ids", "attention_mask", "labels"])
eval_dataset.set_format(type="torch", columns=["input_ids", "attention_mask", "labels"])

# 5. Model
print(f"🤖 Loading model: {MODEL_NAME}")
try:
    model = BertForSequenceClassification.from_pretrained(MODEL_NAME, num_labels=NUM_LABELS)
    print("✅ Model loaded successfully")
except Exception as e:
    print(f"❌ Error loading model: {e}")
    print("🔄 Falling back to distilbert-base-uncased...")
    model = BertForSequenceClassification.from_pretrained("distilbert-base-uncased", num_labels=NUM_LABELS)

# GPU setup with memory management
if torch.cuda.is_available():
    print(f"🚀 Using GPU: {torch.cuda.get_device_name()}")
    print(f"📊 GPU Memory: {torch.cuda.get_device_properties(0).total_memory / 1024**3:.1f}GB")
    model.to("cuda")
    # Clear cache to ensure fresh start
    torch.cuda.empty_cache()
else:
    print("⚠️  Using CPU (GPU not available)")

# 6. Training Arguments
print("⚙️  Setting up training arguments...")
training_args = TrainingArguments(
    output_dir=MODEL_OUT_DIR,
    num_train_epochs=EPOCHS,
    per_device_train_batch_size=BATCH_SIZE,
    per_device_eval_batch_size=BATCH_SIZE,
    learning_rate=LEARNING_RATE,
    eval_strategy="epoch",
    save_strategy="epoch", 
    logging_dir="./logs",
    load_best_model_at_end=True,
    metric_for_best_model="f1_macro" if NUM_LABELS > 2 else "accuracy",
    logging_steps=config.get("logging_steps", 50),
    report_to=REPORT_TO,
    fp16=FP16 and torch.cuda.is_available(),  # Only use FP16 if GPU available
    seed=GLOBAL_SEED,
    dataloader_num_workers=config.get("dataloader_num_workers", 0),
    save_total_limit=2,  # Keep only 2 best checkpoints
    remove_unused_columns=False,  # Keep all columns for debugging
    greater_is_better=True,
    warmup_ratio=config.get("warmup_ratio", 0.1),  # Use warmup ratio instead of steps
    gradient_accumulation_steps=config.get("gradient_accumulation_steps", 1),
)

def compute_metrics(eval_pred):
    logits, labels = eval_pred
    preds = np.argmax(logits, axis=1)
    metrics = {"accuracy": accuracy_score(labels, preds)}

    if NUM_LABELS > 2:
        target_names = config.get("target_names", [f"class_{i}" for i in range(NUM_LABELS)])
        report = classification_report(labels, preds, target_names=target_names, output_dict=True, zero_division=0)
        metrics["f1_macro"] = report["macro avg"]["f1-score"]
        metrics["precision_macro"] = report["macro avg"]["precision"]
        metrics["recall_macro"] = report["macro avg"]["recall"]

        for i, name in enumerate(target_names):
            if name in report:
                metrics[f"f1_{name}"] = report[name]["f1-score"]
                metrics[f"precision_{name}"] = report[name]["precision"]
                metrics[f"recall_{name}"] = report[name]["recall"]

        print("\n--- Classification Report ---")
        print(classification_report(labels, preds, target_names=target_names, zero_division=0))
        print("---------------------------\n")
    else:
        report = classification_report(labels, preds, output_dict=True, zero_division=0)
        if '1' in report:
            metrics["f1"] = report['1']['f1-score']
            metrics["precision"] = report['1']['precision']
            metrics["recall"] = report['1']['recall']
        print("\n--- Classification Report ---")
        print(classification_report(labels, preds, zero_division=0))
        print("---------------------------\n")
    return metrics

# 7. Train
print("🚀 Starting training...")
trainer = Trainer(
    model=model,
    args=training_args,
    train_dataset=train_dataset,
    eval_dataset=eval_dataset,
    processing_class=tokenizer,  # Updated from tokenizer parameter
    compute_metrics=compute_metrics,
    callbacks=[EarlyStoppingCallback(early_stopping_patience=EARLY_STOPPING_PATIENCE)]
)

try:
    trainer.train()
    print("✅ Training completed successfully!")
    
    # 8. Save final model
    trainer.save_model(MODEL_OUT_DIR)
    tokenizer.save_pretrained(MODEL_OUT_DIR)
    
    # Save training config for reference
    config_save_path = Path(MODEL_OUT_DIR) / "training_config.yaml"
    with open(config_save_path, "w") as f:
        yaml.dump(config, f, default_flow_style=False)
    
    print(f"✅ Model, tokenizer, and config saved to {MODEL_OUT_DIR}")
    
    # Final evaluation
    final_metrics = trainer.evaluate()
    print(f"🎯 Final Evaluation Metrics: {final_metrics}")
    
except Exception as e:
    print(f"❌ Training failed: {e}")
    # Clear GPU cache on failure
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    raise

finally:
    # Always clear GPU cache when done
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
        print("🧹 GPU cache cleared")