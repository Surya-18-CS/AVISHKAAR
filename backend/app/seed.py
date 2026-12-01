from datetime import datetime, timedelta, timezone
from pathlib import Path
from PIL import Image, ImageDraw, PngImagePlugin
from sqlalchemy.orm import Session

from .auth import hash_password
from .config import BASE_DIR
from .models import (
    Assignment,
    AuditLog,
    FollowUp,
    Lead,
    LeadActivity,
    Notification,
    Opportunity,
    Organization,
    SalesRepresentative,
    User,
)
from .services.scoring_engine import get_or_create_scoring_config, score_lead


def _generate_sample_business_cards():
    sample_dir = BASE_DIR.parent / "sample_data"
    sample_dir.mkdir(parents=True, exist_ok=True)
    cards = [
        (
            "business_card_oncology_bengaluru.png",
            "Dr. Ananya Rao\nChief of Medical Oncology\nApex Cancer Care & Multispecialty Hospital\nWhitefield, Bengaluru, Karnataka\nEmail: ananya.rao@apexcancercare.org\nPhone: +91-98450-88210\nInterest: Oncology Diagnostics & Targeted Biologics Demo Request",
            "#0F2942",
        ),
        (
            "business_card_diagnostics_mumbai.png",
            "Vikramaditya Mehta\nVP - Laboratory Operations\nMetroPath Molecular Diagnostics Lab\nAndheri West, Mumbai, Maharashtra\nEmail: v.mehta@metropathlabs.in\nPhone: +91-98201-55432\nInterest: Automated PCR & Biomarker Assay Quotation",
            "#0D9488",
        ),
    ]
    for filename, text, accent in cards:
        path = sample_dir / filename
        if path.exists():
            continue
        img = Image.new("RGB", (680, 380), color="#FFFFFF")
        draw = ImageDraw.Draw(img)
        draw.rectangle([0, 0, 680, 18], fill=accent)
        draw.rectangle([0, 362, 680, 380], fill="#0F2942")
        y = 48
        for idx, line in enumerate(text.splitlines()):
            color = "#0F2942" if idx == 0 else "#334155"
            draw.text((36, y), line, fill=color)
            y += 40
        meta = PngImagePlugin.PngInfo()
        meta.add_text("card_text", text)
        img.save(path, pnginfo=meta)


def seed_database(db: Session):
    _generate_sample_business_cards()
    get_or_create_scoring_config(db)

    if db.query(User).count() > 0:
        return

    now = datetime.now(timezone.utc)

    # 1. Users
    admin = User(
        name="Dr. Arvind Krishnamurthy",
        email="admin@pharmalead.ai",
        hashed_password=hash_password("Admin@123"),
        role="admin",
    )
    manager = User(
        name="Priya Nair",
        email="manager@pharmalead.ai",
        hashed_password=hash_password("Manager@123"),
        role="manager",
    )
    rep_users_data = [
        ("Karthik Sharma", "rep@pharmalead.ai", "Rep@123", "South - Bengaluru", ["Oncology", "Diagnostics", "Immunology"], ["Hospital", "Diagnostic Laboratory", "Research Institution"], 12, 42.5, "Available"),
        ("Sneha Kulkarni", "sneha.rep@pharmalead.ai", "Rep@123", "West - Mumbai", ["Cardiology", "Diagnostics", "General Medicine"], ["Hospital", "Diagnostic Laboratory", "Distributor"], 12, 39.0, "Available"),
        ("Raghav Malhotra", "raghav.rep@pharmalead.ai", "Rep@123", "North - Delhi NCR", ["Oncology", "Vaccines", "Immunology"], ["Hospital", "Research Institution", "Pharmacy"], 10, 44.0, "Available"),
        ("Divya Reddy", "divya.rep@pharmalead.ai", "Rep@123", "South - Hyderabad", ["Vaccines", "Diagnostics", "Neurology"], ["Diagnostic Laboratory", "Distributor", "Hospital"], 12, 36.5, "Available"),
        ("Arjun Natarajan", "arjun.rep@pharmalead.ai", "Rep@123", "South - Chennai", ["Cardiology", "Neurology", "General Medicine"], ["Hospital", "Clinic", "Pharmacy"], 10, 34.0, "Busy"),
        ("Neha Joshi", "neha.rep@pharmalead.ai", "Rep@123", "West - Pune", ["Oncology", "Vaccines", "General Medicine"], ["Hospital", "Clinic", "Distributor"], 10, 41.0, "Available"),
    ]
    db.add_all([admin, manager])
    db.flush()

    reps: list[SalesRepresentative] = []
    for name, email, pwd, terr, specs, segs, max_cap, win_rate, avail in rep_users_data:
        u = User(name=name, email=email, hashed_password=hash_password(pwd), role="rep")
        db.add(u)
        db.flush()
        r = SalesRepresentative(
            user_id=u.id,
            name=name,
            email=email,
            phone="+91-98000-1000" + str(len(reps) + 1),
            territory=terr,
            specializations=specs,
            segment_expertise=segs,
            max_capacity=max_cap,
            current_workload=0,
            availability=avail,
            win_rate=win_rate,
            avg_response_hours=2.5 + len(reps) * 0.4,
        )
        db.add(r)
        reps.append(r)
    db.flush()

    # 2. Sample Leads (28 realistic pharma records, including ABC Multispecialty Hospital Bengaluru)
    raw_leads = [
        # Flagship PDF example - intentionally unassigned so manager/admin can test recommendation & auto-assign OR see immediate attention
        ("Institution", "Dr. Rajeshwari Menon", "Head of Medical Oncology", "r.menon@abcmultispecialty.org", "+91-80-4123-9876", "ABC Multispecialty Hospital", "Hospital", "Oncology", "Oncology Diagnostics Portfolio", 8500000, "Demo Request", "Whitefield, Bengaluru", "South - Bengaluru", "Hospital & Diagnostic Lab Inquiries", "Expanding 120-bed oncology wing; needs liquid biopsy & companion diagnostics demo.", {"website_visits": 9, "webinar_attended": True, "brochure_downloads": 4, "prior_inquiries": 2}, "Opted In", "Virtual Meeting", None, 1, True),
        ("Institution", "Dr. Suresh Hegde", "Chief Pathologist", "s.hegde@narayanapath.in", "+91-80-2211-4455", "Narayana Precision Diagnostics", "Diagnostic Laboratory", "Diagnostics", "Automated Molecular PCR Platform", 5400000, "Quotation Request", "Indiranagar, Bengaluru", "South - Bengaluru", "Website & Landing Pages", "High-throughput NGS & PCR workflow automation.", {"website_visits": 7, "webinar_attended": True, "brochure_downloads": 3, "prior_inquiries": 1}, "Opted In", "Email", 0, 12, False),
        ("HCP", "Dr. Farhan Qureshi", "Director - Interventional Cardiology", "f.qureshi@kokilabencare.org", "+91-22-4269-6969", "Kokilaben Heart & Multispecialty Hospital", "Hospital", "Cardiology", "Next-Gen Anticoagulant Biologics", 6200000, "Demo Request", "Andheri West, Mumbai", "West - Mumbai", "Medical Conferences & Exhibitions", "Evaluating formulary inclusion for acute coronary syndrome.", {"website_visits": 8, "webinar_attended": True, "brochure_downloads": 2, "prior_inquiries": 2}, "Opted In", "In-Person Visit", 1, 18, False),
        ("Institution", "Anil Agarwal", "VP Procurement", "anil@medlinkdistributors.com", "+91-11-4100-7788", "MedLink Cold-Chain Distributors", "Distributor", "Vaccines", "Pediatric & Adult Immunization Portfolio", 9200000, "Partnership", "Okhla, New Delhi", "North - Delhi NCR", "Distributor & Channel Partner Registrations", "Pan-North cold-chain distribution partnership for Q2 launch.", {"website_visits": 6, "webinar_attended": False, "brochure_downloads": 3, "prior_inquiries": 1}, "Opted In", "Phone", 2, 24, False),
        ("HCP", "Dr. Lakshmi Narayanan", "Principal Investigator", "lakshmi.n@hyderabadbiotech.ac.in", "+91-40-2311-9090", "Deccan Translational Research Institute", "Research Institution", "Immunology", "Autoimmune Biomarker Assay Suite", 3800000, "Research Collaboration", "Gachibowli, Hyderabad", "South - Hyderabad", "Webinars & Scientific Engagements", "Multi-center phase II biomarker validation grant approved.", {"website_visits": 5, "webinar_attended": True, "brochure_downloads": 4, "prior_inquiries": 1}, "Opted In", "Virtual Meeting", 3, 20, False),
        ("Institution", "Dr. Nandini Subramanian", "Medical Superintendent", "n.subramanian@apollospecialty.org", "+91-44-2829-3333", "Chennai Specialty Cancer Centre", "Hospital", "Oncology", "Targeted Immuno-Oncology Therapy", 7400000, "Quotation Request", "Greams Road, Chennai", "South - Chennai", "Sales Representatives & Field Sales Teams", "Hospital formulary committee review scheduled next month.", {"website_visits": 10, "webinar_attended": True, "brochure_downloads": 5, "prior_inquiries": 3}, "Opted In", "In-Person Visit", 0, 30, False),
        ("Institution", "Prashant Deshpande", "Lab Director", "prashant@punediagnostics.co.in", "+91-20-2553-8822", "Sahyadri Reference Diagnostics", "Diagnostic Laboratory", "Diagnostics", "Companion Diagnostics Reagents", 3100000, "Demo Request", "Shivajinagar, Pune", "West - Pune", "Digital Campaigns & Social Media", "Looking for ISO-certified oncology reagent supply.", {"website_visits": 4, "webinar_attended": False, "brochure_downloads": 2, "prior_inquiries": 0}, "Opted In", "Email", 5, 10, False),
        ("Institution", "Meenakshi Sundaram", "Chief Pharmacist", "purchase@lifecarerx.in", "+91-80-4092-1100", "LifeCare Hospital Pharmacy Network", "Pharmacy", "General Medicine", "Chronic Care & Metabolic Portfolio", 1850000, "Product Inquiry", "Jayanagar, Bengaluru", "South - Bengaluru", "Website & Landing Pages", "Exploring bulk generic & specialty pharmacy stock rates.", {"website_visits": 3, "webinar_attended": False, "brochure_downloads": 1, "prior_inquiries": 0}, "Opted In", "Email", 0, 15, False),
        ("HCP", "Dr. Rohit Kapoor", "Senior Neurologist", "rohit.kapoor@maxneuro.org", "+91-11-4055-2211", "Max Neurosciences Institute", "Hospital", "Neurology", "CNS Biologics & Neuro-Diagnostics", 4900000, "Demo Request", "Saket, New Delhi", "North - Delhi NCR", "Webinars & Scientific Engagements", "Interested in clinical outcomes dossier for refractory epilepsy.", {"website_visits": 6, "webinar_attended": True, "brochure_downloads": 2, "prior_inquiries": 1}, "Opted In", "Virtual Meeting", 2, 16, False),
        ("Institution", "Shweta Kamat", "Head of Quality & Ops", "shweta@westcoastlabs.in", "+91-22-2650-9911", "WestCoast Pathology Network", "Diagnostic Laboratory", "Diagnostics", "High-Throughput Viral Load Assays", 4300000, "Quotation Request", "Bandra, Mumbai", "West - Mumbai", "Hospital & Diagnostic Lab Inquiries", "Replacing legacy PCR analyzers across 8 Mumbai centers.", {"website_visits": 7, "webinar_attended": True, "brochure_downloads": 3, "prior_inquiries": 2}, "Opted In", "Email", 1, 22, False),
        ("Institution", "Dr. Venkat Rao", "Managing Partner", "venkat@jubileemedclinic.in", "+91-40-2355-6677", "Jubilee Daycare & Specialty Clinic", "Clinic", "Cardiology", "Preventive Lipid & Cardiac Screening Kit", 920000, "Product Inquiry", "Jubilee Hills, Hyderabad", "South - Hyderabad", "Digital Campaigns & Social Media", "Outpatient clinic screening expansion.", {"website_visits": 2, "webinar_attended": False, "brochure_downloads": 1, "prior_inquiries": 0}, "Pending", "Phone", 3, 8, False),
        ("Institution", "Deepak Bansal", "Director - Channel Ops", "deepak@northstarpharma.com", "+91-124-411-5566", "NorthStar Healthcare Distributors", "Distributor", "General Medicine", "Hospital Infusion & Critical Care Line", 5800000, "Partnership", "Gurugram, Delhi NCR", "North - Delhi NCR", "CRM & External Applications", "Seeking exclusive Haryana/Delhi tier-1 hospital distribution.", {"website_visits": 5, "webinar_attended": False, "brochure_downloads": 2, "prior_inquiries": 1}, "Opted In", "Email", 2, 14, False),
        # Pending assignment high/medium priority leads
        ("HCP", "Dr. Shalini Verma", "Consultant Immunologist", "s.verma@fortisimmunology.org", "+91-11-4277-8899", "Fortis Center for Immunology", "Hospital", "Immunology", "Targeted Monoclonal Antibody Portfolio", 6900000, "Demo Request", "Vasant Kunj, New Delhi", "North - Delhi NCR", "Medical Conferences & Exhibitions", "Requested clinical briefing on autoimmune biologics.", {"website_visits": 8, "webinar_attended": True, "brochure_downloads": 3, "prior_inquiries": 1}, "Opted In", "Virtual Meeting", None, 2, False),
        ("Institution", "Kiran Gowda", "Operations Head", "kiran@biolinepharma.in", "+91-80-4150-3322", "BioLine Clinical Research Lab", "Research Institution", "Oncology", "Liquid Biopsy Research Kits", 4600000, "Quotation Request", "Electronic City, Bengaluru", "South - Bengaluru", "Webinars & Scientific Engagements", "Cohort sequencing study requiring 500 kits.", {"website_visits": 5, "webinar_attended": True, "brochure_downloads": 2, "prior_inquiries": 0}, "Opted In", "Email", None, 3, False),
        # Near duplicate of Narayana Precision Diagnostics for testing duplicate consolidation
        ("Institution", "Suresh Hegde", "Lab Head", "suresh.hegde@narayanapath.in", "+91-80-2211-4455", "Narayana Precision Diagnostics", "Diagnostic Laboratory", "Diagnostics", "Molecular PCR Reagents", 2500000, "Product Inquiry", "Indiranagar, Bengaluru", "South - Bengaluru", "Digital Campaigns & Social Media", "Follow-up web inquiry on PCR consumable pricing.", {"website_visits": 3, "webinar_attended": False, "brochure_downloads": 1, "prior_inquiries": 0}, "Opted In", "Email", None, 1, False),
        ("Institution", "Ramesh Iyer", "Proprietor", "ramesh@velacherrymeds.com", "+91-44-2244-8899", "Velachery Wellness Pharmacy", "Pharmacy", "Vaccines", "Seasonal Flu Vaccine Pack", 650000, "Product Inquiry", "Velachery, Chennai", "South - Chennai", "Website & Landing Pages", "Small retail order inquiry.", {"website_visits": 1, "webinar_attended": False, "brochure_downloads": 0, "prior_inquiries": 0}, "Opted Out", "Email", 4, 25, False),
        ("HCP", "Dr. Amruta Gokhale", "Medical Oncologist", "amruta@deccancancer.org", "+91-20-2445-7700", "Deccan Oncology & Care Hospital", "Hospital", "Oncology", "Oncology Diagnostics Portfolio", 7100000, "Demo Request", "Kothrud, Pune", "West - Pune", "Sales Representatives & Field Sales Teams", "Evaluating molecular tumor board software & assays.", {"website_visits": 9, "webinar_attended": True, "brochure_downloads": 4, "prior_inquiries": 2}, "Opted In", "In-Person Visit", 5, 28, False),
        ("Institution", "Harish Patel", "Supply Director", "harish@gujmedlogistics.com", "+91-22-4900-1122", "Western Pharma Logistics", "Distributor", "Cardiology", "Cardiovascular Chronic Therapy Line", 5100000, "Partnership", "Navi Mumbai, Mumbai", "West - Mumbai", "Distributor & Channel Partner Registrations", "Expanding cardiac distribution across West zone.", {"website_visits": 4, "webinar_attended": False, "brochure_downloads": 2, "prior_inquiries": 1}, "Opted In", "Phone", 1, 35, False),
        ("Institution", "Dr. Kavita Rao", "Clinical Director", "kavita@sunrisepath.in", "+91-40-2780-4455", "Sunrise Diagnostic Centre", "Diagnostic Laboratory", "Diagnostics", "Rapid Infectious Disease PCR", 2900000, "Quotation Request", "Banjara Hills, Hyderabad", "South - Hyderabad", "Hospital & Diagnostic Lab Inquiries", "Need commercial quote for 2 regional labs.", {"website_visits": 6, "webinar_attended": False, "brochure_downloads": 2, "prior_inquiries": 1}, "Opted In", "Email", 3, 19, False),
        ("HCP", "Dr. Manish Tiwari", "Chief Physician", "m.tiwari@citycareclinic.in", "+91-11-2685-1100", "CityCare Polyclinic", "Clinic", "General Medicine", "Primary Care Antibiotic Pack", 480000, "Product Inquiry", "Lajpat Nagar, New Delhi", "North - Delhi NCR", "Digital Campaigns & Social Media", "General brochure request.", {"website_visits": 1, "webinar_attended": False, "brochure_downloads": 0, "prior_inquiries": 0}, "Pending", "Email", 2, 40, False),
        ("Institution", "Dr. Geetha Krishnan", "Head of Vaccines", "geetha@kmchhospital.org", "+91-44-2433-9988", "KMCH Tertiary Care Hospital", "Hospital", "Vaccines", "Adult & Oncology Immunization Program", 4100000, "Demo Request", "T. Nagar, Chennai", "South - Chennai", "Webinars & Scientific Engagements", "Setting up immunocompromised vaccination clinic.", {"website_visits": 7, "webinar_attended": True, "brochure_downloads": 3, "prior_inquiries": 1}, "Opted In", "Virtual Meeting", 4, 21, False),
        ("Institution", "Vivek Kulkarni", "Procurement Lead", "vivek@medpluschain.in", "+91-80-4800-5500", "MedPlus Specialty Pharmacies", "Pharmacy", "Cardiology", "Antihypertensive & Lipid Portfolio", 3300000, "Quotation Request", "Koramangala, Bengaluru", "South - Bengaluru", "CRM & External Applications", "Quarterly rate contract renewal and portfolio expansion.", {"website_visits": 5, "webinar_attended": False, "brochure_downloads": 2, "prior_inquiries": 2}, "Opted In", "Email", 0, 32, False),
        ("HCP", "Dr. Nisha Menon", "Neuro-Oncologist", "nisha.menon@astermed.org", "+91-80-4342-0100", "Aster Neuro & Cancer Institute", "Hospital", "Neurology", "CNS Targeted Therapy & Diagnostics", 5900000, "Demo Request", "Hebbal, Bengaluru", "South - Bengaluru", "Medical Conferences & Exhibitions", "Met at Neuro-Oncology symposium; wants clinical trial data.", {"website_visits": 8, "webinar_attended": True, "brochure_downloads": 3, "prior_inquiries": 1}, "Opted In", "In-Person Visit", 0, 11, False),
        ("Institution", "Sanjay Deshmukh", "Managing Director", "sanjay@vidarbhapharma.com", "+91-20-2612-3344", "Vidarbha Med Distributors", "Distributor", "General Medicine", "Regional Essential Medicines", 1900000, "Product Inquiry", "Camp, Pune", "West - Pune", "Website & Landing Pages", "Requesting distributor margin structure.", {"website_visits": 2, "webinar_attended": False, "brochure_downloads": 1, "prior_inquiries": 0}, "Opted In", "Phone", 5, 45, False),
        ("Institution", "Dr. Preeti Arora", "Dean of Research", "preeti.arora@ncbsbio.res.in", "+91-80-2366-6000", "National Center for Biomolecular Research", "Research Institution", "Immunology", "Flow Cytometry & Immuno-Reagents", 4400000, "Research Collaboration", "Yelahanka, Bengaluru", "South - Bengaluru", "Webinars & Scientific Engagements", "Annual academic reagent tender preparation.", {"website_visits": 6, "webinar_attended": True, "brochure_downloads": 4, "prior_inquiries": 1}, "Opted In", "Email", 0, 50, False),
        ("Institution", "Tarun Kapoor", "Clinic Manager", "tarun@carewellclinic.in", "+91-22-2401-7766", "CareWell Multispecialty Clinic", "Clinic", "General Medicine", "Outpatient Diagnostic Rapid Kits", 550000, "Product Inquiry", "Dadar, Mumbai", "West - Mumbai", "Digital Campaigns & Social Media", "Looking for basic clinic test kits.", {"website_visits": 1, "webinar_attended": False, "brochure_downloads": 0, "prior_inquiries": 0}, "Opted Out", "Email", 1, 55, False),
    ]

    created_leads: list[Lead] = []
    for idx, item in enumerate(raw_leads, start=1):
        (
            lead_type, contact_name, designation, email, phone, org_name, org_type,
            specialty, product_interest, est_val, intent, location, territory,
            source, reqs, signals, consent, channel, rep_idx, days_ago, is_flagship
        ) = item

        org = db.query(Organization).filter(Organization.name == org_name).first()
        if not org:
            org = Organization(
                name=org_name,
                org_type=org_type,
                territory=territory,
                city=location.split(",")[-1].strip(),
                segment_tier="Enterprise" if est_val >= 4500000 else ("Mid-Market" if est_val >= 1500000 else "Emerging"),
                previous_relationship=(idx % 4 == 0),
                preferred_rep_id=reps[rep_idx].id if (rep_idx is not None and idx % 4 == 0) else None,
            )
            db.add(org)
            db.flush()

        created_ts = now - timedelta(days=days_ago, hours=(idx % 6))
        assigned_rep = reps[rep_idx] if rep_idx is not None else None
        assigned_ts = created_ts + timedelta(hours=2 + (idx % 5)) if assigned_rep else None

        lead = Lead(
            lead_code=f"PL-{1000 + idx}",
            lead_type=lead_type,
            contact_name=contact_name,
            designation=designation,
            email=email,
            phone=phone,
            organization_id=org.id,
            organization_name=org_name,
            organization_type=org_type,
            specialty=specialty,
            product_interest=product_interest,
            estimated_value=float(est_val),
            purchase_intent=intent,
            location=location,
            territory=territory,
            lead_source=source,
            business_requirements=reqs,
            engagement_signals=signals,
            notes="Flagship Bengaluru oncology hospital inquiry." if is_flagship else f"Captured via {source}.",
            consent_status=consent,
            preferred_channel=channel,
            assigned_rep_id=assigned_rep.id if assigned_rep else None,
            assignment_reason=(
                f"Territory match ({territory}), {specialty} specialization, {assigned_rep.win_rate}% win rate"
                if assigned_rep
                else None
            ),
            assigned_at=assigned_ts,
            created_by_id=admin.id,
            created_at=created_ts,
            updated_at=created_ts,
        )
        db.add(lead)
        db.flush()
        score_lead(db, lead)

        if assigned_rep:
            assigned_rep.current_workload += 1
            db.add(
                Assignment(
                    lead_id=lead.id,
                    rep_id=assigned_rep.id,
                    match_score=88.0 + (idx % 9),
                    reason=lead.assignment_reason or "Territory & specialty match",
                    assignment_type="Auto",
                    assigned_by_id=admin.id,
                    is_active=True,
                    assigned_at=assigned_ts,
                )
            )
        db.add(
            LeadActivity(
                lead_id=lead.id,
                user_id=admin.id,
                actor_name="PharmaLead AI Engine",
                activity_type="Created",
                description=f"Captured via {source}. AI Score: {lead.score}/100 ({lead.priority}).",
                created_at=created_ts,
            )
        )
        created_leads.append(lead)

    # 3. Opportunities (including 3 intentionally stalled opportunities)
    opp_specs = [
        (1, "OPP-501", "Scientific Demo", 5400000, 62.0, 2, False, "Run LIS integration walkthrough with lab IT lead"),
        (2, "OPP-502", "Proposal / Quote", 6200000, 74.0, 12, True, "Follow up on formulary committee pricing revision"),
        (3, "OPP-503", "Negotiation", 9200000, 86.0, 3, False, "Finalize cold-chain SLA annexure"),
        (4, "OPP-504", "Discovery", 3800000, 48.0, 10, True, "Share phase-II biomarker validation dossier"),
        (5, "OPP-505", "Closed Won", 7400000, 100.0, 1, False, "Contract signed; onboarding clinical team"),
        (6, "OPP-506", "Scientific Demo", 3100000, 55.0, 9, True, "Re-engage lab director after reagent audit"),
        (8, "OPP-507", "Proposal / Quote", 4900000, 71.0, 2, False, "Send CNS biologics volume discount tier"),
        (9, "OPP-508", "Closed Won", 4300000, 100.0, 4, False, "PO received for 8 PCR analyzers"),
        (16, "OPP-509", "Negotiation", 7100000, 82.0, 1, False, "Legal review of hospital oncology SLA"),
        (22, "OPP-510", "Discovery", 5900000, 52.0, 2, False, "Schedule neuro-oncology peer briefing"),
    ]
    for lead_idx, code, stage, val, prob, inactive_days, stalled, next_step in opp_specs:
        ld = created_leads[lead_idx]
        ld.status = "Converted"
        last_act = now - timedelta(days=inactive_days)
        opp = Opportunity(
            opp_code=code,
            title=f"{ld.organization_name} – {ld.product_interest}",
            lead_id=ld.id,
            organization_id=ld.organization_id,
            rep_id=ld.assigned_rep_id,
            stage=stage,
            estimated_value=float(val),
            win_probability=prob,
            expected_close_date=now + timedelta(days=25),
            risk_flags=["No activity > 7 days", "Competitor evaluation"] if stalled else [],
            is_stalled=stalled,
            next_step=next_step,
            last_activity_at=last_act,
            closed_at=last_act if stage in ("Closed Won", "Closed Lost") else None,
            created_at=ld.created_at + timedelta(days=2),
        )
        db.add(opp)

    # 4. Follow-ups
    followups = [
        FollowUp(lead_id=created_leads[0].id, rep_id=reps[0].id, channel="Virtual Meeting", title="Schedule Oncology Diagnostics Demo for ABC Multispecialty", due_date=now + timedelta(hours=18), status="Pending", notes="Prepare liquid biopsy turnaround benchmarks."),
        FollowUp(lead_id=created_leads[2].id, rep_id=reps[1].id, channel="In-Person Visit", title="Deliver formulary pricing dossier to Kokilaben Cardiology", due_date=now - timedelta(days=2), status="Overdue", notes="Stalled opportunity — urgent manager follow-up."),
        FollowUp(lead_id=created_leads[4].id, rep_id=reps[3].id, channel="Email", title="Send Immunology Assay validation papers", due_date=now + timedelta(days=2), status="Pending"),
        FollowUp(lead_id=created_leads[1].id, rep_id=reps[0].id, channel="Phone", title="Confirm LIS technical call with Narayana Path", due_date=now - timedelta(days=1), status="Completed", completed_at=now - timedelta(hours=12)),
    ]
    db.add_all(followups)

    # 5. Notifications & Audit logs
    db.add_all([
        Notification(
            title="High-Priority Unassigned Lead: ABC Multispecialty Hospital",
            message="Dr. Rajeshwari Menon (Bengaluru, Oncology Diagnostics Portfolio) scored >85/100 and awaits immediate assignment.",
            category="HighPriority",
            target_role="manager",
            related_lead_id=created_leads[0].id,
        ),
        Notification(
            title="Stalled Opportunity Alert: OPP-502 (Kokilaben Heart)",
            message="Proposal / Quote has had no logged activity for 12 days (INR 62.0 Lakhs).",
            category="StalledDeal",
            target_role="manager",
            related_lead_id=created_leads[2].id,
        ),
        Notification(
            title="Potential Duplicate Detected: Narayana Precision Diagnostics",
            message="PL-1015 shares phone & organization with PL-1002. Review and consolidate records.",
            category="Compliance",
            target_role="admin",
            related_lead_id=created_leads[14].id,
        ),
    ])

    db.add(
        AuditLog(
            user_id=admin.id,
            user_email=admin.email,
            user_role=admin.role,
            action="SYSTEM_SEED",
            entity_type="Database",
            details="Initialized PharmaLead AI database with 26 pharmaceutical leads, 6 reps, and ML scoring pipeline.",
        )
    )
    db.commit()
