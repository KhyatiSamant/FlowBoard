import re
import uuid
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session
from app.api.deps import get_current_user
from app.core.db import get_db, set_rls_context
from app.core.redis import check_rate_limit
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    revoke_refresh_token,
    store_refresh_token,
    verify_password,
    verify_refresh_token,
)
from app.models import Invite, Membership, Organization, User
from app.schemas.auth import (
    AcceptInviteRequest,
    LoginRequest,
    MembershipOrgOut,
    MeResponse,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserOut,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "org"
    return f"{base}-{uuid.uuid4().hex[:6]}"


def _issue_tokens(user_id: uuid.UUID) -> TokenResponse:
    access = create_access_token(user_id)
    refresh, jti = create_refresh_token(user_id)
    store_refresh_token(user_id, jti, refresh)
    return TokenResponse(access_token=access, refresh_token=refresh)


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == payload.email.lower()).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
    user = User(email=payload.email.lower(), password_hash=hash_password(payload.password), full_name=payload.full_name)
    org = Organization(name=payload.org_name, slug=_slugify(payload.org_name))
    db.add_all([user, org])
    db.flush()
    set_rls_context(db, org_id=org.id, user_id=user.id)
    db.add(Membership(org_id=org.id, user_id=user.id, role="owner"))
    db.commit()
    return _issue_tokens(user.id)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    client_ip = request.client.host if request.client else "unknown"
    if not check_rate_limit(f"rl:login:{client_ip}:{payload.email.lower()}", limit=10, window_seconds=60):
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many login attempts")
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    return _issue_tokens(user.id)


@router.post("/refresh", response_model=TokenResponse)
def refresh(payload: RefreshRequest):
    try:
        claims = decode_token(payload.refresh_token)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
    if claims.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type")
    user_id = uuid.UUID(claims["sub"])
    jti = claims["jti"]
    if not verify_refresh_token(user_id, jti, payload.refresh_token):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token revoked or reused")
    revoke_refresh_token(user_id, jti)
    return _issue_tokens(user_id)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(payload: RefreshRequest):
    try:
        claims = decode_token(payload.refresh_token)
    except ValueError:
        return None
    if claims.get("type") == "refresh":
        revoke_refresh_token(uuid.UUID(claims["sub"]), claims["jti"])
    return None


@router.get("/me", response_model=MeResponse)
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(Membership, Organization)
        .join(Organization, Membership.org_id == Organization.id)
        .filter(Membership.user_id == user.id)
        .all()
    )
    memberships = [
        MembershipOrgOut(org_id=o.id, org_name=o.name, org_slug=o.slug, role=m.role)
        for m, o in rows
    ]
    return MeResponse(user=UserOut.model_validate(user), memberships=memberships)


@router.post("/accept-invite", response_model=TokenResponse)
def accept_invite(payload: AcceptInviteRequest, db: Session = Depends(get_db)):
    try:
        org_id_str, _ = payload.token.split(":", 1)
        org_id = uuid.UUID(org_id_str)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invalid or expired invite")
    set_rls_context(db, org_id=org_id)
    invite = db.query(Invite).filter(Invite.token == payload.token, Invite.accepted.is_(False)).first()
    if not invite:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invalid or expired invite")
    user = db.query(User).filter(User.email == invite.email.lower()).first()
    if not user:
        if not payload.password or not payload.full_name:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Password and full_name required for new user")
        user = User(email=invite.email.lower(), password_hash=hash_password(payload.password), full_name=payload.full_name)
        db.add(user)
        db.flush()
    existing = db.query(Membership).filter(Membership.org_id == invite.org_id, Membership.user_id == user.id).first()
    if not existing:
        db.add(Membership(org_id=invite.org_id, user_id=user.id, role=invite.role))
    invite.accepted = True
    db.commit()
    return _issue_tokens(user.id)
