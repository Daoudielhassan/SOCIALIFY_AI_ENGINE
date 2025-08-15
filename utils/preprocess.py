import pandas as pd
import os

# Paths
INPUT_PATH = "data/raw/dataset_english.xlsx"
OUTPUT_PATH = "data/raw/messages.csv"

def clean_and_prepare():
    # Load Excel file
    try:
        df = pd.read_excel(INPUT_PATH, sheet_name="Feuil1")
    except Exception as e:
        print(f"Error loading Excel file: {e}")
        return

    df = df.dropna(subset=["subject", "body", "priority"])

    # Combine subject and body
    df["message"] = df["subject"].str.strip() + " " + df["body"].str.strip()

    # Normalize and map priorities
    priority_map = {
        "high": 2,
        "medium": 1,
        "low": 0
    }
    df["label"] = df["priority"].str.lower().map(priority_map)

    # Drop rows with unknown priority labels
    df = df.dropna(subset=["label"])

    # Keep only message and label columns
    df = df[["message", "label"]].reset_index(drop=True)

    # Save cleaned dataset
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    df.to_csv(OUTPUT_PATH, index=False)
    print(f"Cleaned dataset saved to: {OUTPUT_PATH}")

if __name__ == "__main__":
    clean_and_prepare()
