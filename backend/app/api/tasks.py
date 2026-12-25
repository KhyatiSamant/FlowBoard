import uuid
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.api.deps import TenantContext, require_role
from app.core.cache import cache_get, cache_set, invalidate_org_cache
from app.core.db import get_db
from app.models import Comment, Project, Task, User
from app.schemas.domain import CommentCreate, CommentOut, PriorityType, StatusType, TaskCreate, TaskOut, TaskUpdate

router = APIRouter(prefix="/api", tags=["tasks"])


@router.get("/projects/{project_id}/tasks", response_model=list[TaskOut])
def list_tasks(
    project_id: uuid.UUID,
    q: str | None = Query(default=None),
    status_filter: StatusType | None = Query(default=None, alias="status"),
    priority: PriorityType | None = Query(default=None),
    assignee_id: uuid.UUID | None = Query(default=None),
    ctx: TenantContext = Depends(require_role("owner", "admin", "member", "viewer")),
    db: Session = Depends(get_db),
):
    unfiltered = not any([q, status_filter, priority, assignee_id])
    cache_key = f"cache:{ctx.org_id}:tasks:{project_id}"
    if unfiltered:
        cached = cache_get(cache_key)
        if cached is not None:
            return cached
    query = db.query(Task).filter(Task.project_id == project_id, Task.org_id == ctx.org_id)
    if q:
        query = query.filter(Task.title.ilike(f"%{q}%") | Task.description.ilike(f"%{q}%"))
    if status_filter:
        query = query.filter(Task.status == status_filter)
    if priority:
        query = query.filter(Task.priority == priority)
    if assignee_id:
        query = query.filter(Task.assignee_id == assignee_id)
    tasks = query.order_by(Task.position.asc(), Task.created_at.asc()).all()
    data = [TaskOut.model_validate(t).model_dump(mode="json") for t in tasks]
    if unfiltered:
        cache_set(cache_key, data, ttl=60)
    return data


@router.post("/projects/{project_id}/tasks", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
def create_task(
    project_id: uuid.UUID,
    payload: TaskCreate,
    ctx: TenantContext = Depends(require_role("owner", "admin", "member")),
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == project_id, Project.org_id == ctx.org_id).first()
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    task = Task(org_id=ctx.org_id, project_id=project_id, **payload.model_dump())
    db.add(task)
    db.flush()
    out = TaskOut.model_validate(task)
    db.commit()
    invalidate_org_cache(ctx.org_id)
    return out


@router.patch("/tasks/{task_id}", response_model=TaskOut)
def update_task(
    task_id: uuid.UUID,
    payload: TaskUpdate,
    ctx: TenantContext = Depends(require_role("owner", "admin", "member")),
    db: Session = Depends(get_db),
):
    task = db.query(Task).filter(Task.id == task_id, Task.org_id == ctx.org_id).first()
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(task, k, v)
    db.flush()
    out = TaskOut.model_validate(task)
    db.commit()
    invalidate_org_cache(ctx.org_id)
    return out


@router.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: uuid.UUID,
    ctx: TenantContext = Depends(require_role("owner", "admin", "member")),
    db: Session = Depends(get_db),
):
    task = db.query(Task).filter(Task.id == task_id, Task.org_id == ctx.org_id).first()
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    db.delete(task)
    db.commit()
    invalidate_org_cache(ctx.org_id)
    return None


class BulkTaskRequest(BaseModel):
    task_ids: list[uuid.UUID]
    action: Literal["mark_done", "mark_todo", "delete"]


@router.post("/tasks/bulk", status_code=status.HTTP_200_OK)
def bulk_update_tasks(
    payload: BulkTaskRequest,
    ctx: TenantContext = Depends(require_role("owner", "admin", "member")),
    db: Session = Depends(get_db),
):
    if not payload.task_ids:
        return {"updated": 0}
    q = db.query(Task).filter(Task.org_id == ctx.org_id, Task.id.in_(payload.task_ids))
    if payload.action == "delete":
        count = q.delete(synchronize_session=False)
    elif payload.action == "mark_done":
        count = q.update({Task.status: "done"}, synchronize_session=False)
    else:
        count = q.update({Task.status: "todo"}, synchronize_session=False)
    db.commit()
    invalidate_org_cache(ctx.org_id)
    return {"updated": count}


@router.get("/tasks/{task_id}/comments", response_model=list[CommentOut])
def list_comments(
    task_id: uuid.UUID,
    ctx: TenantContext = Depends(require_role("owner", "admin", "member", "viewer")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Comment, User)
        .join(User, Comment.user_id == User.id)
        .filter(Comment.task_id == task_id, Comment.org_id == ctx.org_id)
        .order_by(Comment.created_at.asc())
        .all()
    )
    return [
        CommentOut(id=c.id, task_id=c.task_id, user_id=c.user_id, user_name=u.full_name, body=c.body, created_at=c.created_at)
        for c, u in rows
    ]


@router.post("/tasks/{task_id}/comments", response_model=CommentOut, status_code=status.HTTP_201_CREATED)
def create_comment(
    task_id: uuid.UUID,
    payload: CommentCreate,
    ctx: TenantContext = Depends(require_role("owner", "admin", "member")),
    db: Session = Depends(get_db),
):
    task = db.query(Task).filter(Task.id == task_id, Task.org_id == ctx.org_id).first()
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    comment = Comment(org_id=ctx.org_id, task_id=task_id, user_id=ctx.user.id, body=payload.body)
    db.add(comment)
    db.flush()
    out = CommentOut(id=comment.id, task_id=comment.task_id, user_id=comment.user_id, user_name=ctx.user.full_name, body=comment.body, created_at=comment.created_at)
    db.commit()
    return out
