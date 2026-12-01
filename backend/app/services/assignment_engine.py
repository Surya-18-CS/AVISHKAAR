from datetime import datetime, timezone
import math
import re
from typing import Dict, List, Optional
from sqlalchemy import case, or_
from sqlalchemy.orm import Session

from ..models import Assignment, Lead, Organization, SalesRepresentative, User
from .audit_service import create_notification, log_audit, log_lead_activity
from .assignment_ai import choose_representative_keys


CITY_COORDINATES = {
    "bengaluru": (12.9716, 77.5946),
    "bhadravathi": (13.8485, 75.7050),
    "chennai": (13.0827, 80.2707),
    "delhi": (28.6139, 77.2090),
    "hyderabad": (17.3850, 78.4867),
    "kolkata": (22.5726, 88.3639),
    "mumbai": (19.0760, 72.8777),
    "mysuru": (12.2958, 76.6394),
    "pune": (18.5204, 73.8567),
    "sagar": (14.1670, 75.0290),
    "shivamogga": (13.9299, 75.5681),
    "thirthahalli": (13.6880, 75.2450),
}
CITY_ALIASES = {
    "bangalore": "bengaluru",
    "bhadravati": "bhadravathi",
    "shimoga": "shivamogga",
    "mysore": "mysuru",
    "new delhi": "delhi",
}


def _location_coordinates(location: str):
    normalized = re.sub(r"[^a-z0-9]+", " ", (location or "").lower()).strip()
    for alias, city in CITY_ALIASES.items():
        normalized = re.sub(rf"\b{re.escape(alias)}\b", city, normalized)
    padded = f" {normalized} "
    for city in sorted(CITY_COORDINATES, key=len, reverse=True):
        if f" {city} " in padded:
            return CITY_COORDINATES[city]
    return None


def representative_distance_km(location: str, rep: SalesRepresentative) -> Optional[float]:
    rep_user = rep.user
    rep_location = (
        (rep_user.city or rep_user.locality) if rep_user else None
    ) or rep.territory
    lead_coordinates = _location_coordinates(location)
    rep_coordinates = _location_coordinates(rep_location)
    if lead_coordinates is None or rep_coordinates is None:
        return None

    lat1, lon1 = map(math.radians, lead_coordinates)
    lat2, lon2 = map(math.radians, rep_coordinates)
    lat_delta, lon_delta = lat2 - lat1, lon2 - lon1
    haversine = (
        math.sin(lat_delta / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(lon_delta / 2) ** 2
    )
    return 6371 * 2 * math.asin(math.sqrt(haversine))


def evaluate_rep_candidates(db: Session, lead: Lead) -> List[Dict]:
    """Rank sales representatives using territory, therapeutic expertise, segment, workload, relationship & performance."""
    reps = (
        db.query(SalesRepresentative)
        .outerjoin(User, SalesRepresentative.user_id == User.id)
        .filter(or_(SalesRepresentative.user_id.is_(None), User.is_active.is_(True)))
        .all()
    )
    org = None
    if lead.organization_id:
        org = db.query(Organization).filter(Organization.id == lead.organization_id).first()

    # Prevent recommending a rep who was already assigned to a duplicate/merged sibling or active same-org lead
    same_org_rep_ids = {
        r[0]
        for r in db.query(Lead.assigned_rep_id)
        .filter(
            Lead.organization_name == lead.organization_name,
            Lead.id != lead.id,
            Lead.assigned_rep_id.isnot(None),
            Lead.is_merged == False,  # noqa: E712
        )
        .all()
    }

    on_leave_territories = {
        r.territory.lower() for r in reps if r.availability == "On Leave"
    }

    ranked = []
    for rep in reps:
        if rep.availability == "On Leave" or rep.current_workload >= rep.max_capacity:
            continue

        score = 0.0
        reasons = []

        # Prefer measured nearby cities; use territory zones when coordinates are unavailable.
        distance_km = representative_distance_km(
            f"{lead.location} {lead.territory}",
            rep,
        )
        if distance_km is not None:
            if distance_km <= 30:
                geography_points = 30.0
            elif distance_km <= 75:
                geography_points = 24.0
            elif distance_km <= 150:
                geography_points = 18.0
            elif distance_km <= 300:
                geography_points = 10.0
            else:
                geography_points = 2.0
            score += geography_points
            reasons.append(f"Approx. {distance_km:.0f} km straight-line distance")
        elif rep.territory.lower() == (lead.territory or "").lower():
            score += 30.0
            reasons.append(f"Exact territory match ({rep.territory})")
        elif rep.territory.split(" - ")[0].lower() == (lead.territory or "").split(" - ")[0].lower():
            score += 16.0
            reasons.append(f"Same regional zone ({rep.territory})")
            if (lead.territory or "").lower() in on_leave_territories:
                score += 4.0
                reasons.append("Regional backup for On-Leave territory rep")
        elif (lead.territory or "").lower() in on_leave_territories:
            reasons.append("Cross-territory backup for On-Leave rep")

        # 2. Therapeutic & product specialization (25 pts)
        specs = [s.lower() for s in (rep.specializations or [])]
        if lead.specialty.lower() in specs:
            score += 25.0
            reasons.append(f"{lead.specialty} therapeutic specialist")
        elif any(w in " ".join(specs) for w in lead.product_interest.lower().split()):
            score += 14.0
            reasons.append("Related product portfolio expertise")

        # 3. Customer segment expertise (15 pts)
        segments = [s.lower() for s in (rep.segment_expertise or [])]
        if lead.organization_type.lower() in segments:
            score += 15.0
            reasons.append(f"Experienced with {lead.organization_type} accounts")

        # 4. Workload & availability headroom (15 pts)
        headroom = max(0, rep.max_capacity - rep.current_workload)
        if rep.availability == "Available" and headroom > 0:
            cap_ratio = headroom / max(1, rep.max_capacity)
            pts = round(15.0 * cap_ratio, 1)
            score += pts
            reasons.append(f"Available ({rep.current_workload}/{rep.max_capacity} active load)")
        elif rep.availability == "Busy":
            score += 3.0
            reasons.append(f"Busy ({rep.current_workload}/{rep.max_capacity} load)")

        # 5. Previous relationship continuity (8 pts)
        if (org and org.preferred_rep_id == rep.id) or (rep.id in same_org_rep_ids):
            score += 8.0
            reasons.append("Prior organization relationship continuity")

        # 6. Historical win rate & priority bonus (7 pts)
        win_pts = round((min(rep.win_rate, 70.0) / 70.0) * 7.0, 1)
        score += win_pts
        reasons.append(f"{rep.win_rate:.0f}% historical win rate")

        ranked.append(
            {
                "rep_id": rep.id,
                "name": rep.name,
                "email": rep.email,
                "territory": rep.territory,
                "city": rep.user.city if rep.user else None,
                "locality": rep.user.locality if rep.user else None,
                "specializations": rep.specializations,
                "segment_expertise": rep.segment_expertise,
                "current_workload": rep.current_workload,
                "max_capacity": rep.max_capacity,
                "availability": rep.availability,
                "win_rate": rep.win_rate,
                "match_score": round(min(100.0, score), 1),
                "reasons": reasons,
                "reason_summary": "; ".join(reasons),
            }
        )

    ranked.sort(key=lambda x: x["match_score"], reverse=True)
    return ranked


def _coarse_area(location: str, territory: str) -> str:
    parts = [part.strip() for part in re.split(r"[,;]", location or "") if part.strip()]
    if parts and re.search(
        r"\d|\b(road|street|avenue|building|floor|apartment)\b", parts[0], re.I
    ):
        parts = parts[1:]
    if len(parts) > 2:
        parts = parts[-2:]
    area = ", ".join(parts)
    if not area or len(area.split()) > 5 or re.search(r"\d", area):
        return (territory or "")[:100]
    return area[:100]


def _openai_recommendations(db: Session, leads: List[Lead]):
    lead_rows = []
    representative_rows = {}
    representative_keys = {}
    key_to_rep_id = {}

    for lead_index, lead in enumerate(leads, start=1):
        candidate_rows = evaluate_rep_candidates(db, lead)
        eligible_keys = []
        for candidate in candidate_rows:
            rep_id = candidate["rep_id"]
            if rep_id not in representative_keys:
                rep_key = f"R{len(representative_keys) + 1}"
                representative_keys[rep_id] = rep_key
                key_to_rep_id[rep_key] = rep_id
                area = ", ".join(
                    value for value in (candidate["locality"], candidate["city"]) if value
                ) or candidate["territory"]
                representative_rows[rep_key] = {
                    "rep_key": rep_key,
                    "area": _coarse_area(area, candidate["territory"]),
                    "territory": candidate["territory"][:100],
                    "availability": candidate["availability"],
                    "current_workload": candidate["current_workload"],
                    "capacity": candidate["max_capacity"],
                    "specializations": candidate["specializations"] or [],
                    "segment_expertise": candidate["segment_expertise"] or [],
                }
            eligible_keys.append(representative_keys[rep_id])

        lead_rows.append(
            {
                "lead_key": f"L{lead_index}",
                "area": _coarse_area(lead.location, lead.territory),
                "territory": lead.territory[:100],
                "priority": lead.priority,
                "specialty": lead.specialty[:80],
                "organization_type": lead.organization_type[:80],
                "eligible_rep_keys": eligible_keys,
            }
        )

    if not representative_rows:
        return {}, "Rules-based"

    choices, source = choose_representative_keys(
        {
            "leads": lead_rows,
            "representatives": list(representative_rows.values()),
        }
    )
    lead_id_by_key = {
        row["lead_key"]: lead.id
        for row, lead in zip(lead_rows, leads)
    }
    return {
        lead_id_by_key[lead_key]: key_to_rep_id[rep_key]
        for lead_key, rep_key in choices.items()
        if lead_key in lead_id_by_key and rep_key in key_to_rep_id
    }, source


def assign_lead_to_rep(
    db: Session,
    lead: Lead,
    rep: SalesRepresentative,
    match_score: float,
    reason: str,
    assignment_type: str = "Auto",
    assigned_by: Optional[User] = None,
) -> Assignment:
    """Assign a lead to a rep, preventing duplicate active assignments and updating workloads."""
    if lead.assigned_rep_id == rep.id:
        existing_active = (
            db.query(Assignment)
            .filter(Assignment.lead_id == lead.id, Assignment.rep_id == rep.id, Assignment.is_active == True)  # noqa: E712
            .first()
        )
        if existing_active:
            return existing_active

    # Decrement previous rep workload and close active assignment history
    if lead.assigned_rep_id and lead.assigned_rep_id != rep.id:
        prev_rep = db.query(SalesRepresentative).filter(SalesRepresentative.id == lead.assigned_rep_id).first()
        if prev_rep and prev_rep.current_workload > 0:
            prev_rep.current_workload -= 1

    active_assignments = (
        db.query(Assignment)
        .filter(Assignment.lead_id == lead.id, Assignment.is_active == True)  # noqa: E712
        .all()
    )
    for a in active_assignments:
        a.is_active = False

    lead.assigned_rep_id = rep.id
    lead.assignment_reason = reason
    lead.assigned_at = datetime.now(timezone.utc)
    rep.current_workload += 1

    record = Assignment(
        lead_id=lead.id,
        rep_id=rep.id,
        match_score=match_score,
        reason=reason,
        assignment_type=assignment_type,
        assigned_by_id=assigned_by.id if assigned_by else None,
        is_active=True,
    )
    db.add(record)

    log_lead_activity(
        db,
        lead.id,
        "Assigned",
        f"{assignment_type} assigned to {rep.name} ({rep.territory}) — Match {match_score}%. Reason: {reason}",
        user=assigned_by,
        metadata={"rep_id": rep.id, "match_score": match_score},
    )
    log_audit(
        db,
        "ASSIGN_LEAD",
        "Lead",
        f"Lead {lead.lead_code} assigned to {rep.name} ({assignment_type})",
        entity_id=lead.id,
        user=assigned_by,
    )
    create_notification(
        db,
        title=f"Lead Assigned: {lead.organization_name}",
        message=f"{lead.lead_code} ({lead.specialty}, Priority: {lead.priority}) assigned to {rep.name}.",
        category="Assignment",
        user_id=rep.user_id,
        related_lead_id=lead.id,
    )
    if assignment_type == "Leave Handover":
        create_notification(
            db,
            title=f"Lead Reassigned: {lead.organization_name}",
            message=(
                f"{lead.lead_code} ({lead.priority}) moved from an unavailable representative "
                f"to {rep.name} ({rep.territory}). Reason: {reason}"
            ),
            category="Assignment",
            target_role="admin",
            related_lead_id=lead.id,
        )
    return record


def auto_assign_lead(
    db: Session,
    lead: Lead,
    assigned_by: Optional[User] = None,
    assignment_type: str = "Auto",
    preferred_rep_id: Optional[int] = None,
    use_openai: bool = True,
    fallback_source: str = "Rules-based",
) -> Optional[Assignment]:
    candidates = evaluate_rep_candidates(db, lead)
    if not candidates:
        return None
    source = fallback_source
    selected = next(
        (candidate for candidate in candidates if candidate["rep_id"] == preferred_rep_id),
        None,
    )
    if selected:
        source = "OpenAI"
    elif use_openai:
        recommendations, source = _openai_recommendations(db, [lead])
        selected_id = recommendations.get(lead.id)
        selected = next(
            (candidate for candidate in candidates if candidate["rep_id"] == selected_id),
            None,
        )
        if selected:
            source = "OpenAI"
    best = selected or candidates[0]
    rep = db.query(SalesRepresentative).filter(SalesRepresentative.id == best["rep_id"]).first()
    if not rep:
        return None
    return assign_lead_to_rep(
        db,
        lead=lead,
        rep=rep,
        match_score=best["match_score"],
        reason=f"{source}: {best['reason_summary']}",
        assignment_type=assignment_type,
        assigned_by=assigned_by,
    )


def _unassign_lead(
    db: Session,
    lead: Lead,
    reason: str,
    assigned_by: Optional[User] = None,
) -> None:
    previous_rep = db.query(SalesRepresentative).filter(
        SalesRepresentative.id == lead.assigned_rep_id
    ).first()
    if previous_rep and previous_rep.current_workload > 0:
        previous_rep.current_workload -= 1
    for assignment in db.query(Assignment).filter(
        Assignment.lead_id == lead.id,
        Assignment.is_active == True,  # noqa: E712
    ):
        assignment.is_active = False

    lead.assigned_rep_id = None
    lead.assignment_reason = reason
    lead.assigned_at = datetime.now(timezone.utc)
    log_lead_activity(
        db,
        lead.id,
        "Unassigned",
        reason,
        user=assigned_by,
    )
    log_audit(
        db,
        "LEAVE_HANDOVER_UNASSIGNED",
        "Lead",
        f"{lead.lead_code} was unassigned from {previous_rep.name if previous_rep else 'an unavailable representative'}: {reason}",
        entity_id=lead.id,
        user=assigned_by,
    )


def reassign_on_leave_rep_leads(
    db: Session,
    rep: SalesRepresentative,
    assigned_by: Optional[User] = None,
    high_priority_only: bool = False,
) -> Dict[str, List[Dict]]:
    """Reassign open leads held by an On-Leave representative to suitable backup reps."""
    q = db.query(Lead).filter(
        Lead.assigned_rep_id == rep.id,
        Lead.is_merged == False,  # noqa: E712
        Lead.status.in_(["New", "Contacted", "Qualified"]),
    )
    if high_priority_only:
        q = q.filter(Lead.priority == "High")
    affected = q.order_by(
        case((Lead.priority == "High", 0), else_=1),
        Lead.score.desc(),
        Lead.created_at.asc(),
    ).all()

    recommendations, recommendation_source = _openai_recommendations(db, affected)
    results: List[Dict] = []
    unassigned: List[Dict] = []
    for lead in affected:
        rec = auto_assign_lead(
            db,
            lead,
            assigned_by=assigned_by,
            assignment_type="Leave Handover",
            preferred_rep_id=recommendations.get(lead.id),
            use_openai=False,
            fallback_source=(
                recommendation_source
                if recommendation_source == "Rules-based"
                else "Rules fallback"
            ),
        )
        if rec:
            new_rep = db.query(SalesRepresentative).filter(SalesRepresentative.id == rec.rep_id).first()
            results.append(
                {
                    "lead_id": lead.id,
                    "lead_code": lead.lead_code,
                    "organization_name": lead.organization_name,
                    "priority": lead.priority,
                    "previous_rep": rep.name,
                    "new_rep": new_rep.name if new_rep else None,
                    "new_territory": new_rep.territory if new_rep else None,
                    "match_score": rec.match_score,
                    "reason": rec.reason,
                    "selection_source": rec.reason.split(":", 1)[0],
                    "assignment_type": "Leave Handover",
                    "status": "Reassigned",
                }
            )
        else:
            reason = "No active representative had capacity; administrator review is required."
            _unassign_lead(
                db,
                lead,
                f"Removed from {rep.name} after leave; {reason}",
                assigned_by=assigned_by,
            )
            unassigned.append({
                "lead_id": lead.id,
                "lead_code": lead.lead_code,
                "organization_name": lead.organization_name,
                "priority": lead.priority,
                "previous_rep": rep.name,
                "reason": reason,
                "assignment_type": "Leave Handover",
                "status": "Needs Review",
            })
    if results or unassigned:
        create_notification(
            db,
            title=f"Leave Handover Update: {rep.name}",
            message=(
                f"{len(results)} lead(s) from {rep.name} were reassigned; "
                f"{len(unassigned)} need administrator review."
            ),
            category="Assignment",
            target_role="manager",
        )
        create_notification(
            db,
            title=f"Leave Handover Update: {rep.name}",
            message=(
                f"{len(results)} lead(s) from {rep.name} were reassigned; "
                f"{len(unassigned)} need administrator review."
            ),
            category="Assignment",
            target_role="admin",
        )
    return {"reassigned": results, "unassigned": unassigned}


def assign_all_high_priority_leads(
    db: Session,
    assigned_by: Optional[User] = None,
) -> Dict:
    """Assign all unassigned high-priority leads and hand over any held by On-Leave reps."""
    on_leave_reps = (
        db.query(SalesRepresentative)
        .filter(SalesRepresentative.availability == "On Leave")
        .all()
    )
    on_leave_ids = {r.id for r in on_leave_reps}

    high_leads = (
        db.query(Lead)
        .filter(
            Lead.priority == "High",
            Lead.is_merged == False,  # noqa: E712
            Lead.status.in_(["New", "Contacted", "Qualified"]),
        )
        .order_by(case((Lead.priority == "High", 0), else_=1), Lead.score.desc())
        .all()
    )
    eligible_leads = [
        lead for lead in high_leads
        if lead.assigned_rep_id is None or lead.assigned_rep_id in on_leave_ids
    ]
    recommendations, recommendation_source = _openai_recommendations(db, eligible_leads)

    actions: List[Dict] = []
    assigned_count = 0
    handover_count = 0
    unassigned_leads = []

    for lead in eligible_leads:
        is_on_leave_owner = lead.assigned_rep_id in on_leave_ids

        prev_rep_name = lead.assigned_rep.name if lead.assigned_rep else None
        asg_type = "Leave Handover" if is_on_leave_owner else "Auto"
        rec = auto_assign_lead(
            db,
            lead,
            assigned_by=assigned_by,
            assignment_type=asg_type,
            preferred_rep_id=recommendations.get(lead.id),
            use_openai=False,
            fallback_source=(
                recommendation_source
                if recommendation_source == "Rules-based"
                else "Rules fallback"
            ),
        )
        if not rec:
            if is_on_leave_owner:
                _unassign_lead(
                    db,
                    lead,
                    "Removed from an unavailable representative; no active representative has available capacity.",
                    assigned_by=assigned_by,
                )
            unassigned_leads.append({
                "lead_id": lead.id,
                "lead_code": lead.lead_code,
                "organization_name": lead.organization_name,
                "territory": lead.territory,
                "priority": lead.priority,
                "reason": "No active representative has available workload capacity.",
            })
            continue

        new_rep = db.query(SalesRepresentative).filter(SalesRepresentative.id == rec.rep_id).first()
        if is_on_leave_owner:
            handover_count += 1
        else:
            assigned_count += 1
        actions.append(
            {
                "lead_id": lead.id,
                "lead_code": lead.lead_code,
                "organization_name": lead.organization_name,
                "territory": lead.territory,
                "specialty": lead.specialty,
                "score": lead.score,
                "previous_rep": prev_rep_name,
                "new_rep": new_rep.name if new_rep else None,
                "new_rep_territory": new_rep.territory if new_rep else None,
                "match_score": rec.match_score,
                "reason": rec.reason,
                "selection_source": rec.reason.split(":", 1)[0],
                "assignment_type": asg_type,
            }
        )

    if actions or unassigned_leads:
        log_audit(
            db,
            "BULK_HIGH_PRIORITY_ASSIGN",
            "Assignment",
            (
                f"Assigned {assigned_count} unassigned and handed over {handover_count} "
                f"On-Leave high-priority leads; {len(unassigned_leads)} need review."
            ),
            user=assigned_by,
        )
    if unassigned_leads:
        create_notification(
            db,
            title="High-priority leads need assignment",
            message=f"{len(unassigned_leads)} high-priority lead(s) have no representative with available capacity.",
            category="Assignment",
            target_role="admin",
        )

    return {
        "on_leave_reps": [{"id": r.id, "name": r.name, "territory": r.territory} for r in on_leave_reps],
        "assigned_count": assigned_count,
        "handover_count": handover_count,
        "total_processed": len(actions),
        "assignments": actions,
        "unassigned_leads": unassigned_leads,
    }
