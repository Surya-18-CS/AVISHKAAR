import csv
import io
from collections import defaultdict
from datetime import datetime, timezone
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy import desc
from sqlalchemy.orm import Session

from ..auth import get_current_user, require_roles
from ..database import get_db
from ..models import FollowUp, Lead, LeadActivity, Opportunity, SalesRepresentative, User

router = APIRouter(
    prefix="/analytics",
    tags=["Analytics & Dashboard"],
    dependencies=[Depends(require_roles("admin", "manager", "rep"))],
)


def _aware(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


@router.get("/dashboard")
def dashboard_metrics(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    lead_q = db.query(Lead).filter(Lead.is_merged == False)  # noqa: E712
    opp_q = db.query(Opportunity)
    fu_q = db.query(FollowUp)

    if current_user.role == "rep" and current_user.representative_profile:
        rep_id = current_user.representative_profile.id
        lead_q = lead_q.filter(Lead.assigned_rep_id == rep_id)
        opp_q = opp_q.filter(Opportunity.rep_id == rep_id)
        fu_q = fu_q.filter(FollowUp.rep_id == rep_id)

    leads = lead_q.all()
    opps = opp_q.all()
    followups = fu_q.order_by(FollowUp.due_date).all()
    reps = db.query(SalesRepresentative).all()

    total_leads = len(leads)
    qualified_leads = sum(1 for l in leads if l.qualification_status == "Qualified" or l.status in ("Qualified", "Converted"))
    unqualified_leads = sum(1 for l in leads if l.qualification_status == "Unqualified" or l.status == "Unqualified")
    high_priority_leads = sum(1 for l in leads if l.priority == "High")
    pending_assignments = sum(1 for l in leads if l.assigned_rep_id is None and l.status not in ("Unqualified", "Archived"))
    opportunities_created = len(opps)
    won_opps = sum(1 for o in opps if o.stage == "Closed Won")
    conversion_rate = round((opportunities_created / total_leads) * 100.0, 1) if total_leads else 0.0

    # Average assignment time in hours
    assign_hours = []
    for l in leads:
        if l.assigned_at and l.created_at:
            diff = (_aware(l.assigned_at) - _aware(l.created_at)).total_seconds() / 3600.0
            if diff >= 0:
                assign_hours.append(diff)
    avg_assignment_hours = round(sum(assign_hours) / len(assign_hours), 1) if assign_hours else 0.0

    # Average lead-to-opportunity conversion time (days)
    conv_days = []
    for o in opps:
        if o.lead and o.lead.created_at and o.created_at:
            diff = (_aware(o.created_at) - _aware(o.lead.created_at)).total_seconds() / 86400.0
            if diff >= 0:
                conv_days.append(diff)
    avg_conversion_days = round(sum(conv_days) / len(conv_days), 1) if conv_days else 0.0

    now = datetime.now(timezone.utc)
    stalled_opps = []
    total_pipeline_value = 0.0
    expected_pipeline_value = 0.0
    for o in opps:
        if o.stage not in ("Closed Lost",):
            total_pipeline_value += o.estimated_value
            expected_pipeline_value += o.estimated_value * (o.win_probability / 100.0)
        last_act = _aware(o.last_activity_at)
        days_inactive = (now - last_act).days if last_act else 0
        if (o.is_stalled or days_inactive >= 7) and o.stage not in ("Closed Won", "Closed Lost"):
            stalled_opps.append({
                "id": o.id,
                "opp_code": o.opp_code,
                "title": o.title,
                "stage": o.stage,
                "days_inactive": days_inactive,
                "estimated_value": o.estimated_value,
                "rep_name": o.rep.name if o.rep else "Unassigned",
            })

    # Distributions
    status_counts = defaultdict(int)
    priority_counts = defaultdict(int)
    source_stats = defaultdict(lambda: {"count": 0, "score_sum": 0.0, "converted": 0})
    territory_stats = defaultdict(lambda: {"leads": 0, "qualified": 0, "pipeline_value": 0.0})
    monthly_counts = defaultdict(int)

    for l in leads:
        status_counts[l.status] += 1
        priority_counts[l.priority] += 1
        source_stats[l.lead_source]["count"] += 1
        source_stats[l.lead_source]["score_sum"] += l.score
        if l.status == "Converted":
            source_stats[l.lead_source]["converted"] += 1
        territory_stats[l.territory]["leads"] += 1
        if l.qualification_status == "Qualified" or l.status in ("Qualified", "Converted"):
            territory_stats[l.territory]["qualified"] += 1
        territory_stats[l.territory]["pipeline_value"] += l.estimated_value
        if l.created_at:
            monthly_counts[l.created_at.strftime("%Y-%m")] += 1

    lead_status_chart = [{"name": k, "value": v} for k, v in status_counts.items()]
    priority_chart = [
        {"name": p, "value": priority_counts.get(p, 0)}
        for p in ("High", "Medium", "Low")
    ]
    lead_source_chart = [
        {
            "source": src,
            "leads": st["count"],
            "avg_score": round(st["score_sum"] / st["count"], 1) if st["count"] else 0,
            "converted": st["converted"],
        }
        for src, st in source_stats.items()
    ]
    territory_chart = [
        {
            "territory": t,
            "leads": st["leads"],
            "qualified": st["qualified"],
            "pipeline_lakhs": round(st["pipeline_value"] / 100000.0, 1),
        }
        for t, st in territory_stats.items()
    ]
    monthly_chart = [
        {"month": m, "leads": c} for m, c in sorted(monthly_counts.items())
    ]

    rep_performance = [
        {
            "id": r.id,
            "name": r.name,
            "territory": r.territory,
            "current_workload": r.current_workload,
            "max_capacity": r.max_capacity,
            "win_rate": r.win_rate,
            "availability": r.availability,
        }
        for r in reps
    ]

    # Immediate attention leads (high priority & unassigned or New)
    immediate_attention = [
        {
            "id": l.id,
            "lead_code": l.lead_code,
            "organization_name": l.organization_name,
            "contact_name": l.contact_name,
            "specialty": l.specialty,
            "score": l.score,
            "priority": l.priority,
            "status": l.status,
            "assigned_rep_name": l.assigned_rep.name if l.assigned_rep else None,
        }
        for l in sorted(leads, key=lambda x: x.score, reverse=True)
        if (l.priority == "High" and (l.assigned_rep_id is None or l.status == "New"))
    ][:6]

    recent_activities = [
        {
            "id": a.id,
            "lead_id": a.lead_id,
            "lead_code": a.lead.lead_code if a.lead else None,
            "activity_type": a.activity_type,
            "description": a.description,
            "actor_name": a.actor_name,
            "created_at": a.created_at,
        }
        for a in db.query(LeadActivity).order_by(desc(LeadActivity.created_at)).limit(10).all()
    ]

    pending_followups = [
        {
            "id": f.id,
            "lead_id": f.lead_id,
            "lead_code": f.lead.lead_code if f.lead else None,
            "organization_name": f.lead.organization_name if f.lead else None,
            "title": f.title,
            "channel": f.channel,
            "due_date": f.due_date,
            "status": "Overdue" if (_aware(f.due_date) < now and f.status == "Pending") else f.status,
        }
        for f in followups
        if f.status != "Completed"
    ][:8]

    return {
        "kpis": {
            "total_leads": total_leads,
            "qualified_leads": qualified_leads,
            "unqualified_leads": unqualified_leads,
            "high_priority_leads": high_priority_leads,
            "pending_assignments": pending_assignments,
            "avg_assignment_hours": avg_assignment_hours,
            "opportunities_created": opportunities_created,
            "won_opportunities": won_opps,
            "conversion_rate": conversion_rate,
            "avg_conversion_days": avg_conversion_days,
            "total_pipeline_value": round(total_pipeline_value, 2),
            "expected_pipeline_value": round(expected_pipeline_value, 2),
            "stalled_opportunities_count": len(stalled_opps),
        },
        "charts": {
            "lead_status": lead_status_chart,
            "priority_distribution": priority_chart,
            "lead_source": lead_source_chart,
            "territory_performance": territory_chart,
            "monthly_generation": monthly_chart,
            "rep_performance": rep_performance,
        },
        "immediate_attention": immediate_attention,
        "stalled_opportunities": stalled_opps,
        "recent_activities": recent_activities,
        "pending_followups": pending_followups,
    }


@router.get("/reports")
def analytics_reports(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dash = dashboard_metrics(db=db, current_user=current_user)
    opps = db.query(Opportunity).all()
    stage_funnel = defaultdict(lambda: {"count": 0, "value": 0.0})
    for o in opps:
        stage_funnel[o.stage]["count"] += 1
        stage_funnel[o.stage]["value"] += o.estimated_value

    funnel_order = ["Discovery", "Scientific Demo", "Proposal / Quote", "Negotiation", "Closed Won", "Closed Lost"]
    dash["stage_funnel"] = [
        {
            "stage": s,
            "count": stage_funnel[s]["count"],
            "value_lakhs": round(stage_funnel[s]["value"] / 100000.0, 1),
        }
        for s in funnel_order
    ]
    return dash


@router.get("/export/csv")
def export_analytics_csv(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dash = dashboard_metrics(db=db, current_user=current_user)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Metric", "Value"])
    for k, v in dash["kpis"].items():
        writer.writerow([k, v])
    writer.writerow([])
    writer.writerow(["Territory", "Leads", "Qualified", "Pipeline (INR Lakhs)"])
    for row in dash["charts"]["territory_performance"]:
        writer.writerow([row["territory"], row["leads"], row["qualified"], row["pipeline_lakhs"]])
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=pharmalead_analytics_report.csv"},
    )
