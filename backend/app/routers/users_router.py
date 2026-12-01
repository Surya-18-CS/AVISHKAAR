from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import desc
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..auth import hash_password, require_roles
from ..database import get_db
from ..models import AuditLog, SalesRepresentative, User
from ..schemas import UserCreate, UserUpdate
from ..services.audit_service import log_audit

router = APIRouter(tags=["Users & Audit Logs"])


@router.get("/users")
def list_users(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    users = db.query(User).order_by(User.id).all()
    return [
        {
            "id": u.id,
            "name": u.name,
            "email": u.email,
            "employee_id": u.employee_id,
            "phone": u.phone,
            "street_address": u.street_address,
            "locality": u.locality,
            "city": u.city,
            "taluk": u.taluk,
            "district": u.district,
            "state": u.state,
            "role": u.role,
            "is_active": u.is_active,
            "is_approved": u.is_approved,
            "rep_id": u.representative_profile.id if u.representative_profile else None,
            "territory": u.representative_profile.territory if u.representative_profile else None,
            "created_at": u.created_at,
        }
        for u in users
    ]


@router.post("/users", status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    if db.query(User).filter(User.email == payload.email).first():
        raise HTTPException(status_code=409, detail="Email already registered.")
    if payload.employee_id and db.query(User.id).filter(User.employee_id == payload.employee_id).first():
        raise HTTPException(status_code=409, detail="Employee ID is already in use.")

    user = User(
        name=payload.name,
        email=payload.email,
        hashed_password=hash_password(payload.password),
        role=payload.role,
        is_active=payload.is_active,
        employee_id=payload.employee_id,
        phone=payload.phone,
    )
    db.add(user)
    try:
        db.flush()
        if payload.role == "rep":
            rep = SalesRepresentative(
                user_id=user.id,
                name=payload.name,
                email=payload.email,
                phone=payload.phone,
                territory=payload.territory or "South - Bengaluru",
                specializations=payload.specializations or ["Oncology", "Diagnostics"],
                segment_expertise=["Hospital", "Diagnostic Laboratory", "Clinic"],
                max_capacity=12,
                current_workload=0,
                availability="Available",
                win_rate=38.0,
            )
            db.add(rep)

        log_audit(db, "CREATE_USER", "User", f"Created {payload.role} user {payload.email}", entity_id=user.id, user=current_user)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email address or employee ID is already in use.")
    db.refresh(user)
    return {"id": user.id, "name": user.name, "email": user.email, "role": user.role, "is_active": user.is_active}


@router.patch("/users/{user_id}")
def update_user(
    user_id: int,
    payload: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    updates = payload.model_dump(exclude_unset=True)
    if updates.get("employee_id") and db.query(User.id).filter(
        User.employee_id == updates["employee_id"],
        User.id != user.id,
    ).first():
        raise HTTPException(status_code=409, detail="Employee ID is already in use.")
    if "password" in updates and updates["password"]:
        user.hashed_password = hash_password(updates.pop("password"))
    if updates.get("is_active") is True:
        user.is_approved = True
    for k, v in updates.items():
        setattr(user, k, v)
    log_audit(db, "UPDATE_USER", "User", f"Updated user {user.email}", entity_id=user.id, user=current_user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email address or employee ID is already in use.")
    return {"id": user.id, "name": user.name, "email": user.email, "role": user.role, "is_active": user.is_active}


@router.get("/audit-logs")
def get_audit_logs(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    logs = db.query(AuditLog).order_by(desc(AuditLog.created_at)).limit(100).all()
    return [
        {
            "id": l.id,
            "user_email": l.user_email,
            "user_role": l.user_role,
            "action": l.action,
            "entity_type": l.entity_type,
            "entity_id": l.entity_id,
            "details": l.details,
            "created_at": l.created_at,
        }
        for l in logs
    ]
