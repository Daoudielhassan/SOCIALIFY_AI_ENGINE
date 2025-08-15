# utils/evaluate.py

from sklearn.metrics import classification_report, accuracy_score, f1_score, precision_score, recall_score

def evaluate_predictions(y_true, y_pred, labels=None):
    report = classification_report(y_true, y_pred, labels=labels, output_dict=True, zero_division=0)
    
    return {
        "accuracy": accuracy_score(y_true, y_pred),
        "f1_macro": f1_score(y_true, y_pred, average="macro", zero_division=0),
        "precision_macro": precision_score(y_true, y_pred, average="macro", zero_division=0),
        "recall_macro": recall_score(y_true, y_pred, average="macro", zero_division=0),
        "full_report": report
    }
