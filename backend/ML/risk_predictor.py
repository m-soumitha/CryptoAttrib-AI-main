import logging
import joblib
import pandas as pd
from pathlib import Path

logger = logging.getLogger("risk_predictor")


# ============================================================
# MODEL LOADING
# ============================================================
# NOTE: PROJECT_ROOT here is backend/ (this file lives in backend/ML/,
# parent.parent == backend/), so the model path does NOT repeat "backend".

PROJECT_ROOT = Path(__file__).resolve().parent.parent

MODEL_PATH = PROJECT_ROOT / "ML" / "cryptoattrib_rf_model.pkl"

try:
    model = joblib.load(MODEL_PATH)
    logger.info("Risk model loaded from %s (%d features expected)",
                MODEL_PATH, len(model.feature_names_in_))
except Exception as e:
    # Never let a missing/broken model file take down the whole API.
    model = None
    logger.error("Could not load risk model from %s: %s", MODEL_PATH, e)


# ============================================================
# RISK PREDICTION
# ============================================================

def predict_risk(features: dict):
    """
    Predict illicit-wallet risk.

    Parameters
    ----------
    features : dict
        Dictionary containing the 55 features expected
        by the trained Random Forest model.

    Returns
    -------
    dict
        Prediction, risk score and risk level.
    """

    if model is None:
        return {
            "prediction": "UNKNOWN",
            "risk_score": None,
            "risk_percentage": None,
            "risk_level": "UNAVAILABLE",
            "note": "Risk model failed to load; see server logs.",
        }

    # Convert dictionary to DataFrame
    X = pd.DataFrame([features])

    # Reindex to the exact columns/order the model was trained on.
    # Any feature our extractor doesn't produce is filled with 0 rather
    # than raising KeyError -- this keeps the endpoint from crashing when
    # the live feature extractor covers a subset of the training features.
    missing = [c for c in model.feature_names_in_ if c not in X.columns]
    if missing:
        logger.warning("predict_risk: %d/%d model features missing from input, "
                        "defaulting to 0: %s", len(missing), len(model.feature_names_in_),
                        missing[:10])
    X = X.reindex(columns=model.feature_names_in_, fill_value=0)

    # Prediction
    prediction = int(model.predict(X)[0])

    # Probability of illicit class
    illicit_probability = float(
        model.predict_proba(X)[0][1]
    )

    # Risk level
    if illicit_probability >= 0.75:
        risk_level = "HIGH"

    elif illicit_probability >= 0.40:
        risk_level = "MEDIUM"

    else:
        risk_level = "LOW"

    prediction_label = (
        "ILLICIT"
        if prediction == 1
        else "LICIT"
    )

    return {
        "prediction": prediction_label,
        "risk_score": round(illicit_probability, 4),
        "risk_percentage": round(
            illicit_probability * 100,
            2
        ),
        "risk_level": risk_level
    }