from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..auth import get_current_user, require_roles
from ..database import get_db
from ..models import Lead, User
from ..schemas import AssistantChatRequest, ComplianceCheckRequest, EmailDraftRequest
from ..services.ai_assistant import (
    answer_assistant_question,
    check_promotional_compliance,
    generate_email_draft,
    generate_lead_insights,
)
from ..services.audit_service import log_audit, log_lead_activity
from ..services.scoring_engine import get_or_create_scoring_config

router = APIRouter(
    prefix="/assistant",
    tags=["AI Sales Assistant"],
    dependencies=[Depends(require_roles("admin", "manager", "rep"))],
)


@router.post("/insights/{lead_id}")
def lead_insights(
    lead_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    return generate_lead_insights(db, lead)


@router.post("/email-draft/{lead_id}")
def draft_email(
    lead_id: int,
    payload: EmailDraftRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    draft = generate_email_draft(lead, tone=payload.tone, objective=payload.objective)
    log_lead_activity(db, lead.id, "EmailDrafted", f"AI drafted compliant outreach email ({payload.objective}).", user=current_user)
    db.commit()
    return draft


@router.post("/compliance-check")
def compliance_check(
    payload: ComplianceCheckRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    lead = db.query(Lead).filter(Lead.id == payload.lead_id).first() if payload.lead_id else None
    result = check_promotional_compliance(payload.subject, payload.body, lead=lead)
    if lead:
        log_lead_activity(
            db,
            lead.id,
            "ComplianceCheck",
            f"MLR Promotional Compliance Check: {result['status']}",
            user=current_user,
        )
        db.commit()
    return result


@router.post("/send-logged-email/{lead_id}")
def send_logged_email(
    lead_id: int,
    payload: ComplianceCheckRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    cfg = get_or_create_scoring_config(db)
    check = check_promotional_compliance(payload.subject, payload.body, lead=lead)
    if cfg.compliance_strict_mode and not check["can_send"]:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Compliance Guardrail Blocked Outreach",
                "violations": check["violations"],
            },
        )
    if lead.status == "Qualified":
        lead.status = "Contacted"
    log_lead_activity(
        db,
        lead.id,
        "EmailSent",
        f"Approved & logged compliant email: '{payload.subject}'",
        user=current_user,
    )
    log_audit(db, "SEND_COMPLIANT_EMAIL", "Lead", f"Logged compliant email to {lead.email}", entity_id=lead.id, user=current_user)
    db.commit()
    return {"message": "Compliant email logged and prospect status updated.", "compliance": check}


@router.post("/chat")
def assistant_chat(
    payload: AssistantChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    lead = db.query(Lead).filter(Lead.id == payload.lead_id).first() if payload.lead_id else None
    return answer_assistant_question(db, payload.question, lead=lead)
