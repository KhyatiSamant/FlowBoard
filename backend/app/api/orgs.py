import secrets
import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.api.deps import TenantContext, require_role
from app.core.db import get_db
from app.models import Invite, Membership, User
from app.schemas.domain import InviteCreate, InviteOut, MemberOut, MemberRoleUpdate

router = APIRouter(prefix="/api/orgs", tags=["orgs"])


@router.get("/members", response_model=list[MemberOut])
def list_members(
    ctx: TenantContext = Depends(require_role("owner", "admin", "member", "viewer")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Membership, User)
        .join(User, Membership.user_id == User.id)
        .filter(Membership.org_id == ctx.org_id)
        .all()
    )
    return [
        MemberOut(id=m.id, user_id=u.id, email=u.email, full_name=u.full_name, role=m.role)
        for m, u in rows
    ]


@router.patch("/members/{member_id}", response_model=MemberOut)
def update_member_role(
    member_id: uuid.UUID,
    payload: MemberRoleUpdate,
    ctx: TenantContext = Depends(require_role("owner", "admin")),
    db: Session = Depends(get_db),
):
    membership = db.query(Membership).filter(Membership.id == member_id, Membership.org_id == ctx.org_id).first()
    if not membership:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member not found")
    membership.role = payload.role
    db.commit()
    user = db.query(User).filter(User.id == membership.user_id).first()
    return MemberOut(id=membership.id, user_id=user.id, email=user.email, full_name=user.full_name, role=membership.role)


@router.delete("/members/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_member(
    member_id: uuid.UUID,
    ctx: TenantContext = Depends(require_role("owner", "admin")),
    db: Session = Depends(get_db),
):
    membership = db.query(Membership).filter(Membership.id == member_id, Membership.org_id == ctx.org_id).first()
    if not membership:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member not found")
    if membership.user_id == ctx.user.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot remove yourself")
    db.delete(membership)
    db.commit()
    return None


@router.post("/invites", response_model=InviteOut, status_code=status.HTTP_201_CREATED)
def create_invite(
    payload: InviteCreate,
    ctx: TenantContext = Depends(require_role("owner", "admin")),
    db: Session = Depends(get_db),
):
    token = f"{ctx.org_id}:{secrets.token_urlsafe(24)}"
    invite = Invite(org_id=ctx.org_id, email=payload.email.lower(), role=payload.role, token=token)
    db.add(invite)
    db.flush()
    out = InviteOut.model_validate(invite)
    db.commit()
    try:
        from app.tasks.jobs import send_invite_email

        send_invite_email.delay(out.email, str(ctx.org_id), out.token)
    except Exception:
        pass
    return out


@router.get("/invites", response_model=list[InviteOut])
def list_invites(
    ctx: TenantContext = Depends(require_role("owner", "admin")),
    db: Session = Depends(get_db),
):
    return db.query(Invite).filter(Invite.org_id == ctx.org_id).order_by(Invite.created_at.desc()).all()
