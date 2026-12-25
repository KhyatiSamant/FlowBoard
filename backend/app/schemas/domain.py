import uuid
from datetime import datetime
from typing import Literal
from pydantic import BaseModel, EmailStr, Field

RoleType = Literal["owner", "admin", "member", "viewer"]
StatusType = Literal["todo", "in_progress", "done"]
PriorityType = Literal["low", "medium", "high"]


class MemberOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    email: EmailStr
    full_name: str
    role: RoleType


class MemberRoleUpdate(BaseModel):
    role: RoleType


class InviteCreate(BaseModel):
    email: EmailStr
    role: RoleType = "member"


class InviteOut(BaseModel):
    id: uuid.UUID
    email: EmailStr
    role: RoleType
    token: str
    accepted: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    description: str = ""


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = None


class ProjectOut(BaseModel):
    id: uuid.UUID
    org_id: uuid.UUID
    name: str
    description: str
    created_by: uuid.UUID | None
    created_at: datetime

    model_config = {"from_attributes": True}


class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    status: StatusType = "todo"
    priority: PriorityType = "medium"
    assignee_id: uuid.UUID | None = None
    due_date: datetime | None = None
    position: int = 0


class TaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    status: StatusType | None = None
    priority: PriorityType | None = None
    assignee_id: uuid.UUID | None = None
    due_date: datetime | None = None
    position: int | None = None


class TaskOut(BaseModel):
    id: uuid.UUID
    org_id: uuid.UUID
    project_id: uuid.UUID
    title: str
    description: str
    status: StatusType
    priority: PriorityType
    assignee_id: uuid.UUID | None
    due_date: datetime | None
    position: int
    created_at: datetime

    model_config = {"from_attributes": True}


class CommentCreate(BaseModel):
    body: str = Field(min_length=1, max_length=2000)


class CommentOut(BaseModel):
    id: uuid.UUID
    task_id: uuid.UUID
    user_id: uuid.UUID
    user_name: str
    body: str
    created_at: datetime
