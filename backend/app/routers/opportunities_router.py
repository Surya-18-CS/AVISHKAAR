import csv
import io
import uuid
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy import desc
from sqlalchemy.orm import Session

from ..auth import get_current_user, require_roles
from ..database import get_db
from ..models import Lead, Opportunity, User
from ..schemas import OpportunityCreate, OpportunityUpdate
from ..services.audit_service import create_notification, log_audit, log_lead_activity

router = APIRouter(
    prefix="/opportunities",
    tags=["Opportunities"],
    dependencies=[Depends(require_roles("admin", "manager", "rep"))],
)

STAGE_PROBABILITY = {
    "Discovery": 30.0,
    "Scientific Demo": 50.0,
    "Proposal / Quote": 70.0,
    "Negotiation": 85.0,
    "Closed Won": 100.0,
    "Closed Lost": 0.0,
}


def _serialize_opp(opp: Opportunity):
    now = datetime.now(timezone.utc)
    last_act = opp.last_activity_at
    if last_act and last_act.tzinfo is None:
        last_act = last_act.replace(tzinfo=timezone.utc)
    days_inactive = (now - last_act).days if last_act else 0
    is_stalled = opp.is_stalled or (
        opp.stage not in ("Closed Won", "Closed Lost") and days_inactive >= 7
    )
    return {
        "id": opp.id,
        "opp_code": opp.opp_code,
        "title": opp.title,
        "lead_id": opp.lead_id,
        "lead_code": opp.lead.lead_code if opp.lead else None,
        "organization_name": opp.lead.organization_name if opp.lead else None,
        "specialty": opp.lead.specialty if opp.lead else None,
        "territory": opp.lead.territory if opp.lead else None,
        "rep_id": opp.rep_id,
        "rep_name": opp.rep.name if opp.rep else "Unassigned",
        "stage": opp.stage,
        "estimated_value": opp.estimated_value,
        "weighted_value": round(opp.estimated_value * (opp.win_probability / 100.0), 2),
        "win_probability": opp.win_probability,
        "expected_close_date": opp.expected_close_date,
        "risk_flags": opp.risk_flags or [],
        "is_stalled": is_stalled,
        "days_inactive": days_inactive,
        "next_step": opp.next_step,
        "last_activity_at": opp.last_activity_at,
        "closed_at": opp.closed_at,
        "created_at": opp.created_at,
    }


@router.get("")
def list_opportunities(
    stage: str | None = None,
    stalled_only: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Opportunity).order_by(desc(Opportunity.created_at))
    if current_user.role == "rep" and current_user.representative_profile:
        q = q.filter(Opportunity.rep_id == current_user.representative_profile.id)
    if stage:
        q = q.filter(Opportunity.stage == stage)

    items = [_serialize_opp(o) for o in q.all()]
    if stalled_only:
        items = [i for i in items if i["is_stalled"]]
    return items


@router.post("", status_code=status.HTTP_201_CREATED)
def create_opportunity(
    payload: OpportunityCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    lead = db.query(Lead).filter(Lead.id == payload.lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    if current_user.role == "rep":
        rep = current_user.representative_profile
        if not rep or lead.assigned_rep_id != rep.id:
            raise HTTPException(status_code=403, detail="Not authorized for this lead")

    existing = db.query(Opportunity).filter(Opportunity.lead_id == lead.id).first()
    if existing:
        raise HTTPException(status_code=409, detail="Opportunity already exists for this lead.")

    opp_code = f"OPP-{db.query(Opportunity).count() + 501}-{uuid.uuid4().hex[:3].upper()}"
    stage = payload.stage or "Discovery"
    win_prob = max(lead.ml_conversion_probability or 45.0, STAGE_PROBABILITY.get(stage, 40.0))

    opp = Opportunity(
        opp_code=opp_code,
        title=payload.title or f"{lead.organization_name} – {lead.product_interest}",
        lead_id=lead.id,
        organization_id=lead.organization_id,
        rep_id=lead.assigned_rep_id,
        stage=stage,
        estimated_value=payload.estimated_value if payload.estimated_value is not None else lead.estimated_value,
        win_probability=round(win_prob, 1),
        expected_close_date=payload.expected_close_date or (datetime.now(timezone.utc) + timedelta(days=30)),
        next_step=payload.next_step or f"Conduct {lead.specialty} scientific review & commercial proposal",
        risk_flags=[] if lead.consent_status == "Opted In" else ["Missing Opted-In Consent"],
    )
    lead.status = "Converted"
    db.add(opp)
    log_lead_activity(db, lead.id, "OpportunityCreated", f"Converted to Opportunity {opp_code} at stage '{stage}'.", user=current_user)
    log_audit(db, "CREATE_OPPORTUNITY", "Opportunity", f"Created {opp_code} from {lead.lead_code}", user=current_user)
    db.commit()
    db.refresh(opp)
    return _serialize_opp(opp)


@router.patch("/{opp_id}")
def update_opportunity(
    opp_id: int,
    payload: OpportunityUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    opp = db.query(Opportunity).filter(Opportunity.id == opp_id).first()
    if not opp:
        raise HTTPException(status_code=404, detail="Opportunity not found")
    if current_user.role == "rep":
        rep = current_user.representative_profile
        if not rep or opp.rep_id != rep.id:
            raise HTTPException(status_code=403, detail="Not authorized for this opportunity")

    updates = payload.model_dump(exclude_unset=True)
    if "stage" in updates:
        opp.stage = updates["stage"]
        if "win_probability" not in updates:
            opp.win_probability = STAGE_PROBABILITY.get(opp.stage, opp.win_probability)
        if opp.stage in ("Closed Won", "Closed Lost"):
            opp.closed_at = datetime.now(timezone.utc)
            opp.is_stalled = False
    for k, v in updates.items():
        if k != "stage":
            setattr(opp, k, v)
    opp.last_activity_at = datetime.now(timezone.utc)
    if opp.stage not in ("Closed Won", "Closed Lost"):
        opp.is_stalled = False

    log_lead_activity(db, opp.lead_id, "OpportunityUpdated", f"Opportunity {opp.opp_code} moved to '{opp.stage}' ({opp.win_probability}% win prob).", user=current_user)
    if opp.stage == "Closed Won":
        create_notification(
            db,
            title=f"Deal Closed Won: {opp.title}",
            message=f"{opp.opp_code} closed won for INR {opp.estimated_value:,.0f}!",
            category="System",
            target_role="manager",
            related_lead_id=opp.lead_id,
        )
    db.commit()
    db.refresh(opp)
    return _serialize_opp(opp)


@router.get("/export/csv")
def export_opportunities_csv(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Opportunity)
    if current_user.role == "rep" and current_user.representative_profile:
        q = q.filter(Opportunity.rep_id == current_user.representative_profile.id)

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Opp Code", "Title", "Organization", "Territory", "Rep", "Stage", "Est Value", "Win Prob %", "Stalled"])
    for o in q.all():
        s = _serialize_opp(o)
        writer.writerow([
            s["opp_code"], s["title"], s["organization_name"], s["territory"],
            s["rep_name"], s["stage"], s["estimated_value"], s["win_probability"], s["is_stalled"],
        ])
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=pharmalead_opportunities.csv"},
    )
