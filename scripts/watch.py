# scripts/watch.py

import json
import time
from pathlib import Path
import subprocess
from datetime import datetime

LOG_FILE = Path("data/processed/predictions_log.jsonl")  # Fixed path
FEEDBACK_THRESHOLD = 20       # Minimum feedback count to trigger retraining
CHECK_INTERVAL = 60 * 10      # Check every 10 minutes

def count_unprocessed_feedbacks():
    if not LOG_FILE.exists():
        return 0

    count = 0
    with LOG_FILE.open("r", encoding="utf-8") as f:
        for line in f:
            entry = json.loads(line)
            if not entry.get("used_for_retrain", False) and (entry.get("feedback_context") or entry.get("feedback_priority")):
                count += 1
    return count

def launch_retraining():
    print(f"[{datetime.now().isoformat()}] Launching retrain.py 🚀")
    result = subprocess.run(["python", "scripts/retrain.py"], capture_output=True, text=True)
    if result.returncode == 0:
        print("[✅] Retraining completed.")
    else:
        print("[❌] Retraining failed:")
        print(result.stdout)
        print(result.stderr)

if __name__ == "__main__":
    print("📡 Started watch.py — monitoring feedbacks...")
    while True:
        count = count_unprocessed_feedbacks()
        print(f"[{datetime.now().isoformat()}] Feedbacks ready: {count}")

        if count >= FEEDBACK_THRESHOLD:
            launch_retraining()
        else:
            print(f"[INFO] Waiting for {FEEDBACK_THRESHOLD - count} more feedback(s)...")

        time.sleep(CHECK_INTERVAL)
