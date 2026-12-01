from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..auth import get_current_user, require_roles
from ..config import settings
from ..database import get_db
from ..models import Lead, User
from ..schemas import ScoringWeightsUpdate
from ..services.audit_service import log_audit
from ..services.nlp_ocr_service import HAS_TESSERACT
from ..services.scoring_engine import get_or_create_scoring_config, score_lead

router = APIRouter(
    prefix="/settings",
    tags=["System Settings"],
    dependencies=[Depends(require_roles("admin", "manager", "rep"))],
)


@router.get("")
def get_settings(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cfg = get_or_create_scoring_config(db)
    return {
        "weights": cfg.weights_json,
        "auto_assign_enabled": cfg.auto_assign_enabled,
        "compliance_strict_mode": cfg.compliance_strict_mode,
        "high_priority_threshold": cfg.high_priority_threshold,
        "medium_priority_threshold": cfg.medium_priority_threshold,
        "llm_mode": "OpenAI Smart Assistant" if settings.OPENAI_API_KEY else "Built-in Smart Assistant (No API key needed)",
        "ocr_mode": "Tesseract Card Reader" if HAS_TESSERACT else "Built-in Card & Text Reader",
        "database_dialect": "PostgreSQL" if "postgresql" in settings.DATABASE_URL.lower() else "Built-in SQLite (PostgreSQL-ready)",
    }


@router.put("/scoring")
def update_scoring_settings(
    payload: ScoringWeightsUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    cfg = get_or_create_scoring_config(db)
    cfg.weights_json = payload.weights
    if payload.auto_assign_enabled is not None:
        cfg.auto_assign_enabled = payload.auto_assign_enabled
    if payload.compliance_strict_mode is not None:
        cfg.compliance_strict_mode = payload.compliance_strict_mode
    if payload.high_priority_threshold is not None:
        cfg.high_priority_threshold = payload.high_priority_threshold
    if payload.medium_priority_threshold is not None:
        cfg.medium_priority_threshold = payload.medium_priority_threshold

    log_audit(db, "UPDATE_SCORING_CONFIG", "ScoringConfig", "Updated configurable AI lead scoring weights & rules", user=current_user)
    db.commit()
    db.refresh(cfg)
    return {"message": "Scoring criteria updated.", "weights": cfg.weights_json}


@router.post("/recalculate-scores")
def recalculate_all_scores(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    leads = db.query(Lead).filter(Lead.is_merged == False).all()  # noqa: E712
    for lead in leads:
        score_lead(db, lead)
    log_audit(db, "RECALCULATE_SCORES", "Lead", f"Recalculated AI scores for {len(leads)} leads", user=current_user)
    db.commit()
    return {"message": f"Recalculated scores for {len(leads)} leads."}
