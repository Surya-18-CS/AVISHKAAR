from pathlib import Path
from typing import Any, Dict, List, Tuple
import joblib
import numpy as np
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sqlalchemy.orm import Session

from ..config import BASE_DIR
from ..models import Lead, Organization, ScoringConfig

MODEL_DIR = BASE_DIR / "ml_artifacts"
MODEL_PATH = MODEL_DIR / "lead_conversion_model.joblib"

DEFAULT_WEIGHTS: Dict[str, float] = {
    "organization_type": 18.0,
    "product_interest": 16.0,
    "business_potential": 20.0,
    "engagement_level": 16.0,
    "purchase_intent": 18.0,
    "territory_coverage": 6.0,
    "historical_interaction": 6.0,
}

ORG_SCORE_MAP = {
    "Hospital": 1.0,
    "Distributor": 0.92,
    "Diagnostic Laboratory": 0.88,
    "Research Institution": 0.78,
    "Pharmacy": 0.65,
    "Clinic": 0.58,
}

PRODUCT_SCORE_MAP = {
    "Oncology": 1.0,
    "Diagnostics": 0.92,
    "Immunology": 0.88,
    "Cardiology": 0.85,
    "Vaccines": 0.82,
    "Neurology": 0.78,
    "General Medicine": 0.62,
}

INTENT_SCORE_MAP = {
    "Demo Request": 1.0,
    "Quotation Request": 0.95,
    "Partnership": 0.85,
    "Research Collaboration": 0.75,
    "Product Inquiry": 0.55,
}

STRATEGIC_TERRITORIES = {
    "South - Bengaluru",
    "West - Mumbai",
    "North - Delhi NCR",
    "South - Hyderabad",
    "South - Chennai",
    "West - Pune",
}


def _extract_ml_features(
    org_type: str,
    specialty: str,
    estimated_value: float,
    engagement_signals: Dict[str, Any],
    purchase_intent: str,
    territory: str,
    previous_relationship: bool,
) -> np.ndarray:
    org_val = ORG_SCORE_MAP.get(org_type, 0.65)
    prod_val = PRODUCT_SCORE_MAP.get(specialty, 0.65)
    val_norm = min(estimated_value / 8000000.0, 1.2)
    visits = min(float(engagement_signals.get("website_visits", 1)), 15.0) / 15.0
    webinar = 1.0 if engagement_signals.get("webinar_attended") else 0.0
    downloads = min(float(engagement_signals.get("brochure_downloads", 0)), 6.0) / 6.0
    inquiries = min(float(engagement_signals.get("prior_inquiries", 0)), 5.0) / 5.0
    intent_val = INTENT_SCORE_MAP.get(purchase_intent, 0.55)
    terr_val = 1.0 if territory in STRATEGIC_TERRITORIES else 0.6
    hist_val = 1.0 if previous_relationship else 0.0
    return np.array(
        [[org_val, prod_val, val_norm, visits, webinar, downloads, inquiries, intent_val, terr_val, hist_val]],
        dtype=float,
    )


def train_and_save_model() -> Pipeline:
    """Train a Scikit-learn GradientBoostingClassifier on 600 synthetic pharmaceutical leads."""
    rng = np.random.default_rng(42)
    n = 600
    org_vals = rng.choice(list(ORG_SCORE_MAP.values()), size=n)
    prod_vals = rng.choice(list(PRODUCT_SCORE_MAP.values()), size=n)
    val_norms = rng.uniform(0.1, 1.2, size=n)
    visits = rng.uniform(0.05, 1.0, size=n)
    webinars = rng.binomial(1, 0.42, size=n)
    downloads = rng.uniform(0.0, 1.0, size=n)
    inquiries = rng.uniform(0.0, 1.0, size=n)
    intent_vals = rng.choice(list(INTENT_SCORE_MAP.values()), size=n)
    terr_vals = rng.choice([1.0, 0.6], size=n, p=[0.8, 0.2])
    hist_vals = rng.binomial(1, 0.35, size=n)

    X = np.column_stack(
        [org_vals, prod_vals, val_norms, visits, webinars, downloads, inquiries, intent_vals, terr_vals, hist_vals]
    )
    latent = (
        1.4 * org_vals
        + 1.2 * prod_vals
        + 1.6 * val_norms
        + 0.9 * visits
        + 0.7 * webinars
        + 0.6 * downloads
        + 0.7 * inquiries
        + 1.8 * intent_vals
        + 0.5 * terr_vals
        + 0.8 * hist_vals
        - 5.1
    )
    probs = 1.0 / (1.0 + np.exp(-latent))
    y = rng.binomial(1, probs)

    pipeline = Pipeline(
        [
            ("scaler", StandardScaler()),
            ("clf", GradientBoostingClassifier(n_estimators=80, max_depth=3, random_state=42)),
        ]
    )
    pipeline.fit(X, y)

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipeline, MODEL_PATH)
    return pipeline


_cached_model: Pipeline | None = None


def get_ml_model() -> Pipeline:
    global _cached_model
    if _cached_model is not None:
        return _cached_model
    if MODEL_PATH.exists():
        try:
            _cached_model = joblib.load(MODEL_PATH)
            return _cached_model
        except Exception:
            pass
    _cached_model = train_and_save_model()
    return _cached_model


def get_or_create_scoring_config(db: Session) -> ScoringConfig:
    cfg = db.query(ScoringConfig).filter(ScoringConfig.config_key == "default").first()
    if not cfg:
        cfg = ScoringConfig(
            config_key="default",
            weights_json=dict(DEFAULT_WEIGHTS),
            auto_assign_enabled=True,
            compliance_strict_mode=True,
            high_priority_threshold=75,
            medium_priority_threshold=45,
        )
        db.add(cfg)
        db.commit()
        db.refresh(cfg)
    return cfg


def score_lead(db: Session, lead: Lead) -> Tuple[float, float, str, str, List[Dict[str, Any]]]:
    """Compute hybrid explainable rule score + Scikit-learn conversion probability."""
    cfg = get_or_create_scoring_config(db)
    weights = cfg.weights_json or DEFAULT_WEIGHTS

    total_weight = sum(weights.values()) or 100.0
    scale = 100.0 / total_weight

    org_prev_rel = False
    if lead.organization_id:
        org = db.query(Organization).filter(Organization.id == lead.organization_id).first()
        if org:
            org_prev_rel = org.previous_relationship

    signals = lead.engagement_signals or {}

    # Factor calculations
    factors: List[Dict[str, Any]] = []

    org_ratio = ORG_SCORE_MAP.get(lead.organization_type, 0.6)
    org_max = round(weights.get("organization_type", 18.0) * scale, 1)
    org_pts = round(org_ratio * org_max, 1)
    factors.append({
        "factor": "Organization Type",
        "points": org_pts,
        "max_points": org_max,
        "reason": f"{lead.organization_type} segment tier carries {int(org_ratio * 100)}% institutional buying capacity.",
    })

    prod_ratio = PRODUCT_SCORE_MAP.get(lead.specialty, 0.65)
    prod_max = round(weights.get("product_interest", 16.0) * scale, 1)
    prod_pts = round(prod_ratio * prod_max, 1)
    factors.append({
        "factor": "Therapeutic & Product Alignment",
        "points": prod_pts,
        "max_points": prod_max,
        "reason": f"{lead.specialty} ({lead.product_interest}) aligns with strategic high-margin pharma portfolios.",
    })

    val = float(lead.estimated_value or 0.0)
    if val >= 6000000:
        val_ratio = 1.0
        val_desc = f"High deal potential (INR {val:,.0f})"
    elif val >= 3000000:
        val_ratio = 0.82
        val_desc = f"Strong mid-enterprise potential (INR {val:,.0f})"
    elif val >= 1200000:
        val_ratio = 0.62
        val_desc = f"Moderate commercial potential (INR {val:,.0f})"
    else:
        val_ratio = 0.35
        val_desc = f"Entry-level opportunity value (INR {val:,.0f})"
    val_max = round(weights.get("business_potential", 20.0) * scale, 1)
    val_pts = round(val_ratio * val_max, 1)
    factors.append({
        "factor": "Business Potential",
        "points": val_pts,
        "max_points": val_max,
        "reason": val_desc,
    })

    visits = int(signals.get("website_visits", 1))
    webinar = bool(signals.get("webinar_attended", False))
    downloads = int(signals.get("brochure_downloads", 0))
    eng_raw = min(1.0, (visits * 0.08) + (0.35 if webinar else 0.0) + (downloads * 0.12))
    eng_max = round(weights.get("engagement_level", 16.0) * scale, 1)
    eng_pts = round(eng_raw * eng_max, 1)
    factors.append({
        "factor": "Customer Engagement",
        "points": eng_pts,
        "max_points": eng_max,
        "reason": f"{visits} portal visits, {downloads} dossier downloads, webinar attended: {'Yes' if webinar else 'No'}.",
    })

    intent_ratio = INTENT_SCORE_MAP.get(lead.purchase_intent, 0.55)
    intent_max = round(weights.get("purchase_intent", 18.0) * scale, 1)
    intent_pts = round(intent_ratio * intent_max, 1)
    factors.append({
        "factor": "Purchase Intent",
        "points": intent_pts,
        "max_points": intent_max,
        "reason": f"'{lead.purchase_intent}' signals active buying timeline.",
    })

    terr_ratio = 1.0 if lead.territory in STRATEGIC_TERRITORIES else 0.65
    terr_max = round(weights.get("territory_coverage", 6.0) * scale, 1)
    terr_pts = round(terr_ratio * terr_max, 1)
    factors.append({
        "factor": "Geographic Territory Coverage",
        "points": terr_pts,
        "max_points": terr_max,
        "reason": f"Territory '{lead.territory}' has active field medical & distribution coverage.",
    })

    prior_inq = int(signals.get("prior_inquiries", 0))
    hist_ratio = 1.0 if org_prev_rel else min(0.8, 0.25 + prior_inq * 0.2)
    hist_max = round(weights.get("historical_interaction", 6.0) * scale, 1)
    hist_pts = round(hist_ratio * hist_max, 1)
    factors.append({
        "factor": "Historical Interaction",
        "points": hist_pts,
        "max_points": hist_max,
        "reason": "Existing institutional relationship." if org_prev_rel else f"{prior_inq} prior recorded touchpoints.",
    })

    rule_score = min(100.0, round(sum(f["points"] for f in factors), 1))

    # Scikit-learn conversion probability
    model = get_ml_model()
    X = _extract_ml_features(
        lead.organization_type,
        lead.specialty,
        val,
        signals,
        lead.purchase_intent,
        lead.territory,
        org_prev_rel,
    )
    ml_prob = round(float(model.predict_proba(X)[0][1]) * 100.0, 1)

    # Blend 75% configurable business rules + 25% ML probability for final score
    final_score = round(min(100.0, max(0.0, 0.75 * rule_score + 0.25 * ml_prob)), 1)

    if final_score >= cfg.high_priority_threshold:
        priority = "High"
        qual_status = "Qualified"
    elif final_score >= cfg.medium_priority_threshold:
        priority = "Medium"
        qual_status = "Qualified" if final_score >= 55 else "Under Review"
    else:
        priority = "Low"
        qual_status = "Unqualified"

    lead.score = final_score
    lead.ml_conversion_probability = ml_prob
    lead.priority = priority
    lead.qualification_status = qual_status
    lead.score_explanation = factors
    if lead.status == "New" and qual_status == "Qualified":
        lead.status = "Qualified"
    elif lead.status == "New" and qual_status == "Unqualified":
        lead.status = "Unqualified"

    return final_score, ml_prob, priority, qual_status, factors
