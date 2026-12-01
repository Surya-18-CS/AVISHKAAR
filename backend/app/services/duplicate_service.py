import re
from typing import Dict, List, Optional
from sqlalchemy.orm import Session

from ..models import Lead, User
from .audit_service import log_audit, log_lead_activity


def normalize_phone(phone: Optional[str]) -> str:
    if not phone:
        return ""
    digits = re.sub(r"\D", "", phone)
    return digits[-10:] if len(digits) >= 10 else digits


def normalize_text(value: Optional[str]) -> str:
    if not value:
        return ""
    return re.sub(r"\s+", " ", value.strip().lower())


def find_potential_duplicates(
    db: Session,
    email: Optional[str] = None,
    phone: Optional[str] = None,
    contact_name: Optional[str] = None,
    organization_name: Optional[str] = None,
    exclude_lead_id: Optional[int] = None,
) -> List[Dict]:
    """Detect duplicates by email, normalized phone, or organization + contact name."""
    candidates = db.query(Lead).filter(Lead.is_merged == False).all()  # noqa: E712
    norm_email = normalize_text(email)
    norm_phone = normalize_phone(phone)
    norm_contact = normalize_text(contact_name)
    norm_org = normalize_text(organization_name)

    matches = []
    for lead in candidates:
        if exclude_lead_id and lead.id == exclude_lead_id:
            continue
        reasons = []
        if norm_email and normalize_text(lead.email) == norm_email:
            reasons.append("Exact email match")
        if norm_phone and normalize_phone(lead.phone) == norm_phone:
            reasons.append("Phone number match")
        if (
            norm_org
            and norm_contact
            and normalize_text(lead.organization_name) == norm_org
            and normalize_text(lead.contact_name) == norm_contact
        ):
            reasons.append("Same contact & organization")

        if reasons:
            matches.append(
                {
                    "id": lead.id,
                    "lead_code": lead.lead_code,
                    "contact_name": lead.contact_name,
                    "email": lead.email,
                    "phone": lead.phone,
                    "organization_name": lead.organization_name,
                    "status": lead.status,
                    "score": lead.score,
                    "assigned_rep_id": lead.assigned_rep_id,
                    "match_reasons": reasons,
                }
            )
    return matches


def merge_duplicate_leads(
    db: Session,
    master_lead_id: int,
    duplicate_lead_ids: List[int],
    user: Optional[User] = None,
) -> Lead:
    """Consolidate duplicate leads into one master record to prevent multi-rep collisions."""
    master = db.query(Lead).filter(Lead.id == master_lead_id).first()
    if not master:
        raise ValueError("Master lead not found")

    merged_codes = []
    combined_notes = [master.notes] if master.notes else []
    signals = dict(master.engagement_signals or {})

    for dup_id in duplicate_lead_ids:
        if dup_id == master_lead_id:
            continue
        dup = db.query(Lead).filter(Lead.id == dup_id).first()
        if not dup or dup.is_merged:
            continue

        merged_codes.append(dup.lead_code)
        if dup.notes:
            combined_notes.append(f"[Merged from {dup.lead_code}]: {dup.notes}")
        if dup.business_requirements and (
            not master.business_requirements
            or dup.business_requirements not in master.business_requirements
        ):
            master.business_requirements = (
                f"{master.business_requirements or ''}\n[Merged {dup.lead_code}]: {dup.business_requirements}".strip()
            )

        dup_signals = dup.engagement_signals or {}
        signals["website_visits"] = int(signals.get("website_visits", 0)) + int(dup_signals.get("website_visits", 0))
        signals["brochure_downloads"] = int(signals.get("brochure_downloads", 0)) + int(dup_signals.get("brochure_downloads", 0))
        signals["prior_inquiries"] = int(signals.get("prior_inquiries", 0)) + int(dup_signals.get("prior_inquiries", 0)) + 1
        signals["webinar_attended"] = bool(signals.get("webinar_attended") or dup_signals.get("webinar_attended"))

        if dup.estimated_value > master.estimated_value:
            master.estimated_value = dup.estimated_value

        # Re-link followups and mark duplicate merged
        for fu in dup.followups:
            fu.lead_id = master.id
        for act in dup.activities:
            act.lead_id = master.id
        for assign in dup.assignments:
            assign.is_active = False

        dup.is_merged = True
        dup.duplicate_of_id = master.id
        dup.status = "Archived"
        dup.assigned_rep_id = None

    master.notes = "\n".join(combined_notes)
    master.engagement_signals = signals

    if merged_codes:
        desc = f"Consolidated duplicate leads ({', '.join(merged_codes)}) into master record {master.lead_code}."
        log_lead_activity(db, master.id, "Merged", desc, user=user)
        log_audit(db, "MERGE_LEADS", "Lead", desc, entity_id=master.id, user=user)

    db.commit()
    db.refresh(master)
    return master
