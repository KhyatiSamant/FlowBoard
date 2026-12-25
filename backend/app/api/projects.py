import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.api.deps import TenantContext, require_role
from app.core.cache import cache_get, cache_set, invalidate_org_cache
from app.core.db import get_db
from app.models import Project
from app.schemas.domain import ProjectCreate, ProjectOut, ProjectUpdate

router = APIRouter(prefix="/api/projects", tags=["projects"])


@router.get("", response_model=list[ProjectOut])
def list_projects(
    ctx: TenantContext = Depends(require_role("owner", "admin", "member", "viewer")),
    db: Session = Depends(get_db),
):
    cache_key = f"cache:{ctx.org_id}:projects"
    cached = cache_get(cache_key)
    if cached is not None:
        return cached
    projects = db.query(Project).filter(Project.org_id == ctx.org_id).order_by(Project.created_at.desc()).all()
    data = [ProjectOut.model_validate(p).model_dump(mode="json") for p in projects]
    cache_set(cache_key, data, ttl=60)
    return data


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    ctx: TenantContext = Depends(require_role("owner", "admin", "member")),
    db: Session = Depends(get_db),
):
    project = Project(org_id=ctx.org_id, name=payload.name, description=payload.description, created_by=ctx.user.id)
    db.add(project)
    db.flush()
    out = ProjectOut.model_validate(project)
    db.commit()
    invalidate_org_cache(ctx.org_id)
    return out


@router.patch("/{project_id}", response_model=ProjectOut)
def update_project(
    project_id: uuid.UUID,
    payload: ProjectUpdate,
    ctx: TenantContext = Depends(require_role("owner", "admin", "member")),
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == project_id, Project.org_id == ctx.org_id).first()
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(project, k, v)
    db.flush()
    out = ProjectOut.model_validate(project)
    db.commit()
    invalidate_org_cache(ctx.org_id)
    return out


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: uuid.UUID,
    ctx: TenantContext = Depends(require_role("owner", "admin")),
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == project_id, Project.org_id == ctx.org_id).first()
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    db.delete(project)
    db.commit()
    invalidate_org_cache(ctx.org_id)
    return None
