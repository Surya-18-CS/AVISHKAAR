import re
from typing import Any, Dict, List, Optional
import requests
from sqlalchemy.orm import Session

from ..config import settings
from ..models import Lead, Opportunity

PROHIBITED_CLAIMS = [
    (r"\bguarantee[sd]?\s+(?:cure|efficacy|100%|results)\b", "Prohibited absolute clinical guarantee claim ('guaranteed cure/efficacy')."),
    (r"\b100%\s*(?:effective|safe|cure)\b", "Absolute safety/efficacy claim violates pharmaceutical promotional guidelines."),
    (r"\bno\s+side\s+effects\b", "Misleading safety claim ('no side effects') requires medical review."),
    (r"\boff[\s-]?label\b", "Explicit off-label promotion requires Medical Affairs / MLR approval."),
    (r"\bfree\s+samples?\s+for\s+prescrib", "Incentive/inducement phrasing violates pharma compliance codes."),
]


def check_promotional_compliance(subject: str, body: str, lead: Optional[Lead] = None) -> Dict[str, Any]:
    """Check consent status and Medical-Legal-Regulatory (MLR) promotional compliance rules."""
    combined = f"{subject}\n{body}"
    violations: List[str] = []
    warnings: List[str] = []

    if lead and lead.consent_status != "Opted In":
        violations.append(
            f"Consent Gate Blocked: Prospect consent_status is '{lead.consent_status}'. Promotional outreach is prohibited without Opted-In consent."
        )

    for pattern, msg in PROHIBITED_CLAIMS:
        if re.search(pattern, combined, flags=re.IGNORECASE):
            violations.append(msg)

    if "disclaimer" not in combined.lower() and "medical affairs" not in combined.lower() and "prescribing information" not in combined.lower():
        warnings.append("Missing standard pharmaceutical scientific/regulatory footer disclaimer.")

    status = "Passed" if not violations else "Flagged"
    return {
        "status": status,
        "can_send": len(violations) == 0,
        "violations": violations,
        "warnings": warnings,
        "consent_status": lead.consent_status if lead else "Unknown",
    }


def _call_openai_if_configured(system_prompt: str, user_prompt: str) -> Optional[str]:
    if not settings.OPENAI_API_KEY:
        return None
    try:
        resp = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {settings.OPENAI_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": settings.OPENAI_MODEL,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": 0.3,
                "max_tokens": 500,
            },
            timeout=15,
        )
        if resp.status_code == 200:
            return resp.json()["choices"][0]["message"]["content"].strip()
    except Exception:
        return None
    return None


def generate_lead_insights(db: Session, lead: Lead) -> Dict[str, Any]:
    """Generate lead summary, Next Best Action (with channel + timeline), meeting brief, and risks."""
    rep_name = lead.assigned_rep.name if lead.assigned_rep else "Unassigned"
    risks: List[str] = []
    if lead.consent_status != "Opted In":
        risks.append(f"Compliance Risk: Consent status is '{lead.consent_status}' — obtain verified opt-in before promotional email.")
    if not lead.assigned_rep_id:
        risks.append("Assignment Delay Risk: High-value inquiry is currently unassigned.")
    if lead.priority == "High" and lead.status == "New":
        risks.append("Speed-to-Lead Risk: High-priority prospect awaiting initial outreach.")

    opps = db.query(Opportunity).filter(Opportunity.lead_id == lead.id).all()
    for opp in opps:
        if opp.is_stalled:
            risks.append(f"Stalled Opportunity ({opp.opp_code}): No activity logged in >7 days at stage '{opp.stage}'.")

    if not risks:
        risks.append("Low immediate risk; maintain scheduled scientific follow-up cadence.")

    # Recommended channel & timeline
    if lead.priority == "High" and lead.purchase_intent in ("Demo Request", "Quotation Request"):
        channel = "Virtual Scientific Product Demo" if lead.preferred_channel != "In-Person Visit" else "In-Person Scientific Briefing"
        timeline = "Within 24 hours"
        nba = f"Schedule a {lead.specialty} technical & clinical demo for {lead.organization_name} with {rep_name} and Medical Science Liaison support."
    elif lead.consent_status != "Opted In":
        channel = "Compliant Consent Verification Call / Portal"
        timeline = "Within 48 hours"
        nba = f"Verify communication consent with {lead.contact_name} before sharing commercial product materials."
    else:
        channel = lead.preferred_channel or "Email"
        timeline = "Within 48–72 hours"
        nba = f"Share peer-reviewed {lead.specialty} clinical dossier and confirm technical requirements."

    rule_summary = (
        f"{lead.organization_name} ({lead.organization_type}) in {lead.territory} has expressed "
        f"{lead.purchase_intent.lower()} interest in {lead.product_interest} ({lead.specialty}). "
        f"Qualification score is {lead.score}/100 ({lead.priority} priority, {lead.ml_conversion_probability}% ML conversion probability). "
        f"Estimated opportunity value: INR {lead.estimated_value:,.0f}."
    )

    meeting_brief = [
        f"Account Profile: {lead.organization_name} ({lead.organization_type}) — Territory: {lead.territory}",
        f"Key Stakeholder: {lead.contact_name} ({lead.designation or 'Decision Maker'})",
        f"Clinical Focus: {lead.specialty} | Product Interest: {lead.product_interest}",
        f"Stated Requirements: {lead.business_requirements or 'Evaluate portfolio clinical accuracy, turnaround time, and formulary pricing.'}",
        f"Discovery Questions: (1) Current diagnostic/therapeutic workflow volume? (2) Procurement/formulary committee timeline? (3) LIS/EMR or cold-chain integration needs?",
    ]

    llm_summary = _call_openai_if_configured(
        "You are PharmaLead AI, a compliant pharmaceutical sales intelligence assistant.",
        f"Summarize this lead in 3 concise sentences and recommend Next Best Action:\n{rule_summary}\nRequirements: {lead.business_requirements}",
    )

    return {
        "mode": "OpenAI Smart Assistant" if llm_summary else "Built-in Smart Assistant",
        "summary": llm_summary or rule_summary,
        "next_best_action": {
            "action": nba,
            "recommended_channel": channel,
            "recommended_timeline": timeline,
        },
        "meeting_brief": meeting_brief,
        "risks": risks,
        "compliance_note": (
            "Consent verified (Opted In) — ready for compliant scientific engagement."
            if lead.consent_status == "Opted In"
            else f"Consent status is '{lead.consent_status}' — promotional outreach restricted."
        ),
    }


def generate_email_draft(lead: Lead, tone: str = "Scientific & Consultative", objective: str = "Schedule Product Demonstration") -> Dict[str, Any]:
    rep_name = lead.assigned_rep.name if lead.assigned_rep else "PharmaLead Sales Representative"
    subject = f"{lead.specialty} Portfolio Discussion & {objective} – {lead.organization_name}"

    fallback_body = (
        f"Dear {lead.contact_name},\n\n"
        f"Thank you for your interest in our {lead.product_interest} portfolio for {lead.organization_name}. "
        f"Given your focus on {lead.specialty} in {lead.location}, we would be pleased to arrange a tailored session focused on clinical workflow fit, regulatory documentation, and technical specifications.\n\n"
        f"Objective: {objective}\n"
        f"Proposed Next Step: Would you be available for a 30-minute {lead.preferred_channel.lower()} briefing later this week with our {lead.specialty} specialist team?\n\n"
        f"Warm regards,\n{rep_name}\n"
        f"Life Sciences & Pharmaceutical Solutions Team\n\n"
        f"---\n"
        f"Compliance Notice: This communication is intended solely for healthcare professionals and institutional stakeholders who have opted in to scientific updates. Full prescribing and regulatory product information is available upon request."
    )

    llm_body = _call_openai_if_configured(
        "Draft a compliant, non-promotional B2B pharmaceutical scientific outreach email. Include a brief regulatory disclaimer.",
        f"Recipient: {lead.contact_name} ({lead.designation}) at {lead.organization_name}. Product: {lead.product_interest}. Specialty: {lead.specialty}. Tone: {tone}. Objective: {objective}. Sender: {rep_name}.",
    )

    body = llm_body or fallback_body
    compliance = check_promotional_compliance(subject, body, lead=lead)

    return {
        "mode": "OpenAI Smart Assistant" if llm_body else "Built-in Smart Assistant",
        "subject": subject,
        "body": body,
        "compliance": compliance,
    }


def answer_assistant_question(db: Session, question: str, lead: Optional[Lead] = None) -> Dict[str, Any]:
    q_low = question.lower()
    if lead:
        insights = generate_lead_insights(db, lead)
        context = (
            f"Lead {lead.lead_code}: {lead.contact_name} at {lead.organization_name} ({lead.organization_type}), "
            f"Territory: {lead.territory}, Specialty: {lead.specialty}, Product: {lead.product_interest}, "
            f"Score: {lead.score}/100 ({lead.priority}), ML Win Prob: {lead.ml_conversion_probability}%, "
            f"Assigned Rep: {lead.assigned_rep.name if lead.assigned_rep else 'Unassigned'}, Consent: {lead.consent_status}."
        )
        llm_ans = _call_openai_if_configured(
            "You are PharmaLead AI Sales Copilot. Answer concisely using only the provided CRM facts.",
            f"Context: {context}\nNext Best Action: {insights['next_best_action']}\nQuestion: {question}",
        )
        if llm_ans:
            return {"mode": "OpenAI LLM", "answer": llm_ans}

        if "score" in q_low or "why" in q_low or "qualif" in q_low:
            top_factors = sorted(lead.score_explanation or [], key=lambda x: x.get("points", 0), reverse=True)[:3]
            reasons = "; ".join(f"{f['factor']} (+{f['points']} pts)" for f in top_factors)
            ans = f"{lead.organization_name} scored {lead.score}/100 ({lead.priority} priority, {lead.ml_conversion_probability}% ML conversion probability). Top drivers: {reasons}."
        elif "next" in q_low or "action" in q_low or "follow" in q_low or "recommend" in q_low:
            nba = insights["next_best_action"]
            ans = f"Recommended Next Best Action: {nba['action']} | Channel: {nba['recommended_channel']} | Timeline: {nba['recommended_timeline']}."
        elif "risk" in q_low or "stall" in q_low or "consent" in q_low:
            ans = "Key Risks & Compliance Notes: " + " | ".join(insights["risks"])
        elif "assign" in q_low or "rep" in q_low:
            ans = (
                f"Assigned Representative: {lead.assigned_rep.name} ({lead.assigned_rep.territory}). Reason: {lead.assignment_reason}"
                if lead.assigned_rep
                else "This lead is currently unassigned. Open Lead Assignment to view top territory & specialty matches."
            )
        else:
            ans = f"{insights['summary']} Next Best Action: {insights['next_best_action']['action']} ({insights['next_best_action']['recommended_timeline']})."
        return {"mode": "Built-in Smart Assistant", "answer": ans}

    # Pipeline-wide Q&A
    total = db.query(Lead).filter(Lead.is_merged == False).count()  # noqa: E712
    high_p = db.query(Lead).filter(Lead.is_merged == False, Lead.priority == "High").count()  # noqa: E712
    unassigned = db.query(Lead).filter(Lead.is_merged == False, Lead.assigned_rep_id.is_(None)).count()  # noqa: E712
    stalled = db.query(Opportunity).filter(Opportunity.is_stalled == True).count()  # noqa: E712
    ans = (
        f"Pipeline Snapshot: {total} active leads ({high_p} High Priority, {unassigned} pending assignment) "
        f"and {stalled} stalled opportunities requiring manager review."
    )
    return {"mode": "Built-in Smart Assistant", "answer": ans}
