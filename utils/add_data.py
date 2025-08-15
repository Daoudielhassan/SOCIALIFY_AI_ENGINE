import pandas as pd
from deep_translator import GoogleTranslator

# Load your Spanish data
spanish_df = pd.read_excel("data/raw/spanish_dataset.xlsx")

# Clean + combine subject and body if needed
spanish_df = spanish_df.dropna(subset=["subject", "body", "priority"])
spanish_df["message"] = spanish_df["subject"].str.strip() + " " + spanish_df["body"].str.strip()

# Translate each message
translator = GoogleTranslator(source='es', target='en')
spanish_df["message"] = spanish_df["message"].apply(translator.translate)

# Map priority to label
priority_map = {"high": 2, "medium": 1, "low": 0}
spanish_df["label"] = spanish_df["priority"].str.lower().map(priority_map)
spanish_df = spanish_df.dropna(subset=["label"])

# Format to match message.csv
spanish_df = spanish_df[["message", "label"]]

# Load existing dataset
main_df = pd.read_csv("data/raw/messages.csv")

# Append and deduplicate
combined_df = pd.concat([main_df, spanish_df]).drop_duplicates(subset=["message"]).reset_index(drop=True)

# Save back
combined_df.to_csv("data/raw/messages.csv", index=False)
print("✅ Spanish data translated and added.")
