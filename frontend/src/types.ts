export type Role = "owner" | "admin" | "member" | "viewer";
export type TaskStatus = "todo" | "in_progress" | "done";
export type TaskPriority = "low" | "medium" | "high";

export interface MembershipOrg {
  org_id: string;
  org_name: string;
  org_slug: string;
  role: Role;
}

export interface User {
  id: string;
  email: string;
  full_name: string;
}

export interface MeResponse {
  user: User;
  memberships: MembershipOrg[];
}

export interface Member {
  id: string;
  user_id: string;
  email: string;
  full_name: string;
  role: Role;
}

export interface Invite {
  id: string;
  email: string;
  role: Role;
  token: string;
  accepted: boolean;
  created_at: string;
}

export interface Project {
  id: string;
  org_id: string;
  name: string;
  description: string;
  created_by: string | null;
  created_at: string;
}

export interface Task {
  id: string;
  org_id: string;
  project_id: string;
  title: string;
  description: string;
  status: TaskStatus;
  priority: TaskPriority;
  assignee_id: string | null;
  due_date: string | null;
  position: number;
  created_at: string;
}

export interface Comment {
  id: string;
  task_id: string;
  user_id: string;
  user_name: string;
  body: string;
  created_at: string;
}

export interface ProjectProgress {
  project_id: string;
  project_name: string;
  total_tasks: number;
  done_tasks: number;
  in_progress_tasks: number;
  todo_tasks: number;
  completion_pct: number;
}

export interface MemberWorkload {
  user_id: string;
  full_name: string;
  role: Role;
  assigned_tasks: number;
  completed_tasks: number;
}

export interface ActivityItem {
  id: string;
  kind: "task" | "comment";
  title: string;
  actor: string;
  created_at: string;
}

export interface AnalyticsOverview {
  total_projects: number;
  total_tasks: number;
  completed_tasks: number;
  overdue_tasks: number;
  completion_rate: number;
  tasks_by_status: Record<string, number>;
  tasks_by_priority: Record<string, number>;
  project_progress: ProjectProgress[];
  workload_by_member: MemberWorkload[];
  recent_activity: ActivityItem[];
}
