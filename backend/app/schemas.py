from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: "UserOut"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class StaffRegistrationRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    employee_id: str = Field(..., pattern=r"^\d{4}$")
    email: EmailStr
    phone: str = Field(..., min_length=6, max_length=40)
    role: str = Field(..., pattern="^(manager|rep)$")
    street_address: Optional[str] = Field(None, max_length=250)
    locality: Optional[str] = Field(None, max_length=120)
    city: Optional[str] = Field(None, max_length=100)
    taluk: Optional[str] = Field(None, max_length=100)
    district: Optional[str] = Field(None, max_length=100)
    state: Optional[str] = Field(None, max_length=100)
    password: str = Field(..., min_length=12, max_length=72)
    password_confirmation: str = Field(..., min_length=12, max_length=72)

    @field_validator("password")
    @classmethod
    def validate_registration_password_bytes(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must be no more than 72 UTF-8 bytes")
        return value

    @model_validator(mode="after")
    def validate_registration(self):
        if self.password != self.password_confirmation:
            raise ValueError("Password confirmation does not match")
        if self.role == "rep":
            location_fields = {
                "street address": self.street_address,
                "locality": self.locality,
                "city": self.city,
                "taluk": self.taluk,
                "district": self.district,
                "state": self.state,
            }
            missing = [label for label, value in location_fields.items() if not value or not value.strip()]
            if missing:
                raise ValueError(f"Sales representative location requires: {', '.join(missing)}")
        return self


class AccountCredentialsUpdate(BaseModel):
    current_password: str = Field(..., min_length=1)
    new_email: Optional[EmailStr] = None
    new_password: Optional[str] = Field(None, min_length=12, max_length=72)

    @field_validator("new_password")
    @classmethod
    def validate_password_byte_length(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and len(value.encode("utf-8")) > 72:
            raise ValueError("Password must be no more than 72 UTF-8 bytes")
        return value

    @model_validator(mode="after")
    def require_credential_change(self):
        if self.new_email is None and self.new_password is None:
            raise ValueError("Provide a new email address or password")
        return self


class HospitalApplicationStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(Pending Verification|Under Review|Approved|Rejected|Correction Required)$")
    status_note: Optional[str] = Field(None, max_length=500)
    manual_verification_confirmed: bool = False


class UserBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    role: str = Field(..., pattern="^(admin|manager|rep)$")
    is_active: bool = True


class UserCreate(UserBase):
    password: str = Field(..., min_length=6)
    territory: Optional[str] = None
    specializations: Optional[List[str]] = None
    employee_id: Optional[str] = Field(None, pattern=r"^\d{4}$")
    phone: Optional[str] = Field(None, max_length=40)


class UserUpdate(BaseModel):
    name: Optional[str] = None
    role: Optional[str] = Field(None, pattern="^(admin|manager|rep)$")
    is_active: Optional[bool] = None
    password: Optional[str] = None
    employee_id: Optional[str] = Field(None, pattern=r"^\d{4}$")
    phone: Optional[str] = Field(None, max_length=40)
    street_address: Optional[str] = Field(None, max_length=250)
    locality: Optional[str] = Field(None, max_length=120)
    city: Optional[str] = Field(None, max_length=100)
    taluk: Optional[str] = Field(None, max_length=100)
    district: Optional[str] = Field(None, max_length=100)
    state: Optional[str] = Field(None, max_length=100)


class UserOut(BaseModel):
    id: int
    name: str
    email: str
    role: str
    is_active: bool
    rep_id: Optional[int] = None
    territory: Optional[str] = None
    employee_id: Optional[str] = None
    phone: Optional[str] = None
    street_address: Optional[str] = None
    locality: Optional[str] = None
    city: Optional[str] = None
    taluk: Optional[str] = None
    district: Optional[str] = None
    state: Optional[str] = None
    hospital_application_id: Optional[int] = None
    created_at: datetime

    class Config:
        from_attributes = True


class RepOut(BaseModel):
    id: int
    user_id: Optional[int]
    name: str
    email: str
    phone: Optional[str]
    territory: str
    specializations: List[str]
    segment_expertise: List[str]
    max_capacity: int
    current_workload: int
    availability: str
    win_rate: float
    avg_response_hours: float
    utilization_pct: float = 0.0

    class Config:
        from_attributes = True


class RepUpdate(BaseModel):
    availability: Optional[str] = Field(None, pattern="^(Available|Busy|On Leave)$")
    max_capacity: Optional[int] = Field(None, ge=1, le=50)
    territory: Optional[str] = None
    specializations: Optional[List[str]] = None
    auto_reassign_on_leave: bool = True


class ScoreFactor(BaseModel):
    factor: str
    points: float
    max_points: float
    reason: str


class EngagementSignals(BaseModel):
    website_visits: int = 1
    webinar_attended: bool = False
    brochure_downloads: int = 0
    prior_inquiries: int = 0


class LeadCreate(BaseModel):
    lead_type: str = Field("Institution", pattern="^(HCP|Institution)$")
    contact_name: str = Field(..., min_length=2, max_length=150)
    designation: Optional[str] = None
    email: EmailStr
    phone: str = Field(..., min_length=6, max_length=50)
    organization_name: str = Field(..., min_length=2, max_length=200)
    organization_type: str
    specialty: str
    product_interest: str
    estimated_value: float = Field(0.0, ge=0)
    purchase_intent: str
    location: str
    territory: Optional[str] = None
    lead_source: str
    business_requirements: Optional[str] = None
    engagement_signals: Optional[Dict[str, Any]] = None
    notes: Optional[str] = None
    consent_status: str = Field("Opted In", pattern="^(Opted In|Pending|Opted Out)$")
    preferred_channel: str = "Email"
    auto_assign: Optional[bool] = None
    ignore_duplicate_warning: bool = False


class LeadUpdate(BaseModel):
    lead_type: Optional[str] = None
    contact_name: Optional[str] = None
    designation: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    organization_name: Optional[str] = None
    organization_type: Optional[str] = None
    specialty: Optional[str] = None
    product_interest: Optional[str] = None
    estimated_value: Optional[float] = Field(None, ge=0)
    purchase_intent: Optional[str] = None
    location: Optional[str] = None
    territory: Optional[str] = None
    lead_source: Optional[str] = None
    business_requirements: Optional[str] = None
    engagement_signals: Optional[Dict[str, Any]] = None
    notes: Optional[str] = None
    consent_status: Optional[str] = None
    preferred_channel: Optional[str] = None
    status: Optional[str] = None


class LeadOut(BaseModel):
    id: int
    lead_code: str
    lead_type: str
    contact_name: str
    designation: Optional[str]
    email: str
    phone: str
    organization_id: Optional[int]
    organization_name: str
    organization_type: str
    specialty: str
    product_interest: str
    estimated_value: float
    purchase_intent: str
    location: str
    territory: str
    lead_source: str
    business_requirements: Optional[str]
    engagement_signals: Dict[str, Any]
    notes: Optional[str]
    consent_status: str
    preferred_channel: str
    status: str
    score: float
    ml_conversion_probability: float
    priority: str
    qualification_status: str
    score_explanation: List[Dict[str, Any]]
    assigned_rep_id: Optional[int]
    assigned_rep_name: Optional[str] = None
    assignment_reason: Optional[str]
    assigned_at: Optional[datetime]
    duplicate_of_id: Optional[int]
    is_merged: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class DuplicateCheckRequest(BaseModel):
    email: Optional[str] = None
    phone: Optional[str] = None
    contact_name: Optional[str] = None
    organization_name: Optional[str] = None


class MergeDuplicatesRequest(BaseModel):
    master_lead_id: int
    duplicate_lead_ids: List[int]


class ActivityCreate(BaseModel):
    activity_type: str
    description: str = Field(..., min_length=2)


class FollowUpCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    channel: str = "Email"
    due_date: datetime
    notes: Optional[str] = None
    opportunity_id: Optional[int] = None


class FollowUpUpdate(BaseModel):
    status: str = Field(..., pattern="^(Pending|Completed|Overdue)$")
    notes: Optional[str] = None


class ManualAssignRequest(BaseModel):
    lead_id: int
    rep_id: int
    reason: Optional[str] = None


class OpportunityCreate(BaseModel):
    lead_id: int
    title: Optional[str] = None
    stage: str = "Discovery"
    estimated_value: Optional[float] = None
    expected_close_date: Optional[datetime] = None
    next_step: Optional[str] = None


class OpportunityUpdate(BaseModel):
    stage: Optional[str] = None
    estimated_value: Optional[float] = Field(None, ge=0)
    win_probability: Optional[float] = Field(None, ge=0, le=100)
    next_step: Optional[str] = None
    expected_close_date: Optional[datetime] = None


class EmailDraftRequest(BaseModel):
    tone: str = "Scientific & Consultative"
    objective: str = "Schedule Product Demonstration"


class ComplianceCheckRequest(BaseModel):
    subject: str
    body: str
    lead_id: Optional[int] = None


class AssistantChatRequest(BaseModel):
    question: str = Field(..., min_length=2)
    lead_id: Optional[int] = None


class ScoringWeightsUpdate(BaseModel):
    weights: Dict[str, float]
    auto_assign_enabled: Optional[bool] = None
    compliance_strict_mode: Optional[bool] = None
    high_priority_threshold: Optional[int] = Field(None, ge=50, le=95)
    medium_priority_threshold: Optional[int] = Field(None, ge=20, le=75)
