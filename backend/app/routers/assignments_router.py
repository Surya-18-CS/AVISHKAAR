from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc
from sqlalchemy.orm import Session

from ..auth import get_current_user, require_roles
from ..database import get_db
from ..models import Assignment, Lead, SalesRepresentative, User
from ..schemas import ManualAssignRequest, RepUpdate
from ..services.audit_service import create_notification, log_audit
from ..services.assignment_engine import (
    assign_all_high_priority_leads,
    assign_lead_to_rep,
    auto_assign_lead,
    evaluate_rep_candidates,
    reassign_on_leave_rep_leads,
)

router = APIRouter(
    tags=["Assignments & Representatives"],
    dependencies=[Depends(require_roles("admin", "manager", "rep"))],
)


@router.get("/representatives")
def list_representatives(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    reps = db.query(SalesRepresentative).order_by(SalesRepresentative.name).all()
    return [
        {
            "id": r.id,
            "user_id": r.user_id,
            "name": r.name,
            "email": r.email,
            "phone": r.phone,
            "city": r.user.city if r.user else None,
            "territory": r.territory,
            "specializations": r.specializations,
            "segment_expertise": r.segment_expertise,
            "max_capacity": r.max_capacity,
            "current_workload": r.current_workload,
            "availability": r.availability,
            "win_rate": r.win_rate,
            "avg_response_hours": r.avg_response_hours,
            "utilization_pct": round((r.current_workload / max(1, r.max_capacity)) * 100.0, 1),
        }
        for r in reps
    ]


@router.patch("/representatives/{rep_id}")
def update_representative(
    rep_id: int,
    payload: RepUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    rep = db.query(SalesRepresentative).filter(SalesRepresentative.id == rep_id).first()
    if not rep:
        raise HTTPException(status_code=404, detail="Representative not found")
    prev_avail = rep.availability
    updates = payload.model_dump(exclude_unset=True)
    updates.pop("auto_reassign_on_leave", None)
    for k, v in updates.items():
        setattr(rep, k, v)
    db.flush()

    handover = {"reassigned": [], "unassigned": []}
    if rep.availability == "On Leave" and prev_avail != "On Leave":
        handover = reassign_on_leave_rep_leads(
            db, rep, assigned_by=current_user, high_priority_only=False
        )
        log_audit(
            db,
            "REP_MARKED_ON_LEAVE",
            "SalesRepresentative",
            (
                f"{rep.name} marked On Leave; {len(handover['reassigned'])} lead(s) were reassigned "
                f"and {len(handover['unassigned'])} need review."
            ),
            entity_id=rep.id,
            user=current_user,
        )
        create_notification(
            db,
            title=f"Representative on leave: {rep.name}",
            message=(
                f"{len(handover['reassigned'])} open lead(s) were reassigned; "
                f"{len(handover['unassigned'])} remain unassigned for review."
            ),
            category="Assignment",
            target_role="admin",
        )

    db.commit()
    db.refresh(rep)
    return {
        "message": "Representative updated",
        "id": rep.id,
        "availability": rep.availability,
        "reassigned_leads": handover["reassigned"],
        "reassigned_high_priority_leads": [
            item for item in handover["reassigned"] if item["priority"] == "High"
        ],
        "unassigned_leads": handover["unassigned"],
    }


@router.post("/assignments/assign-high-priority")
def bulk_assign_high_priority(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    result = assign_all_high_priority_leads(db, assigned_by=current_user)
    db.commit()
    return result


@router.get("/assignments/recommendations/{lead_id}")
def get_assignment_recommendations(
    lead_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    return {
        "lead_id": lead.id,
        "lead_code": lead.lead_code,
        "organization_name": lead.organization_name,
        "territory": lead.territory,
        "specialty": lead.specialty,
        "candidates": evaluate_rep_candidates(db, lead),
    }


@router.post("/assignments/auto/{lead_id}")
def auto_assign(
    lead_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    record = auto_assign_lead(db, lead, assigned_by=current_user)
    if not record:
        raise HTTPException(status_code=400, detail="No available representatives found.")
    db.commit()
    return {
        "message": "Lead auto-assigned successfully",
        "lead_id": lead.id,
        "rep_id": record.rep_id,
        "match_score": record.match_score,
        "reason": record.reason,
        "selection_source": record.reason.partition(":")[0],
    }


@router.post("/assignments/manual")
def manual_assign(
    payload: ManualAssignRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    lead = db.query(Lead).filter(Lead.id == payload.lead_id).first()
    rep = db.query(SalesRepresentative).filter(SalesRepresentative.id == payload.rep_id).first()
    if not lead or not rep:
        raise HTTPException(status_code=404, detail="Lead or Representative not found")
    if rep.availability == "On Leave" or (rep.user and not rep.user.is_active):
        raise HTTPException(status_code=409, detail="Cannot assign leads to an unavailable representative.")
    if lead.assigned_rep_id != rep.id and rep.current_workload >= rep.max_capacity:
        raise HTTPException(status_code=409, detail="Representative has reached workload capacity.")

    candidates = evaluate_rep_candidates(db, lead)
    matched = next((c for c in candidates if c["rep_id"] == rep.id), None)
    match_score = matched["match_score"] if matched else 50.0
    reason = payload.reason or (matched["reason_summary"] if matched else f"Manual assignment to {rep.name}")
    assignment_type = "Reassigned" if lead.assigned_rep_id and lead.assigned_rep_id != rep.id else "Manual"

    record = assign_lead_to_rep(
        db,
        lead=lead,
        rep=rep,
        match_score=match_score,
        reason=reason,
        assignment_type=assignment_type,
        assigned_by=current_user,
    )
    db.commit()
    return {
        "message": f"Lead assigned to {rep.name}",
        "assignment_id": record.id,
        "match_score": record.match_score,
        "reason": record.reason,
    }


@router.get("/assignments/history")
def assignment_history(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Assignment).order_by(desc(Assignment.assigned_at))
    if current_user.role == "rep" and current_user.representative_profile:
        q = q.filter(Assignment.rep_id == current_user.representative_profile.id)

    assignments = q.limit(100).all()
    lead_ids = {assignment.lead_id for assignment in assignments}
    previous_rep_by_assignment = {}
    if lead_ids:
        lead_history = (
            db.query(Assignment)
            .filter(Assignment.lead_id.in_(lead_ids))
            .order_by(Assignment.lead_id, Assignment.id)
            .all()
        )
        last_rep_by_lead = {}
        for item in lead_history:
            previous_rep_by_assignment[item.id] = last_rep_by_lead.get(item.lead_id)
            last_rep_by_lead[item.lead_id] = item.rep.name if item.rep else None

    return [
        {
            "id": a.id,
            "lead_id": a.lead_id,
            "lead_code": a.lead.lead_code if a.lead else None,
            "organization_name": a.lead.organization_name if a.lead else None,
            "lead_location": a.lead.location if a.lead else None,
            "priority": a.lead.priority if a.lead else None,
            "previous_rep_name": previous_rep_by_assignment.get(a.id),
            "specialty": a.lead.specialty if a.lead else None,
            "territory": a.lead.territory if a.lead else None,
            "rep_id": a.rep_id,
            "rep_name": a.rep.name if a.rep else None,
            "match_score": a.match_score,
            "reason": a.reason,
            "assignment_type": a.assignment_type,
            "is_active": a.is_active,
            "assigned_at": a.assigned_at,
        }
        for a in assignments
    ]
