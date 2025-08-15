# scripts/retrain.py

import json
import pandas as pd
from pathlib import Path
import subprocess
from datetime import datetime

LOG_FILE = Path("data/processed/predictions_log.jsonl")  # Fixed path
RAW_DATASET = Path("data/raw/messages.csv")
AUGMENTED_DATASET = Path("data/processed/augmented_messages.csv")

def load_feedback_entries():
    feedbacks = []
    new_lines = []
    updated = False

    with LOG_FILE.open("r", encoding="utf-8") as f:
        for line in f:
            entry = json.loads(line)
            if not entry.get("used_for_retrain", False):
                # Vérifie que feedback existe
                if entry.get("feedback_priority") or entry.get("feedback_context"):
                    feedbacks.append({
                        "message_id": entry["message_id"],
                        "message": entry["message"],
                        "labels": priority_to_label(entry.get("feedback_priority", entry.get("priority"))),
                    })
                    entry["used_for_retrain"] = True
                    updated = True
            new_lines.append(json.dumps(entry))

    # Réécrit le fichier log avec les feedbacks marqués comme utilisés
    if updated:
        with LOG_FILE.open("w", encoding="utf-8") as f:
            f.write("\n".join(new_lines) + "\n")

    return feedbacks

def priority_to_label(priority: str) -> int:
    """Convert priority string to label integer"""
    priority_map = {"low": 0, "medium": 1, "high": 2}
    return priority_map.get(priority.lower() if priority else "medium", 1)

def build_augmented_dataset(feedbacks):
    if not RAW_DATASET.exists():
        print("[ERROR] messages.csv not found.")
        return

    print(f"[INFO] Loading original dataset from {RAW_DATASET}")
    df_original = pd.read_csv(RAW_DATASET)

    # Ensure we have the right columns
    if "labels" not in df_original.columns and "label" not in df_original.columns:
        print("[ERROR] Original dataset missing 'labels' or 'label' column")
        return
    
    # Standardize column name
    if "label" in df_original.columns:
        df_original = df_original.rename(columns={"label": "labels"})

    print(f"[INFO] Adding {len(feedbacks)} feedback entries")
    df_feedback = pd.DataFrame(feedbacks)

    # Nettoyage (suppression des doublons par message)
    df_feedback = df_feedback.drop_duplicates(subset=["message"])

    # Fusionne
    df_augmented = pd.concat([df_original, df_feedback], ignore_index=True)
    df_augmented.to_csv(AUGMENTED_DATASET, index=False)
    print(f"[INFO] Augmented dataset saved to {AUGMENTED_DATASET}")

def relaunch_training():
    print(f"[INFO] Relaunching training using `train.py`...")
    result = subprocess.run(["python", "training/train.py"], capture_output=True, text=True)
    if result.returncode == 0:
        print("[✅] Training completed successfully.")
    else:
        print("[❌] Training failed:")
        print(result.stdout)
        print(result.stderr)

if __name__ == "__main__":
    print(f"\n🚀 Retrain started: {datetime.now().isoformat()}\n")

    feedback_entries = load_feedback_entries()
    if not feedback_entries:
        print("[INFO] No new feedback entries to retrain on.")
    else:
        build_augmented_dataset(feedback_entries)
        relaunch_training()

    print(f"\n✅ Retrain completed: {datetime.now().isoformat()}\n")
