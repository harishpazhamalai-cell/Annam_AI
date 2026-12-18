"""
Shared configuration weights for Annam AI Smart Donation Matching Engine.
Structured so weights can later be replaced by a learned LTR/XGBoost ranker.
"""
MATCH_WEIGHTS = {
    "distance": 30.0,
    "quantity_fit": 20.0,
    "category_diet": 20.0,
    "urgency_deadline": 15.0,
    "storage_transport": 15.0,
}
