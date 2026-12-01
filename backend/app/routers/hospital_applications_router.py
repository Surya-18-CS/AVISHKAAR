import asyncio
from datetime import datetime, timezone
import hashlib
import re
import secrets
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import Response
from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..auth import hash_password, require_roles
from ..database import get_db
from ..models import (
    HospitalApplication,
    HospitalLicenceDocument,
    HospitalVerificationHistory,
    Notification,
    SalesRepresentative,
    User,
)
from ..schemas import HospitalApplicationStatusUpdate
from ..services.audit_service import create_notification, log_audit
from ..services.assignment_engine import representative_distance_km
from ..services.license_verification import verify_license_document
from ..services.nlp_ocr_service import infer_territory

router = APIRouter(prefix="/hospital-applications", tags=["Hospital Applications"])
MAX_LICENSE_SIZE = 10 * 1024 * 1024
APPLICATION_STATUSES = (
    "Pending Verification",
    "Under Review",
    "Approved",
    "Rejected",
    "Correction Required",
)


def _application_number(db: Session) -> str:
    year = datetime.now(timezone.utc).year
    prefix = f"HOSP-{year}-"
    existing_numbers = (
        db.query(HospitalApplication.application_number)
        .filter(HospitalApplication.application_number.like(f"{prefix}%"))
        .all()
    )
    sequences = [
        int(value.removeprefix(prefix))
        for (value,) in existing_numbers
        if value.removeprefix(prefix).isdigit()
    ]
    next_number = max(sequences, default=0) + 1
    candidate = f"{prefix}{next_number:04d}"
    if db.query(HospitalApplication.id).filter(HospitalApplication.application_number == candidate).first():
        raise HTTPException(status_code=503, detail="Could not allocate a unique application ID. Please retry.")
    return candidate


def _has_hospital_account(db: Session, application: HospitalApplication) -> bool:
    return bool(db.query(User.id).filter(User.hospital_application_id == application.id).first())


def _public_status(application: HospitalApplication, db: Session) -> dict:
    document = application.documents[0] if application.documents else None
    verification_result = document.verification_result or {} if document else {}
    return {
        "application_number": application.application_number,
        "hospital_name": application.hospital_name,
        "submitted_at": application.created_at,
        "status": application.status,
        "admin_remarks": application.status_note,
        "updated_at": application.updated_at,
        "portal_access_enabled": application.status == "Approved" and _has_hospital_account(db, application),
        "ai_screening": _ai_screening(document),
        "ocr_status": document.ocr_status if document else "not_run",
        "ocr_message": verification_result.get("ocr_message"),
        "verification_notice": verification_result.get("authenticity_notice"),
    }


def _document_summary(document: HospitalLicenceDocument | None) -> dict | None:
    if document is None:
        return None
    result = document.verification_result or {}
    return {
        "id": document.id,
        "filename": document.filename,
        "content_type": document.content_type,
        "file_size": document.file_size,
        "sha256": document.sha256,
        "extraction_method": document.extraction_method,
        "ocr_status": document.ocr_status,
        "verification_result": result,
        "created_at": document.created_at,
    }


def _admin_application(application: HospitalApplication, db: Session, include_history: bool = False) -> dict:
    documents = application.documents
    latest = documents[0] if documents else None
    territory = infer_territory(application.address)
    assigned_rep = application.assigned_rep
    recommended_rep = assigned_rep or _recommend_representative(db, territory, application.address)
    result = {
        "id": application.id,
        "application_number": application.application_number,
        "hospital_name": application.hospital_name,
        "license_id": application.license_id,
        "email": application.email,
        "phone": application.phone,
        "address": application.address,
        "status": application.status,
        "status_note": application.status_note,
        "territory": territory,
        "ai_screening": _ai_screening(latest),
        "assigned_rep": _representative_summary(assigned_rep),
        "recommended_rep": _representative_summary(recommended_rep),
        "created_at": application.created_at,
        "updated_at": application.updated_at,
        "portal_access_enabled": application.status == "Approved" and _has_hospital_account(db, application),
        "document": _document_summary(latest),
    }
    if include_history:
        result["documents"] = [_document_summary(document) for document in documents]
        result["verification_history"] = [
            {
                "id": event.id,
                "event_type": event.event_type,
                "from_status": event.from_status,
                "to_status": event.to_status,
                "remarks": event.remarks,
                "details": event.details or {},
                "actor": event.actor_user_id,
                "created_at": event.created_at,
            }
            for event in application.verification_history
        ]
    return result


async def _read_license(upload: UploadFile) -> tuple[str, str, bytes]:
    filename = (upload.filename or "license").replace("\\", "/").split("/")[-1].strip()
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    data = await upload.read(MAX_LICENSE_SIZE + 1)
    if len(data) > MAX_LICENSE_SIZE:
        raise HTTPException(status_code=413, detail="Licence documents must be 10 MB or smaller.")
    signatures = {
        "pdf": ("application/pdf", data[:1024].find(b"%PDF-") >= 0),
        "png": ("image/png", data.startswith(b"\x89PNG\r\n\x1a\n")),
        "jpg": ("image/jpeg", data.startswith(b"\xff\xd8\xff")),
        "jpeg": ("image/jpeg", data.startswith(b"\xff\xd8\xff")),
    }
    if extension not in signatures:
        raise HTTPException(status_code=400, detail="Upload the licence as a PDF, JPG, or PNG file.")
    content_type, signature_matches = signatures[extension]
    if not data or not signature_matches:
        raise HTTPException(status_code=400, detail="The document contents do not match its file type.")
    return filename[:255], content_type, data


async def _build_document(
    application: HospitalApplication,
    upload: UploadFile,
    uploaded_by: int | None = None,
) -> HospitalLicenceDocument:
    filename, content_type, data = await _read_license(upload)
    try:
        result = await asyncio.to_thread(
            verify_license_document,
            data,
            content_type,
            application.hospital_name,
            application.license_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return HospitalLicenceDocument(
        application_id=application.id,
        filename=filename,
        content_type=content_type,
        file_size=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        document_data=data,
        extracted_text=result.pop("extracted_text", ""),
        extraction_method=result.get("extraction_method", "unknown"),
        ocr_status=result.get("ocr_status", "unknown"),
        verification_result=result,
        uploaded_by_user_id=uploaded_by,
    )


def _add_history(
    db: Session,
    application: HospitalApplication,
    event_type: str,
    actor: User | None = None,
    from_status: str | None = None,
    to_status: str | None = None,
    remarks: str | None = None,
    details: dict | None = None,
) -> None:
    db.add(HospitalVerificationHistory(
        application_id=application.id,
        actor_user_id=actor.id if actor else None,
        event_type=event_type,
        from_status=from_status,
        to_status=to_status,
        remarks=remarks,
        details=details or {},
    ))


def _email(value: str) -> str:
    try:
        return str(TypeAdapter(EmailStr).validate_python(value.strip())).lower()
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail="Enter a valid hospital email address.") from exc


def _notify_admins(db: Session, title: str, message: str, category: str = "Hospital Application") -> None:
    """Create a notification visible to all admin users."""
    db.add(Notification(
        user_id=None,
        target_role="admin",
        title=title,
        message=message,
        category=category,
        related_lead_id=None,
        is_read=False,
    ))


def _representative_summary(rep: SalesRepresentative | None) -> dict | None:
    if rep is None:
        return None
    return {
        "id": rep.id,
        "name": rep.name,
        "email": rep.email,
        "territory": rep.territory,
        "availability": rep.availability,
    }


def _recommend_representative(
    db: Session,
    territory: str,
    address: str = "",
    exclude_application_id: int | None = None,
) -> SalesRepresentative | None:
    region = territory.split(" - ", 1)[0].strip().lower()
    open_application_counts_query = (
        db.query(HospitalApplication.assigned_rep_id, func.count(HospitalApplication.id))
        .filter(HospitalApplication.status.in_(("Pending Verification", "Under Review", "Correction Required")))
        .group_by(HospitalApplication.assigned_rep_id)
    )
    if exclude_application_id is not None:
        open_application_counts_query = open_application_counts_query.filter(
            HospitalApplication.id != exclude_application_id
        )
    open_application_counts = dict(open_application_counts_query.all())
    candidates = []
    reps = (
        db.query(SalesRepresentative)
        .join(User, SalesRepresentative.user_id == User.id)
        .filter(
            SalesRepresentative.availability.in_(["Available", "Busy"]),
            User.is_active.is_(True),
        )
        .all()
    )
    for rep in reps:
        workload = rep.current_workload + open_application_counts.get(rep.id, 0)
        if workload >= rep.max_capacity:
            continue
        rep_territory = rep.territory.strip().lower()
        distance = representative_distance_km(f"{address} {territory}", rep)
        if rep_territory == territory.strip().lower():
            location_rank = 0
        elif region != "national" and rep_territory.split(" - ", 1)[0].strip().lower() == region:
            location_rank = 1
        elif distance is not None and distance <= 150:
            location_rank = 2
        else:
            continue
        candidates.append((
            location_rank,
            0 if rep.availability == "Available" else 1,
            workload / max(rep.max_capacity, 1),
            distance if distance is not None else float("inf"),
            -rep.win_rate,
            rep.name.lower(),
            rep,
        ))
    return min(candidates, key=lambda candidate: candidate[:-1])[-1] if candidates else None


def _assign_application_representative(
    db: Session,
    application: HospitalApplication,
    actor: User | None = None,
) -> SalesRepresentative | None:
    territory = infer_territory(application.address)
    representative = _recommend_representative(
        db,
        territory,
        application.address,
        exclude_application_id=application.id,
    )
    previous_rep_id = application.assigned_rep_id
    application.assigned_rep = representative
    if representative is None:
        _notify_admins(
            db,
            f"Hospital application needs assignment: {application.hospital_name}",
            f"No active, available representative with capacity was found near {territory} for {application.application_number}.",
        )
        return None

    if previous_rep_id != representative.id:
        log_audit(
            db,
            "ASSIGN_HOSPITAL_APPLICATION",
            "HospitalApplication",
            f"Assigned {application.application_number} to {representative.name} ({representative.territory})",
            entity_id=application.application_number,
            user=actor,
        )
        if representative.user_id:
            create_notification(
                db,
                title=f"Hospital verification assigned: {application.hospital_name}",
                message=f"{application.application_number} in {territory} is ready for manual licence verification.",
                category="Hospital Application",
                user_id=representative.user_id,
            )
    return representative


def _ensure_application_access(application: HospitalApplication, current_user: User) -> None:
    if current_user.role == "admin":
        return
    representative = current_user.representative_profile
    if not representative or application.assigned_rep_id != representative.id:
        raise HTTPException(status_code=404, detail="Hospital application not found.")


def _ai_screening(document: HospitalLicenceDocument | None) -> dict:
    if document is None:
        return {
            "status": "manual_review",
            "label": "Licence document not provided",
            "message": "No soft copy was attached. The assigned representative or an administrator may request it or verify the licence directly with the issuing authority before approval.",
        }
    checks = (document.verification_result or {}).get("checks", {})
    states = [
        checks.get(name, {}).get("state", "not_checked")
        for name in ("license_id", "hospital_name", "expiry_date")
    ]
    if all(state == "match" for state in states):
        return {
            "status": "potential_match",
            "label": "Text matches — issuer check required",
            "message": "The submitted name, licence ID, and expiry text match. This does not verify that the licence is genuine; confirm it with the issuing authority.",
        }
    if any(state in {"mismatch", "expired"} for state in states):
        return {
            "status": "needs_attention",
            "label": "Mismatch or expiry flagged",
            "message": "Automated text checks found a mismatch or expired date. Review the document and verify it with the issuing authority.",
        }
    return {
        "status": "manual_review",
        "label": "Manual review needed",
        "message": "One or more document checks could not be confirmed from extracted text. Inspect the document and verify it with the issuing authority.",
    }


@router.post("", status_code=status.HTTP_201_CREATED)
async def submit_hospital_application(
    hospital_name: str = Form(..., min_length=2, max_length=200),
    license_id: str = Form(..., min_length=2, max_length=100),
    email: str = Form(..., max_length=180),
    phone: str = Form(..., min_length=6, max_length=40),
    address: str = Form(..., min_length=8, max_length=1000),
    applicant_password: str = Form(..., min_length=12, max_length=72),
    password_confirmation: str = Form(..., min_length=12, max_length=72),
    license_document: UploadFile | None = File(None),
    db: Session = Depends(get_db),
):
    hospital_name, license_id, phone, address = (
        hospital_name.strip(), license_id.strip(), phone.strip(), address.strip()
    )
    if len(hospital_name) < 2 or len(license_id) < 2 or len(address) < 8:
        raise HTTPException(status_code=422, detail="Please provide complete hospital details.")
    if applicant_password != password_confirmation:
        raise HTTPException(status_code=422, detail="The password confirmation does not match.")
    if len(applicant_password.encode("utf-8")) > 72:
        raise HTTPException(status_code=422, detail="The password must be no more than 72 UTF-8 bytes.")
    validated_email = _email(email)
    if db.query(User.id).filter(func.lower(User.email) == validated_email).first():
        raise HTTPException(status_code=409, detail="This email is already associated with a website account.")
    duplicate_application = (
        db.query(HospitalApplication.id)
        .filter(
            func.lower(HospitalApplication.email) == validated_email,
            HospitalApplication.status != "Rejected",
        )
        .first()
    )
    if duplicate_application:
        raise HTTPException(status_code=409, detail="An application for this hospital email is already in review.")

    application = HospitalApplication(
        application_number=_application_number(db),
        hospital_name=hospital_name,
        license_id=license_id,
        license_filename="not-provided",
        license_pdf=b"",
        email=validated_email,
        phone=phone,
        address=address,
        status="Pending Verification",
        applicant_password_hash=hash_password(applicant_password),
    )
    db.add(application)
    db.flush()
    try:
        document = None
        if license_document is not None and license_document.filename:
            document = await _build_document(application, license_document)
            application.license_filename = document.filename
            db.add(document)
            db.flush()
        _add_history(
            db,
            application,
            "application_submitted",
            to_status=application.status,
            details={
                "document_provided": document is not None,
                "document_id": document.id if document else None,
                "document_sha256": document.sha256 if document else None,
            },
        )
        _notify_admins(
            db,
            f"New hospital application: {application.hospital_name}",
            f"{application.application_number} was submitted and is waiting for review.",
        )
        _assign_application_representative(db, application)
        db.commit()
        db.refresh(application)
    except Exception:
        db.rollback()
        raise
    return _public_status(application, db)


@router.get("/track/{application_number}")
def track_hospital_application(application_number: str, db: Session = Depends(get_db)):
    application = db.query(HospitalApplication).filter(
        HospitalApplication.application_number == application_number.strip().upper()
    ).first()
    if not application:
        raise HTTPException(status_code=404, detail="No application was found with that number.")
    return _public_status(application, db)


@router.post("/{application_number}/corrections")
async def submit_corrections(
    application_number: str,
    email: str = Form(..., max_length=180),
    hospital_name: str = Form(..., min_length=2, max_length=200),
    license_id: str = Form(..., min_length=2, max_length=100),
    phone: str = Form(..., min_length=6, max_length=40),
    address: str = Form(..., min_length=8, max_length=1000),
    applicant_password: str = Form("", max_length=72),
    password_confirmation: str = Form("", max_length=72),
    license_document: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    application = db.query(HospitalApplication).filter(
        HospitalApplication.application_number == application_number.strip().upper()
    ).first()
    if not application:
        raise HTTPException(status_code=404, detail="Application not found.")
    if application.status != "Correction Required":
        raise HTTPException(status_code=409, detail="This application is not waiting for corrections.")
    if _email(email) != application.email.lower():
        raise HTTPException(status_code=403, detail="Use the email address on the original application.")
    if applicant_password:
        if applicant_password != password_confirmation:
            raise HTTPException(status_code=422, detail="The password confirmation does not match.")
        if len(applicant_password) < 12 or len(applicant_password.encode("utf-8")) > 72:
            raise HTTPException(status_code=422, detail="Choose a password between 12 and 72 UTF-8 bytes.")
        application.applicant_password_hash = hash_password(applicant_password)
    elif not application.applicant_password_hash:
        raise HTTPException(status_code=422, detail="Set a portal password while submitting your corrections.")

    old_status = application.status
    application.hospital_name = hospital_name.strip()
    application.license_id = license_id.strip()
    application.phone = phone.strip()
    application.address = address.strip()
    try:
        document = await _build_document(application, license_document)
        application.license_filename = document.filename
        application.status = "Pending Verification"
        application.status_note = "Corrections received and awaiting review."
        application.updated_at = datetime.now(timezone.utc)
        db.add(document)
        assigned_rep = _assign_application_representative(db, application)
        _add_history(
            db,
            application,
            "corrections_submitted",
            from_status=old_status,
            to_status=application.status,
            details={
                "document_sha256": document.sha256,
                "assigned_rep_id": assigned_rep.id if assigned_rep else None,
            },
        )
        _notify_admins(
            db,
            f"Hospital application updated: {application.hospital_name}",
            f"Corrections for {application.application_number} were submitted and are waiting for review.",
        )
        db.commit()
        db.refresh(application)
    except Exception:
        db.rollback()
        raise
    return _public_status(application, db)


@router.get("")
def list_hospital_applications(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "rep")),
):
    query = db.query(HospitalApplication)
    if current_user.role == "rep":
        representative = current_user.representative_profile
        if not representative:
            return []
        query = query.filter(HospitalApplication.assigned_rep_id == representative.id)
    applications = query.order_by(HospitalApplication.created_at.desc()).all()
    return [_admin_application(application, db) for application in applications]


@router.get("/portal/me")
def hospital_portal_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("hospital")),
):
    application = db.query(HospitalApplication).filter(
        HospitalApplication.id == current_user.hospital_application_id
    ).first()
    if not application or application.status != "Approved":
        raise HTTPException(status_code=403, detail="Approved hospital access is required.")
    return {
        "hospital_name": application.hospital_name,
        "application_number": application.application_number,
        "license_id": application.license_id,
        "email": application.email,
        "phone": application.phone,
        "address": application.address,
        "approved_at": application.updated_at,
    }


@router.get("/{application_number}")
def get_hospital_application(
    application_number: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "rep")),
):
    application = db.query(HospitalApplication).filter(
        HospitalApplication.application_number == application_number.strip().upper()
    ).first()
    if not application:
        raise HTTPException(status_code=404, detail="Application not found.")
    _ensure_application_access(application, current_user)
    return _admin_application(application, db, include_history=True)


@router.post("/{application_number}/verify-document")
async def rerun_document_verification(
    application_number: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "rep")),
):
    application = db.query(HospitalApplication).filter(
        HospitalApplication.application_number == application_number.strip().upper()
    ).first()
    if not application:
        raise HTTPException(status_code=404, detail="Application not found.")
    _ensure_application_access(application, current_user)
    document = application.documents[0] if application.documents else None
    if not document:
        raise HTTPException(status_code=404, detail="No licence document is attached to this application.")
    try:
        result = await asyncio.to_thread(
            verify_license_document,
            bytes(document.document_data),
            document.content_type,
            application.hospital_name,
            application.license_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    document.extracted_text = result.pop("extracted_text", "")
    document.extraction_method = result.get("extraction_method", "unknown")
    document.ocr_status = result.get("ocr_status", "unknown")
    document.verification_result = result
    _add_history(
        db,
        application,
        "document_verification_run",
        actor=current_user,
        details={"document_id": document.id, "ocr_status": document.ocr_status},
    )
    db.commit()
    db.refresh(application)
    return _admin_application(application, db, include_history=True)


@router.patch("/{application_number}")
def update_hospital_application(
    application_number: str,
    payload: HospitalApplicationStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "rep")),
):
    application = db.query(HospitalApplication).filter(
        HospitalApplication.application_number == application_number.strip().upper()
    ).first()
    if not application:
        raise HTTPException(status_code=404, detail="Application not found.")
    _ensure_application_access(application, current_user)
    if current_user.role == "rep":
        if payload.status not in {"Approved", "Correction Required"}:
            raise HTTPException(
                status_code=403,
                detail="Representatives may approve a verified application or request corrections.",
            )
        if not (payload.status_note or "").strip():
            raise HTTPException(
                status_code=422,
                detail="Record the issuing-authority verification evidence or explain the required corrections.",
            )
    terminal_status = application.status == "Rejected" or (
        application.status == "Approved" and _has_hospital_account(db, application)
    )
    if terminal_status and payload.status != application.status:
        raise HTTPException(status_code=409, detail="Approved or rejected applications cannot be reopened.")
    if payload.status == "Approved":
        if not payload.manual_verification_confirmed:
            raise HTTPException(
                status_code=422,
                detail="Confirm that you checked the issuing authority or other reliable evidence before approval.",
            )
        if not application.applicant_password_hash:
            raise HTTPException(
                status_code=409,
                detail="Ask the hospital to set a portal password through corrections before approval.",
            )
        existing_user = db.query(User).filter(func.lower(User.email) == application.email.lower()).first()
        if existing_user and existing_user.hospital_application_id != application.id:
            raise HTTPException(status_code=409, detail="The hospital email is already in use by another account.")

    old_status = application.status
    old_note = application.status_note
    application.status = payload.status
    application.status_note = payload.status_note.strip() if payload.status_note else None
    application.updated_at = datetime.now(timezone.utc)
    if payload.status == "Approved":
        hospital_user = db.query(User).filter(User.hospital_application_id == application.id).first()
        if not hospital_user:
            hospital_user = User(
                name=application.hospital_name[:120],
                email=application.email,
                hashed_password=application.applicant_password_hash,
                role="hospital",
                is_active=True,
                hospital_application_id=application.id,
            )
            db.add(hospital_user)
            db.flush()
        else:
            hospital_user.is_active = True
        application.applicant_password_hash = None
        if not application.assigned_rep:
            territory = infer_territory(application.address)
            representative = _recommend_representative(db, territory, application.address)
            if representative:
                application.assigned_rep = representative
                log_audit(
                    db,
                    "ASSIGN_HOSPITAL_APPLICATION",
                    "HospitalApplication",
                    f"Assigned {application.application_number} to {representative.name} ({representative.territory})",
                    entity_id=application.application_number,
                    user=current_user,
                )
                if representative.user_id:
                    create_notification(
                        db,
                        title=f"Hospital assigned: {application.hospital_name}",
                        message=f"{application.application_number} in {territory} is ready for manual licence verification.",
                        category="Hospital Application",
                        user_id=representative.user_id,
                    )

    if old_status != application.status or old_note != application.status_note:
        event_type = "application_approved" if application.status == "Approved" else "status_updated"
        _add_history(
            db,
            application,
            event_type,
            actor=current_user,
            from_status=old_status,
            to_status=application.status,
            remarks=application.status_note,
            details={
                "ocr_is_not_proof_of_authenticity": True,
                "manual_verification_confirmed": payload.manual_verification_confirmed,
                "verification_actor_role": current_user.role,
            },
        )
    log_audit(
        db,
        "UPDATE_HOSPITAL_APPLICATION",
        "HospitalApplication",
        f"Updated {application.application_number} from {old_status} to {application.status}",
        entity_id=application.application_number,
        user=current_user,
    )
    db.commit()
    db.refresh(application)
    return _admin_application(application, db)


@router.get("/{application_number}/documents/{document_id}")
def get_hospital_license_document(
    application_number: str,
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "rep")),
):
    document = (
        db.query(HospitalLicenceDocument)
        .join(HospitalApplication)
        .filter(
            HospitalApplication.application_number == application_number.strip().upper(),
            HospitalLicenceDocument.id == document_id,
        )
        .first()
    )
    if not document:
        raise HTTPException(status_code=404, detail="Licence document not found.")
    _ensure_application_access(document.application, current_user)
    filename = quote(document.filename)
    return Response(
        content=document.document_data,
        media_type=document.content_type,
        headers={
            "Content-Disposition": f"inline; filename*=UTF-8''{filename}",
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
