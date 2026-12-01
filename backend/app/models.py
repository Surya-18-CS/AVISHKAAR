from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    LargeBinary,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from .database import Base


def utcnow():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    email = Column(String(180), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(32), nullable=False, default="rep")  # admin, manager, rep
    is_active = Column(Boolean, default=True, nullable=False)
    is_approved = Column(Boolean, default=True, nullable=False)
    employee_id = Column(String(4), unique=True, index=True, nullable=True)
    phone = Column(String(40), nullable=True)
    street_address = Column(String(250), nullable=True)
    locality = Column(String(120), nullable=True)
    city = Column(String(100), nullable=True)
    taluk = Column(String(100), nullable=True)
    district = Column(String(100), nullable=True)
    state = Column(String(100), nullable=True)
    hospital_application_id = Column(Integer, ForeignKey("hospital_applications.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    representative_profile = relationship(
        "SalesRepresentative", back_populates="user", uselist=False
    )


class SalesRepresentative(Base):
    __tablename__ = "sales_representatives"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=True)
    name = Column(String(120), nullable=False)
    email = Column(String(180), unique=True, nullable=False)
    phone = Column(String(40), nullable=True)
    territory = Column(String(100), nullable=False, index=True)
    specializations = Column(JSON, default=list, nullable=False)
    segment_expertise = Column(JSON, default=list, nullable=False)
    max_capacity = Column(Integer, default=12, nullable=False)
    current_workload = Column(Integer, default=0, nullable=False)
    availability = Column(String(32), default="Available", nullable=False)  # Available, Busy, On Leave
    win_rate = Column(Float, default=35.0, nullable=False)
    avg_response_hours = Column(Float, default=4.0, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="representative_profile")
    leads = relationship("Lead", back_populates="assigned_rep")
    assignments = relationship("Assignment", back_populates="rep")
    opportunities = relationship("Opportunity", back_populates="rep")
    followups = relationship("FollowUp", back_populates="rep")
    hospital_applications = relationship("HospitalApplication", back_populates="assigned_rep")


class Organization(Base):
    __tablename__ = "organizations"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False, index=True)
    org_type = Column(String(80), nullable=False)  # Hospital, Clinic, Diagnostic Laboratory, Pharmacy, Distributor, Research Institution
    territory = Column(String(100), nullable=False)
    city = Column(String(100), nullable=True)
    state = Column(String(100), nullable=True)
    segment_tier = Column(String(40), default="Mid-Market", nullable=False)  # Enterprise, Mid-Market, Emerging
    website = Column(String(255), nullable=True)
    previous_relationship = Column(Boolean, default=False, nullable=False)
    preferred_rep_id = Column(Integer, ForeignKey("sales_representatives.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    leads = relationship("Lead", back_populates="organization")
    opportunities = relationship("Opportunity", back_populates="organization")


class Lead(Base):
    __tablename__ = "leads"

    id = Column(Integer, primary_key=True, index=True)
    lead_code = Column(String(32), unique=True, index=True, nullable=False)
    lead_type = Column(String(32), default="Institution", nullable=False)  # HCP, Institution
    contact_name = Column(String(150), nullable=False, index=True)
    designation = Column(String(120), nullable=True)
    email = Column(String(180), nullable=False, index=True)
    phone = Column(String(50), nullable=False, index=True)

    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=True)
    organization_name = Column(String(200), nullable=False, index=True)
    organization_type = Column(String(80), nullable=False)
    specialty = Column(String(100), nullable=False, index=True)
    product_interest = Column(String(200), nullable=False)
    estimated_value = Column(Float, default=0.0, nullable=False)
    purchase_intent = Column(String(80), nullable=False)
    location = Column(String(150), nullable=False)
    territory = Column(String(100), nullable=False, index=True)
    lead_source = Column(String(120), nullable=False)
    business_requirements = Column(Text, nullable=True)
    engagement_signals = Column(JSON, default=dict, nullable=False)
    notes = Column(Text, nullable=True)

    consent_status = Column(String(32), default="Opted In", nullable=False)  # Opted In, Pending, Opted Out
    preferred_channel = Column(String(50), default="Email", nullable=False)

    status = Column(String(40), default="New", nullable=False, index=True)  # New, Contacted, Qualified, Unqualified, Converted, Archived
    score = Column(Float, default=0.0, nullable=False)
    ml_conversion_probability = Column(Float, default=0.0, nullable=False)
    priority = Column(String(20), default="Medium", nullable=False, index=True)  # High, Medium, Low
    qualification_status = Column(String(32), default="Under Review", nullable=False)  # Qualified, Under Review, Unqualified
    score_explanation = Column(JSON, default=list, nullable=False)

    assigned_rep_id = Column(Integer, ForeignKey("sales_representatives.id"), nullable=True, index=True)
    assignment_reason = Column(Text, nullable=True)
    assigned_at = Column(DateTime(timezone=True), nullable=True)

    duplicate_of_id = Column(Integer, ForeignKey("leads.id"), nullable=True)
    is_merged = Column(Boolean, default=False, nullable=False)

    created_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    organization = relationship("Organization", back_populates="leads")
    assigned_rep = relationship("SalesRepresentative", back_populates="leads")
    assignments = relationship("Assignment", back_populates="lead", cascade="all, delete-orphan")
    opportunities = relationship("Opportunity", back_populates="lead", cascade="all, delete-orphan")
    followups = relationship("FollowUp", back_populates="lead", cascade="all, delete-orphan")
    activities = relationship("LeadActivity", back_populates="lead", cascade="all, delete-orphan")


class Assignment(Base):
    __tablename__ = "assignments"

    id = Column(Integer, primary_key=True, index=True)
    lead_id = Column(Integer, ForeignKey("leads.id"), nullable=False, index=True)
    rep_id = Column(Integer, ForeignKey("sales_representatives.id"), nullable=False, index=True)
    match_score = Column(Float, default=0.0, nullable=False)
    reason = Column(Text, nullable=False)
    assignment_type = Column(String(32), default="Auto", nullable=False)  # Auto, Manual, Reassigned
    assigned_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    assigned_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    lead = relationship("Lead", back_populates="assignments")
    rep = relationship("SalesRepresentative", back_populates="assignments")


class Opportunity(Base):
    __tablename__ = "opportunities"

    id = Column(Integer, primary_key=True, index=True)
    opp_code = Column(String(32), unique=True, index=True, nullable=False)
    title = Column(String(220), nullable=False)
    lead_id = Column(Integer, ForeignKey("leads.id"), nullable=False)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=True)
    rep_id = Column(Integer, ForeignKey("sales_representatives.id"), nullable=True)
    stage = Column(String(60), default="Discovery", nullable=False, index=True)
    estimated_value = Column(Float, default=0.0, nullable=False)
    win_probability = Column(Float, default=50.0, nullable=False)
    expected_close_date = Column(DateTime(timezone=True), nullable=True)
    risk_flags = Column(JSON, default=list, nullable=False)
    is_stalled = Column(Boolean, default=False, nullable=False)
    next_step = Column(String(255), nullable=True)
    last_activity_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    closed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    lead = relationship("Lead", back_populates="opportunities")
    organization = relationship("Organization", back_populates="opportunities")
    rep = relationship("SalesRepresentative", back_populates="opportunities")
    followups = relationship("FollowUp", back_populates="opportunity")


class FollowUp(Base):
    __tablename__ = "followups"

    id = Column(Integer, primary_key=True, index=True)
    lead_id = Column(Integer, ForeignKey("leads.id"), nullable=False, index=True)
    opportunity_id = Column(Integer, ForeignKey("opportunities.id"), nullable=True)
    rep_id = Column(Integer, ForeignKey("sales_representatives.id"), nullable=True)
    channel = Column(String(50), default="Email", nullable=False)
    title = Column(String(200), nullable=False)
    due_date = Column(DateTime(timezone=True), nullable=False)
    status = Column(String(32), default="Pending", nullable=False)  # Pending, Completed, Overdue
    notes = Column(Text, nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    lead = relationship("Lead", back_populates="followups")
    opportunity = relationship("Opportunity", back_populates="followups")
    rep = relationship("SalesRepresentative", back_populates="followups")


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    target_role = Column(String(32), nullable=True)
    title = Column(String(180), nullable=False)
    message = Column(Text, nullable=False)
    category = Column(String(40), default="System", nullable=False)
    related_lead_id = Column(Integer, ForeignKey("leads.id"), nullable=True)
    is_read = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class LeadActivity(Base):
    __tablename__ = "lead_activities"

    id = Column(Integer, primary_key=True, index=True)
    lead_id = Column(Integer, ForeignKey("leads.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    actor_name = Column(String(120), nullable=True)
    activity_type = Column(String(60), nullable=False)
    description = Column(Text, nullable=False)
    metadata_json = Column(JSON, default=dict, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    lead = relationship("Lead", back_populates="activities")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    user_email = Column(String(180), nullable=True)
    user_role = Column(String(32), nullable=True)
    action = Column(String(100), nullable=False)
    entity_type = Column(String(60), nullable=False)
    entity_id = Column(String(60), nullable=True)
    details = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class ScoringConfig(Base):
    __tablename__ = "scoring_configs"

    id = Column(Integer, primary_key=True, index=True)
    config_key = Column(String(64), unique=True, default="default", nullable=False)
    weights_json = Column(JSON, nullable=False)
    auto_assign_enabled = Column(Boolean, default=True, nullable=False)
    compliance_strict_mode = Column(Boolean, default=True, nullable=False)
    high_priority_threshold = Column(Integer, default=75, nullable=False)
    medium_priority_threshold = Column(Integer, default=45, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class HospitalApplication(Base):
    __tablename__ = "hospital_applications"

    id = Column(Integer, primary_key=True, index=True)
    application_number = Column(String(32), unique=True, index=True, nullable=False)
    hospital_name = Column(String(200), nullable=False)
    license_id = Column(String(100), nullable=False)
    license_filename = Column(String(255), nullable=False)
    license_pdf = Column(LargeBinary, nullable=False)
    email = Column(String(180), nullable=False, index=True)
    phone = Column(String(40), nullable=False)
    address = Column(Text, nullable=False)
    status = Column(String(40), default="Pending Verification", nullable=False, index=True)
    status_note = Column(String(500), nullable=True)
    applicant_password_hash = Column(String(255), nullable=True)
    assigned_rep_id = Column(Integer, ForeignKey("sales_representatives.id"), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    assigned_rep = relationship("SalesRepresentative", back_populates="hospital_applications")
    documents = relationship(
        "HospitalLicenceDocument",
        back_populates="application",
        cascade="all, delete-orphan",
        order_by="HospitalLicenceDocument.id.desc()",
    )
    verification_history = relationship(
        "HospitalVerificationHistory",
        back_populates="application",
        cascade="all, delete-orphan",
        order_by="HospitalVerificationHistory.created_at.desc()",
    )


class HospitalLicenceDocument(Base):
    __tablename__ = "hospital_licence_documents"

    id = Column(Integer, primary_key=True, index=True)
    application_id = Column(Integer, ForeignKey("hospital_applications.id"), nullable=False, index=True)
    filename = Column(String(255), nullable=False)
    content_type = Column(String(80), nullable=False)
    file_size = Column(Integer, nullable=False)
    sha256 = Column(String(64), nullable=False, index=True)
    document_data = Column(LargeBinary, nullable=False)
    extracted_text = Column(Text, nullable=False, default="")
    extraction_method = Column(String(80), nullable=False, default="not_run")
    ocr_status = Column(String(40), nullable=False, default="not_run")
    verification_result = Column(JSON, nullable=False, default=dict)
    uploaded_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    application = relationship("HospitalApplication", back_populates="documents")


class HospitalVerificationHistory(Base):
    __tablename__ = "hospital_verification_history"

    id = Column(Integer, primary_key=True, index=True)
    application_id = Column(Integer, ForeignKey("hospital_applications.id"), nullable=False, index=True)
    actor_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    event_type = Column(String(60), nullable=False)
    from_status = Column(String(40), nullable=True)
    to_status = Column(String(40), nullable=True)
    remarks = Column(Text, nullable=True)
    details = Column(JSON, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    application = relationship("HospitalApplication", back_populates="verification_history")
