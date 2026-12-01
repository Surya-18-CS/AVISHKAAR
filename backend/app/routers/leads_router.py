import csv
import io
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import asc, desc, or_
from sqlalchemy.orm import Session

from ..auth import get_current_user, require_roles
from ..database import get_db
from ..models import FollowUp, Lead, Organization, SalesRepresentative, User
from ..schemas import (
    ActivityCreate,
    DuplicateCheckRequest,
    FollowUpCreate,
    FollowUpUpdate,
    LeadCreate,
    LeadOut,
    LeadUpdate,
    MergeDuplicatesRequest,
)
from ..services.assignment_engine import auto_assign_lead
from ..services.audit_service import create_notification, log_audit, log_lead_activity
from ..services.duplicate_service import find_potential_duplicates, merge_duplicate_leads
from ..services.nlp_ocr_service import enrich_lead_fields, extract_from_uploaded_file
from ..services.scoring_engine import get_or_create_scoring_config, score_lead

router = APIRouter(
    prefix="/leads",
    tags=["Leads"],
    dependencies=[Depends(require_roles("admin", "manager", "rep"))],
)


def _serialize_lead(lead: Lead) -> Dict[str, Any]:
    return {
        "id": lead.id,
        "lead_code": lead.lead_code,
        "lead_type": lead.lead_type,
        "contact_name": lead.contact_name,
        "designation": lead.designation,
        "email": lead.email,
        "phone": lead.phone,
        "organization_id": lead.organization_id,
        "organization_name": lead.organization_name,
        "organization_type": lead.organization_type,
        "specialty": lead.specialty,
        "product_interest": lead.product_interest,
        "estimated_value": lead.estimated_value,
        "purchase_intent": lead.purchase_intent,
        "location": lead.location,
        "territory": lead.territory,
        "lead_source": lead.lead_source,
        "business_requirements": lead.business_requirements,
        "engagement_signals": lead.engagement_signals or {},
        "notes": lead.notes,
        "consent_status": lead.consent_status,
        "preferred_channel": lead.preferred_channel,
        "status": lead.status,
        "score": lead.score,
        "ml_conversion_probability": lead.ml_conversion_probability,
        "priority": lead.priority,
        "qualification_status": lead.qualification_status,
        "score_explanation": lead.score_explanation or [],
        "assigned_rep_id": lead.assigned_rep_id,
        "assigned_rep_name": lead.assigned_rep.name if lead.assigned_rep else None,
        "assignment_reason": lead.assignment_reason,
        "assigned_at": lead.assigned_at,
        "duplicate_of_id": lead.duplicate_of_id,
        "is_merged": lead.is_merged,
        "created_at": lead.created_at,
        "updated_at": lead.updated_at,
    }


def _ensure_lead_access(user: User, lead: Lead):
    if user.role == "rep":
        rep = user.representative_profile
        if not rep or lead.assigned_rep_id != rep.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Sales representatives can only access leads assigned to them.",
            )


def _create_lead_record(
    db: Session,
    payload: LeadCreate,
    user: Optional[User],
    enforce_duplicate_block: bool = True,
) -> Dict[str, Any]:
    duplicates = find_potential_duplicates(
        db,
        email=payload.email,
        phone=payload.phone,
        contact_name=payload.contact_name,
        organization_name=payload.organization_name,
    )
    if duplicates and enforce_duplicate_block and not payload.ignore_duplicate_warning:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": "Potential duplicate lead detected. Review or consolidate before creating.",
                "duplicates": duplicates,
            },
        )

    data = payload.model_dump()
    enriched = enrich_lead_fields(data)

    org = (
        db.query(Organization)
        .filter(Organization.name.ilike(enriched["organization_name"]))
        .first()
    )
    if not org:
        tier = "Enterprise" if enriched["estimated_value"] >= 4500000 else ("Mid-Market" if enriched["estimated_value"] >= 1500000 else "Emerging")
        org = Organization(
            name=enriched["organization_name"],
            org_type=enriched["organization_type"],
            territory=enriched["territory"],
            city=enriched["location"].split(",")[0].strip(),
            segment_tier=tier,
        )
        db.add(org)
        db.flush()

    next_num = (db.query(Lead).count() or 0) + 1001
    lead_code = f"PL-{next_num}-{uuid.uuid4().hex[:3].upper()}"

    lead = Lead(
        lead_code=lead_code,
        lead_type=enriched["lead_type"],
        contact_name=enriched["contact_name"],
        designation=enriched.get("designation"),
        email=enriched["email"],
        phone=enriched["phone"],
        organization_id=org.id,
        organization_name=enriched["organization_name"],
        organization_type=enriched["organization_type"],
        specialty=enriched["specialty"],
        product_interest=enriched["product_interest"],
        estimated_value=enriched["estimated_value"],
        purchase_intent=enriched["purchase_intent"],
        location=enriched["location"],
        territory=enriched["territory"],
        lead_source=enriched["lead_source"],
        business_requirements=enriched.get("business_requirements"),
        engagement_signals=enriched.get("engagement_signals")
        or {"website_visits": 2, "webinar_attended": False, "brochure_downloads": 1, "prior_inquiries": 0},
        notes=enriched.get("notes"),
        consent_status=enriched["consent_status"],
        preferred_channel=enriched["preferred_channel"],
        created_by_id=user.id if user else None,
    )
    db.add(lead)
    db.flush()

    score_lead(db, lead)
    log_lead_activity(
        db,
        lead.id,
        "Created",
        f"Captured via {lead.lead_source}. AI Score: {lead.score}/100 ({lead.priority} Priority, {lead.ml_conversion_probability}% conversion probability).",
        user=user,
    )

    if lead.priority == "High":
        create_notification(
            db,
            title=f"High-Priority Lead: {lead.organization_name}",
            message=f"{lead.contact_name} ({lead.specialty}) scored {lead.score}/100 via {lead.lead_source}.",
            category="HighPriority",
            target_role="manager",
            related_lead_id=lead.id,
        )

    cfg = get_or_create_scoring_config(db)
    should_auto_assign = payload.auto_assign if payload.auto_assign is not None else cfg.auto_assign_enabled
    if should_auto_assign:
        auto_assign_lead(db, lead, assigned_by=user)

    log_audit(db, "CREATE_LEAD", "Lead", f"Created {lead.lead_code} ({lead.organization_name})", entity_id=lead.id, user=user)
    db.commit()
    db.refresh(lead)
    return _serialize_lead(lead)


@router.get("")
def list_leads(
    search: Optional[str] = None,
    status_filter: Optional[str] = Query(None, alias="status"),
    priority: Optional[str] = None,
    territory: Optional[str] = None,
    specialty: Optional[str] = None,
    source: Optional[str] = None,
    assigned_rep_id: Optional[int] = None,
    unassigned_only: bool = False,
    include_merged: bool = False,
    sort_by: str = "created_at",
    sort_dir: str = "desc",
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Lead)
    if not include_merged:
        q = q.filter(Lead.is_merged == False)  # noqa: E712

    if current_user.role == "rep":
        rep = current_user.representative_profile
        if not rep:
            return []
        q = q.filter(Lead.assigned_rep_id == rep.id)

    if search:
        like = f"%{search.strip()}%"
        q = q.filter(
            or_(
                Lead.lead_code.ilike(like),
                Lead.contact_name.ilike(like),
                Lead.organization_name.ilike(like),
                Lead.email.ilike(like),
                Lead.product_interest.ilike(like),
                Lead.specialty.ilike(like),
            )
        )
    if status_filter:
        q = q.filter(Lead.status == status_filter)
    if priority:
        q = q.filter(Lead.priority == priority)
    if territory:
        q = q.filter(Lead.territory == territory)
    if specialty:
        q = q.filter(Lead.specialty == specialty)
    if source:
        q = q.filter(Lead.lead_source == source)
    if assigned_rep_id:
        q = q.filter(Lead.assigned_rep_id == assigned_rep_id)
    if unassigned_only:
        q = q.filter(Lead.assigned_rep_id.is_(None))

    sort_col = getattr(Lead, sort_by, Lead.created_at)
    q = q.order_by(desc(sort_col) if sort_dir == "desc" else asc(sort_col))
    return [_serialize_lead(item) for item in q.all()]


@router.post("/check-duplicate")
def check_duplicate(
    payload: DuplicateCheckRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    matches = find_potential_duplicates(
        db,
        email=payload.email,
        phone=payload.phone,
        contact_name=payload.contact_name,
        organization_name=payload.organization_name,
    )
    return {"has_duplicates": len(matches) > 0, "matches": matches}


@router.post("/merge")
def merge_duplicates(
    payload: MergeDuplicatesRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    try:
        master = merge_duplicate_leads(
            db, payload.master_lead_id, payload.duplicate_lead_ids, user=current_user
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    score_lead(db, master)
    db.commit()
    db.refresh(master)
    return _serialize_lead(master)


@router.post("/ocr-extract")
async def ocr_extract(
    file: Optional[UploadFile] = File(None),
    raw_text: Optional[str] = Form(None),
    current_user: User = Depends(get_current_user),
):
    if not file and not raw_text:
        raise HTTPException(status_code=400, detail="Provide a business card/document file or raw text.")
    content = await file.read() if file else b""
    filename = file.filename if file else "pasted_notes.txt"
    result = extract_from_uploaded_file(content, filename, raw_text_override=raw_text)
    return result


@router.post("/import")
async def bulk_import_leads(
    file: UploadFile = File(...),
    auto_assign: bool = Form(True),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    raw = (await file.read()).decode("utf-8", errors="ignore")
    reader = csv.DictReader(io.StringIO(raw))
    created, skipped_duplicates, errors = [], [], []

    for idx, row in enumerate(reader, start=1):
        try:
            payload = LeadCreate(
                lead_type=(row.get("lead_type") or "Institution").strip(),
                contact_name=(row.get("contact_name") or "").strip(),
                designation=(row.get("designation") or "").strip() or None,
                email=(row.get("email") or "").strip(),
                phone=(row.get("phone") or "").strip(),
                organization_name=(row.get("organization_name") or "").strip(),
                organization_type=(row.get("organization_type") or "Hospital").strip(),
                specialty=(row.get("specialty") or "General Medicine").strip(),
                product_interest=(row.get("product_interest") or "Pharmaceutical Portfolio").strip(),
                estimated_value=float(row.get("estimated_value") or 1500000),
                purchase_intent=(row.get("purchase_intent") or "Product Inquiry").strip(),
                location=(row.get("location") or "Bengaluru").strip(),
                territory=(row.get("territory") or "").strip() or None,
                lead_source=(row.get("lead_source") or "CRM & External Applications").strip(),
                business_requirements=(row.get("business_requirements") or "").strip() or None,
                consent_status=(row.get("consent_status") or "Opted In").strip(),
                preferred_channel=(row.get("preferred_channel") or "Email").strip(),
                notes=(row.get("notes") or "").strip() or None,
                auto_assign=auto_assign,
                ignore_duplicate_warning=False,
            )
            res = _create_lead_record(db, payload, current_user, enforce_duplicate_block=True)
            created.append(res["lead_code"])
        except HTTPException as exc:
            if exc.status_code == 409:
                skipped_duplicates.append({"row": idx, "email": row.get("email"), "reason": "Duplicate"})
            else:
                errors.append({"row": idx, "error": str(exc.detail)})
        except Exception as exc:
            errors.append({"row": idx, "error": str(exc)})

    return {
        "created_count": len(created),
        "created_codes": created,
        "skipped_duplicates": skipped_duplicates,
        "errors": errors,
    }


@router.post("/ingest", status_code=status.HTTP_201_CREATED)
def external_crm_webhook_ingest(
    payload: LeadCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Omnichannel CRM / Webform / Event ingestion endpoint."""
    return _create_lead_record(db, payload, current_user, enforce_duplicate_block=not payload.ignore_duplicate_warning)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_lead(
    payload: LeadCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return _create_lead_record(db, payload, current_user, enforce_duplicate_block=True)


@router.get("/export/csv")
def export_leads_csv(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Lead).filter(Lead.is_merged == False)  # noqa: E712
    if current_user.role == "rep" and current_user.representative_profile:
        q = q.filter(Lead.assigned_rep_id == current_user.representative_profile.id)

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Lead Code", "Type", "Contact Name", "Email", "Phone", "Organization",
        "Org Type", "Specialty", "Product Interest", "Est Value", "Intent",
        "Territory", "Source", "Score", "ML Win Prob %", "Priority", "Status",
        "Assigned Rep", "Consent",
    ])
    for l in q.all():
        writer.writerow([
            l.lead_code, l.lead_type, l.contact_name, l.email, l.phone, l.organization_name,
            l.organization_type, l.specialty, l.product_interest, l.estimated_value,
            l.purchase_intent, l.territory, l.lead_source, l.score,
            l.ml_conversion_probability, l.priority, l.status,
            l.assigned_rep.name if l.assigned_rep else "Unassigned", l.consent_status,
        ])
    log_audit(db, "EXPORT_CSV", "Lead", "Exported leads CSV", user=current_user)
    db.commit()
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=pharmalead_leads.csv"},
    )


@router.get("/{lead_id}")
def get_lead_detail(
    lead_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    _ensure_lead_access(current_user, lead)

    duplicates = find_potential_duplicates(
        db,
        email=lead.email,
        phone=lead.phone,
        contact_name=lead.contact_name,
        organization_name=lead.organization_name,
        exclude_lead_id=lead.id,
    )
    data = _serialize_lead(lead)
    data["activities"] = [
        {
            "id": a.id,
            "activity_type": a.activity_type,
            "description": a.description,
            "actor_name": a.actor_name,
            "created_at": a.created_at,
        }
        for a in sorted(lead.activities, key=lambda x: x.created_at, reverse=True)
    ]
    data["followups"] = [
        {
            "id": f.id,
            "title": f.title,
            "channel": f.channel,
            "due_date": f.due_date,
            "status": f.status,
            "notes": f.notes,
            "completed_at": f.completed_at,
        }
        for f in sorted(lead.followups, key=lambda x: x.due_date)
    ]
    data["assignment_history"] = [
        {
            "id": asg.id,
            "rep_id": asg.rep_id,
            "rep_name": asg.rep.name if asg.rep else None,
            "match_score": asg.match_score,
            "reason": asg.reason,
            "assignment_type": asg.assignment_type,
            "is_active": asg.is_active,
            "assigned_at": asg.assigned_at,
        }
        for asg in sorted(lead.assignments, key=lambda x: x.assigned_at, reverse=True)
    ]
    data["potential_duplicates"] = duplicates
    return data


@router.patch("/{lead_id}")
def update_lead(
    lead_id: int,
    payload: LeadUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    _ensure_lead_access(current_user, lead)

    updates = payload.model_dump(exclude_unset=True)
    old_status = lead.status
    for k, v in updates.items():
        setattr(lead, k, v)

    score_lead(db, lead)
    if "status" in updates and updates["status"] != old_status:
        log_lead_activity(db, lead.id, "StatusChanged", f"Status updated from '{old_status}' to '{lead.status}'.", user=current_user)
    else:
        log_lead_activity(db, lead.id, "Enriched", "Lead details updated and AI score recalculated.", user=current_user)

    log_audit(db, "UPDATE_LEAD", "Lead", f"Updated {lead.lead_code}", entity_id=lead.id, user=current_user)
    db.commit()
    db.refresh(lead)
    return _serialize_lead(lead)


@router.delete("/{lead_id}")
def delete_lead(
    lead_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    if lead.assigned_rep_id:
        rep = db.query(SalesRepresentative).filter(SalesRepresentative.id == lead.assigned_rep_id).first()
        if rep and rep.current_workload > 0:
            rep.current_workload -= 1
    code = lead.lead_code
    db.delete(lead)
    log_audit(db, "DELETE_LEAD", "Lead", f"Deleted lead {code}", entity_id=lead_id, user=current_user)
    db.commit()
    return {"message": f"Lead {code} deleted."}


@router.post("/{lead_id}/rescore")
def rescore_single_lead(
    lead_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    _ensure_lead_access(current_user, lead)
    score_lead(db, lead)
    log_lead_activity(db, lead.id, "Scored", f"Recalculated AI score: {lead.score}/100 ({lead.priority}).", user=current_user)
    db.commit()
    db.refresh(lead)
    return _serialize_lead(lead)


@router.post("/{lead_id}/activities")
def add_lead_activity(
    lead_id: int,
    payload: ActivityCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    _ensure_lead_access(current_user, lead)
    log_lead_activity(db, lead.id, payload.activity_type, payload.description, user=current_user)
    db.commit()
    return {"message": "Activity logged."}


@router.post("/{lead_id}/followups")
def create_followup(
    lead_id: int,
    payload: FollowUpCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    _ensure_lead_access(current_user, lead)

    rep_id = lead.assigned_rep_id or (current_user.representative_profile.id if current_user.representative_profile else None)
    fu = FollowUp(
        lead_id=lead.id,
        opportunity_id=payload.opportunity_id,
        rep_id=rep_id,
        channel=payload.channel,
        title=payload.title,
        due_date=payload.due_date,
        notes=payload.notes,
        status="Pending",
    )
    db.add(fu)
    log_lead_activity(db, lead.id, "FollowUpScheduled", f"Scheduled {payload.channel} follow-up: {payload.title}", user=current_user)
    db.commit()
    db.refresh(fu)
    return {"id": fu.id, "title": fu.title, "channel": fu.channel, "due_date": fu.due_date, "status": fu.status}


@router.patch("/followups/{followup_id}")
def update_followup_status(
    followup_id: int,
    payload: FollowUpUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    fu = db.query(FollowUp).filter(FollowUp.id == followup_id).first()
    if not fu:
        raise HTTPException(status_code=404, detail="Follow-up not found")
    _ensure_lead_access(current_user, fu.lead)
    fu.status = payload.status
    if payload.notes is not None:
        fu.notes = payload.notes
    if payload.status == "Completed":
        fu.completed_at = datetime.now(timezone.utc)
        log_lead_activity(db, fu.lead_id, "FollowUpCompleted", f"Completed follow-up: {fu.title}", user=current_user)
    db.commit()
    return {"id": fu.id, "status": fu.status}
