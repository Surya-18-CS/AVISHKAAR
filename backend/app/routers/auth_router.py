from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..auth import (
    create_access_token,
    get_current_user,
    hash_password,
    require_roles,
    verify_password,
)
from ..database import get_db
from ..models import SalesRepresentative, User
from ..schemas import (
    AccountCredentialsUpdate,
    LoginRequest,
    StaffRegistrationRequest,
    TokenResponse,
    UserOut,
)
from ..services.audit_service import create_notification, log_audit
from ..services.nlp_ocr_service import infer_territory

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _build_user_out(user: User) -> UserOut:
    rep = user.representative_profile
    return UserOut(
        id=user.id,
        name=user.name,
        email=user.email,
        role=user.role,
        is_active=user.is_active,
        rep_id=rep.id if rep else None,
        territory=rep.territory if rep else None,
        employee_id=user.employee_id,
        phone=user.phone,
        street_address=user.street_address,
        locality=user.locality,
        city=user.city,
        taluk=user.taluk,
        district=user.district,
        state=user.state,
        hospital_application_id=user.hospital_application_id,
        created_at=user.created_at,
    )


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register_staff_account(
    payload: StaffRegistrationRequest,
    db: Session = Depends(get_db),
):
    email = str(payload.email).strip().lower()
    employee_id = payload.employee_id.strip()
    if db.query(User.id).filter(func.lower(User.email) == email).first():
        raise HTTPException(status_code=409, detail="Email address is already registered.")
    if db.query(User.id).filter(User.employee_id == employee_id).first():
        raise HTTPException(status_code=409, detail="Employee ID is already in use.")

    location_fields = {
        "street_address": payload.street_address.strip() if payload.street_address else None,
        "locality": payload.locality.strip() if payload.locality else None,
        "city": payload.city.strip() if payload.city else None,
        "taluk": payload.taluk.strip() if payload.taluk else None,
        "district": payload.district.strip() if payload.district else None,
        "state": payload.state.strip() if payload.state else None,
    }
    user = User(
        name=payload.name.strip(),
        email=email,
        hashed_password=hash_password(payload.password),
        role=payload.role,
        is_active=False,
        is_approved=False,
        employee_id=employee_id,
        phone=payload.phone.strip(),
        **location_fields,
    )
    db.add(user)
    try:
        db.flush()
        if payload.role == "rep":
            location = ", ".join(value for value in location_fields.values() if value)
            db.add(SalesRepresentative(
                user_id=user.id,
                name=user.name,
                email=user.email,
                phone=user.phone,
                territory=infer_territory(location),
                specializations=["General Medicine"],
                segment_expertise=["Hospital", "Diagnostic Laboratory", "Clinic"],
                max_capacity=12,
                current_workload=0,
                availability="Available",
                win_rate=35.0,
            ))

        create_notification(
            db,
            title=f"Staff account request: {user.name}",
            message=f"{user.role.title()} account {user.employee_id} ({user.email}) is waiting for admin approval.",
            category="Account Request",
            target_role="admin",
        )
        log_audit(
            db,
            "STAFF_ACCOUNT_REQUEST",
            "User",
            f"Submitted {user.role} account request for employee {user.employee_id}",
            entity_id=user.id,
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email address or employee ID is already in use.")

    return {
        "message": "Account request submitted. An administrator must approve it before sign-in.",
        "status": "Pending Approval",
        "employee_id": employee_id,
    }


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive",
        )
    token = create_access_token({"sub": user.email, "role": user.role, "uid": user.id})
    log_audit(db, "USER_LOGIN", "User", f"{user.email} signed in", entity_id=user.id, user=user)
    db.commit()
    return TokenResponse(access_token=token, user=_build_user_out(user))


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    return _build_user_out(current_user)


@router.patch("/account")
def update_admin_account(
    payload: AccountCredentialsUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    if not verify_password(payload.current_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Current password is incorrect",
        )

    email_changed = bool(payload.new_email and payload.new_email != current_user.email)
    if not email_changed and not payload.new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No account changes were provided",
        )

    if email_changed and payload.new_email:
        existing_user = db.query(User).filter(User.email == payload.new_email).first()
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email address is already in use",
            )
        current_user.email = payload.new_email

    if payload.new_password:
        current_user.hashed_password = hash_password(payload.new_password)

    changed = []
    if email_changed:
        changed.append("email")
    if payload.new_password:
        changed.append("password")

    log_audit(
        db,
        "UPDATE_ACCOUNT_CREDENTIALS",
        "User",
        f"Updated admin {' and '.join(changed) or 'account'} credentials",
        entity_id=current_user.id,
        user=current_user,
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email address is already in use",
        )

    return {"message": "Admin credentials updated. Please sign in again."}
