from datetime import datetime, timezone
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.api.deps import TenantContext, require_role
from app.core.db import get_db
from app.models import Comment, Membership, Project, Task, User

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


class ProjectProgressOut(BaseModel):
    project_id: str
    project_name: str
    total_tasks: int
    done_tasks: int
    in_progress_tasks: int
    todo_tasks: int
    completion_pct: int


class MemberWorkloadOut(BaseModel):
    user_id: str
    full_name: str
    role: str
    assigned_tasks: int
    completed_tasks: int


class ActivityItemOut(BaseModel):
    id: str
    kind: str
    title: str
    actor: str
    created_at: datetime


class AnalyticsOverviewOut(BaseModel):
    total_projects: int
    total_tasks: int
    completed_tasks: int
    overdue_tasks: int
    completion_rate: int
    tasks_by_status: dict[str, int]
    tasks_by_priority: dict[str, int]
    project_progress: list[ProjectProgressOut]
    workload_by_member: list[MemberWorkloadOut]
    recent_activity: list[ActivityItemOut]


@router.get("/overview", response_model=AnalyticsOverviewOut)
def get_overview(
    ctx: TenantContext = Depends(require_role("owner", "admin", "member", "viewer")),
    db: Session = Depends(get_db),
):
    projects = db.query(Project).filter(Project.org_id == ctx.org_id).order_by(Project.created_at.desc()).all()
    tasks = db.query(Task).filter(Task.org_id == ctx.org_id).all()
    now = datetime.now(timezone.utc)

    total_tasks = len(tasks)
    completed_tasks = sum(1 for t in tasks if t.status == "done")
    overdue_tasks = sum(1 for t in tasks if t.status != "done" and t.due_date is not None and t.due_date < now)
    completion_rate = round((completed_tasks / total_tasks) * 100) if total_tasks else 0

    status_counts = {"todo": 0, "in_progress": 0, "done": 0}
    priority_counts = {"low": 0, "medium": 0, "high": 0}
    for t in tasks:
        status_counts[t.status] = status_counts.get(t.status, 0) + 1
        priority_counts[t.priority] = priority_counts.get(t.priority, 0) + 1

    project_progress = []
    for p in projects:
        pt = [t for t in tasks if t.project_id == p.id]
        done_c = sum(1 for t in pt if t.status == "done")
        prog_c = sum(1 for t in pt if t.status == "in_progress")
        todo_c = sum(1 for t in pt if t.status == "todo")
        pct = round((done_c / len(pt)) * 100) if pt else 0
        project_progress.append(
            ProjectProgressOut(
                project_id=str(p.id),
                project_name=p.name,
                total_tasks=len(pt),
                done_tasks=done_c,
                in_progress_tasks=prog_c,
                todo_tasks=todo_c,
                completion_pct=pct,
            )
        )

    members = (
        db.query(Membership, User)
        .join(User, Membership.user_id == User.id)
        .filter(Membership.org_id == ctx.org_id)
        .all()
    )
    workload_by_member = []
    for m, u in members:
        assigned = [t for t in tasks if t.assignee_id == u.id]
        done_a = sum(1 for t in assigned if t.status == "done")
        workload_by_member.append(
            MemberWorkloadOut(
                user_id=str(u.id),
                full_name=u.full_name,
                role=m.role,
                assigned_tasks=len(assigned),
                completed_tasks=done_a,
            )
        )

    recent_tasks = db.query(Task).filter(Task.org_id == ctx.org_id).order_by(Task.created_at.desc()).limit(8).all()
    recent_comments = (
        db.query(Comment, User)
        .join(User, Comment.user_id == User.id)
        .filter(Comment.org_id == ctx.org_id)
        .order_by(Comment.created_at.desc())
        .limit(8)
        .all()
    )
    user_map = {u.id: u.full_name for _, u in members}
    activity: list[ActivityItemOut] = []
    for t in recent_tasks:
        activity.append(
            ActivityItemOut(
                id=f"task-{t.id}",
                kind="task",
                title=f"Task '{t.title}' ({t.status})",
                actor=user_map.get(t.assignee_id, "Team") if t.assignee_id else "Team",
                created_at=t.created_at,
            )
        )
    for c, u in recent_comments:
        activity.append(
            ActivityItemOut(
                id=f"comment-{c.id}",
                kind="comment",
                title=f"Commented: {c.body[:60]}",
                actor=u.full_name,
                created_at=c.created_at,
            )
        )
    activity.sort(key=lambda x: x.created_at, reverse=True)

    return AnalyticsOverviewOut(
        total_projects=len(projects),
        total_tasks=total_tasks,
        completed_tasks=completed_tasks,
        overdue_tasks=overdue_tasks,
        completion_rate=completion_rate,
        tasks_by_status=status_counts,
        tasks_by_priority=priority_counts,
        project_progress=project_progress,
        workload_by_member=workload_by_member,
        recent_activity=activity[:12],
    )
