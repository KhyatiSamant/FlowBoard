import { useEffect, useState } from "react";
import { api, clearTokens, getTokens, setTokens } from "./api";
import type { AnalyticsOverview, Comment, Invite, Member, MeResponse, Project, Role, Task, TaskPriority, TaskStatus } from "./types";

const STATUSES: { key: TaskStatus; label: string; color: string }[] = [
  { key: "todo", label: "To Do", color: "bg-slate-200 text-slate-700" },
  { key: "in_progress", label: "In Progress", color: "bg-amber-100 text-amber-800" },
  { key: "done", label: "Done", color: "bg-emerald-100 text-emerald-800" },
];

type NavTab = "overview" | "board" | "my_tasks" | "team";

export default function App() {
  const [me, setMe] = useState<MeResponse | null>(null);
  const [orgId, setOrgId] = useState<string>(getTokens().orgId || "");
  const [authMode, setAuthMode] = useState<"login" | "register" | "invite">("login");
  const [authForm, setAuthForm] = useState({ email: "", password: "", full_name: "", org_name: "", token: "" });
  const [error, setError] = useState("");

  const [tab, setTab] = useState<NavTab>("overview");
  const [analytics, setAnalytics] = useState<AnalyticsOverview | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProject, setSelectedProject] = useState<string>("");
  const [tasks, setTasks] = useState<Task[]>([]);
  const [allOrgTasks, setAllOrgTasks] = useState<(Task & { project_name: string })[]>([]);
  const [members, setMembers] = useState<Member[]>([]);
  const [invites, setInvites] = useState<Invite[]>([]);
  const [view, setView] = useState<"kanban" | "list">("kanban");

  const [search, setSearch] = useState("");
  const [filterStatus, setFilterStatus] = useState("");
  const [filterPriority, setFilterPriority] = useState("");
  const [filterAssignee, setFilterAssignee] = useState("");
  const [selectedTaskIds, setSelectedTaskIds] = useState<string[]>([]);

  const [projectModal, setProjectModal] = useState<{ mode: "create" | "edit"; id?: string; name: string; description: string } | null>(null);
  const [newTask, setNewTask] = useState({ title: "", description: "", priority: "medium" as TaskPriority, assignee_id: "", due_date: "" });
  const [activeTask, setActiveTask] = useState<Task | null>(null);
  const [comments, setComments] = useState<Comment[]>([]);
  const [commentBody, setCommentBody] = useState("");
  const [inviteForm, setInviteForm] = useState({ email: "", role: "member" as Role });

  const currentOrg = me?.memberships.find((m) => m.org_id === orgId) || me?.memberships[0];
  const role = currentOrg?.role || "viewer";
  const canEdit = role === "owner" || role === "admin" || role === "member";
  const isAdmin = role === "owner" || role === "admin";
  const activeProjectObj = projects.find((p) => p.id === selectedProject) || null;

  async function loadMe() {
    try {
      const data = await api<MeResponse>("/api/auth/me");
      setMe(data);
      const nextOrg = data.memberships.find((m) => m.org_id === orgId)?.org_id || data.memberships[0]?.org_id || "";
      if (nextOrg) {
        localStorage.setItem("fb_org_id", nextOrg);
        setOrgId(nextOrg);
      }
    } catch {
      setMe(null);
    }
  }

  async function refreshOrgData() {
    if (!orgId || !me) return;
    const [p, m, a] = await Promise.all([
      api<Project[]>("/api/projects"),
      api<Member[]>("/api/orgs/members"),
      api<AnalyticsOverview>("/api/analytics/overview"),
    ]);
    setProjects(p);
    setMembers(m);
    setAnalytics(a);
    setSelectedProject((prev) => (p.some((x) => x.id === prev) ? prev : p[0]?.id || ""));
    if (isAdmin) api<Invite[]>("/api/orgs/invites").then(setInvites).catch(() => setInvites([]));
    const perProject = await Promise.all(
      p.map(async (proj) => {
        const t = await api<Task[]>(`/api/projects/${proj.id}/tasks`);
        return t.map((item) => ({ ...item, project_name: proj.name }));
      })
    );
    setAllOrgTasks(perProject.flat());
  }

  useEffect(() => {
    if (getTokens().access) loadMe();
  }, []);

  useEffect(() => {
    if (!orgId || !me) return;
    localStorage.setItem("fb_org_id", orgId);
    refreshOrgData().catch((e) => setError(e.message));
  }, [orgId, me]);

  async function loadTasks() {
    if (!selectedProject) {
      setTasks([]);
      return;
    }
    const params = new URLSearchParams();
    if (search) params.set("q", search);
    if (filterStatus) params.set("status", filterStatus);
    if (filterPriority) params.set("priority", filterPriority);
    if (filterAssignee) params.set("assignee_id", filterAssignee);
    const qs = params.toString() ? `?${params.toString()}` : "";
    const data = await api<Task[]>(`/api/projects/${selectedProject}/tasks${qs}`);
    setTasks(data);
    setSelectedTaskIds([]);
  }

  useEffect(() => {
    if (selectedProject && orgId) loadTasks().catch((e) => setError(e.message));
    else setTasks([]);
  }, [selectedProject, orgId, search, filterStatus, filterPriority, filterAssignee]);

  async function handleAuth(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    try {
      const path = authMode === "login" ? "/api/auth/login" : authMode === "register" ? "/api/auth/register" : "/api/auth/accept-invite";
      const body = authMode === "login"
        ? { email: authForm.email, password: authForm.password }
        : authMode === "register"
        ? { email: authForm.email, password: authForm.password, full_name: authForm.full_name, org_name: authForm.org_name }
        : { token: authForm.token, password: authForm.password || undefined, full_name: authForm.full_name || undefined };
      const res = await api<{ access_token: string; refresh_token: string }>(path, { method: "POST", body: JSON.stringify(body) }, false);
      setTokens(res.access_token, res.refresh_token);
      await loadMe();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Auth failed");
    }
  }

  async function handleLogout() {
    const { refresh } = getTokens();
    if (refresh) await api("/api/auth/logout", { method: "POST", body: JSON.stringify({ refresh_token: refresh }) }, false).catch(() => {});
    clearTokens();
    setMe(null);
    setOrgId("");
  }

  async function saveProject(e: React.FormEvent) {
    e.preventDefault();
    if (!projectModal || !projectModal.name.trim()) return;
    if (projectModal.mode === "create") {
      const p = await api<Project>("/api/projects", { method: "POST", body: JSON.stringify({ name: projectModal.name, description: projectModal.description }) });
      setSelectedProject(p.id);
      setTab("board");
    } else if (projectModal.id) {
      await api<Project>(`/api/projects/${projectModal.id}`, { method: "PATCH", body: JSON.stringify({ name: projectModal.name, description: projectModal.description }) });
    }
    setProjectModal(null);
    await refreshOrgData();
  }

  async function deleteProject(id: string) {
    await api(`/api/projects/${id}`, { method: "DELETE" });
    await refreshOrgData();
  }

  async function createTask(e: React.FormEvent) {
    e.preventDefault();
    if (!newTask.title.trim() || !selectedProject) return;
    await api<Task>(`/api/projects/${selectedProject}/tasks`, {
      method: "POST",
      body: JSON.stringify({
        title: newTask.title,
        description: newTask.description,
        priority: newTask.priority,
        assignee_id: newTask.assignee_id || null,
        due_date: newTask.due_date ? new Date(newTask.due_date).toISOString() : null,
      }),
    });
    setNewTask({ title: "", description: "", priority: "medium", assignee_id: "", due_date: "" });
    await Promise.all([loadTasks(), refreshOrgData()]);
  }

  async function updateTask(taskId: string, patch: Partial<Task>) {
    const updated = await api<Task>(`/api/tasks/${taskId}`, { method: "PATCH", body: JSON.stringify(patch) });
    setTasks((prev) => prev.map((t) => (t.id === taskId ? updated : t)));
    if (activeTask?.id === taskId) setActiveTask(updated);
    await refreshOrgData();
  }

  async function toggleTaskDone(task: Task) {
    if (!canEdit) return;
    await updateTask(task.id, { status: task.status === "done" ? "todo" : "done" });
  }

  async function runBulkAction(action: "mark_done" | "mark_todo" | "delete") {
    if (!selectedTaskIds.length) return;
    await api("/api/tasks/bulk", { method: "POST", body: JSON.stringify({ task_ids: selectedTaskIds, action }) });
    setSelectedTaskIds([]);
    await Promise.all([loadTasks(), refreshOrgData()]);
  }

  async function deleteTask(taskId: string) {
    await api(`/api/tasks/${taskId}`, { method: "DELETE" });
    setTasks((prev) => prev.filter((t) => t.id !== taskId));
    setActiveTask(null);
    await refreshOrgData();
  }

  async function openTask(task: Task) {
    setActiveTask(task);
    const list = await api<Comment[]>(`/api/tasks/${task.id}/comments`);
    setComments(list);
  }

  async function addComment(e: React.FormEvent) {
    e.preventDefault();
    if (!activeTask || !commentBody.trim()) return;
    const c = await api<Comment>(`/api/tasks/${activeTask.id}/comments`, { method: "POST", body: JSON.stringify({ body: commentBody }) });
    setComments([...comments, c]);
    setCommentBody("");
    await refreshOrgData();
  }

  async function sendInvite(e: React.FormEvent) {
    e.preventDefault();
    const inv = await api<Invite>("/api/orgs/invites", { method: "POST", body: JSON.stringify(inviteForm) });
    setInvites([inv, ...invites]);
    setInviteForm({ email: "", role: "member" });
  }

  async function changeMemberRole(memberId: string, nextRole: Role) {
    const updated = await api<Member>(`/api/orgs/members/${memberId}`, { method: "PATCH", body: JSON.stringify({ role: nextRole }) });
    setMembers((prev) => prev.map((m) => (m.id === memberId ? updated : m)));
    await refreshOrgData();
  }

  async function removeMember(memberId: string) {
    await api(`/api/orgs/members/${memberId}`, { method: "DELETE" });
    setMembers((prev) => prev.filter((m) => m.id !== memberId));
    await refreshOrgData();
  }

  if (!me) {
    return (
      <div className="min-h-screen flex items-center justify-center p-4 bg-gradient-to-br from-indigo-50 to-slate-100">
        <div className="w-full max-w-md bg-white rounded-2xl shadow-lg p-6 space-y-4 border">
          <div>
            <h1 className="text-2xl font-bold text-indigo-600">FlowBoard</h1>
            <p className="text-xs text-slate-500">Multi-tenant SaaS project & analytics workspace</p>
          </div>
          <div className="flex gap-2 text-sm">
            {(["login", "register", "invite"] as const).map((m) => (
              <button key={m} onClick={() => setAuthMode(m)} className={`px-3 py-1.5 rounded-lg font-medium ${authMode === m ? "bg-indigo-600 text-white" : "bg-slate-100 text-slate-700"}`}>
                {m === "login" ? "Login" : m === "register" ? "Register" : "Accept Invite"}
              </button>
            ))}
          </div>
          {error && <div className="text-sm text-red-600 bg-red-50 p-2.5 rounded-lg">{error}</div>}
          <form onSubmit={handleAuth} className="space-y-3">
            {authMode === "invite" && (
              <input className="w-full border rounded-lg px-3 py-2 text-sm" placeholder="Invite token" value={authForm.token} onChange={(e) => setAuthForm({ ...authForm, token: e.target.value })} required />
            )}
            {authMode !== "invite" && (
              <input className="w-full border rounded-lg px-3 py-2 text-sm" type="email" placeholder="Email" value={authForm.email} onChange={(e) => setAuthForm({ ...authForm, email: e.target.value })} required />
            )}
            {authMode !== "login" && (
              <input className="w-full border rounded-lg px-3 py-2 text-sm" placeholder="Full name" value={authForm.full_name} onChange={(e) => setAuthForm({ ...authForm, full_name: e.target.value })} required={authMode === "register"} />
            )}
            {authMode === "register" && (
              <input className="w-full border rounded-lg px-3 py-2 text-sm" placeholder="Organization name" value={authForm.org_name} onChange={(e) => setAuthForm({ ...authForm, org_name: e.target.value })} required />
            )}
            <input className="w-full border rounded-lg px-3 py-2 text-sm" type="password" placeholder="Password" value={authForm.password} onChange={(e) => setAuthForm({ ...authForm, password: e.target.value })} required={authMode !== "invite"} />
            <button className="w-full bg-indigo-600 text-white py-2 rounded-lg font-medium hover:bg-indigo-700">Continue</button>
          </form>
        </div>
      </div>
    );
  }

  const myTasks = allOrgTasks.filter((t) => t.assignee_id === me.user.id);

  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      <header className="bg-white border-b px-6 py-3 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <span className="font-bold text-xl text-indigo-600 tracking-tight">FlowBoard</span>
          <select className="border rounded-lg px-2.5 py-1.5 text-sm bg-slate-50 font-medium" value={orgId} onChange={(e) => setOrgId(e.target.value)}>
            {me.memberships.map((m) => (
              <option key={m.org_id} value={m.org_id}>{m.org_name} ({m.role})</option>
            ))}
          </select>
          <span className="text-xs bg-indigo-50 text-indigo-700 px-2.5 py-1 rounded-full font-semibold uppercase">{role}</span>
        </div>

        <nav className="flex gap-1 bg-slate-100 p-1 rounded-lg text-sm">
          {([
            ["overview", "Overview & Analytics"],
            ["board", "Projects & Board"],
            ["my_tasks", `My Tasks (${myTasks.length})`],
            ["team", "Team & Access"],
          ] as [NavTab, string][]).map(([key, label]) => (
            <button key={key} onClick={() => setTab(key)} className={`px-3 py-1.5 rounded-md font-medium transition ${tab === key ? "bg-white text-indigo-600 shadow-sm" : "text-slate-600 hover:text-slate-900"}`}>
              {label}
            </button>
          ))}
        </nav>

        <div className="flex items-center gap-3 text-sm">
          {canEdit && (
            <button onClick={() => setProjectModal({ mode: "create", name: "", description: "" })} className="px-3 py-1.5 bg-indigo-600 text-white rounded-lg font-medium hover:bg-indigo-700">
              + New Project
            </button>
          )}
          <span className="text-slate-600 font-medium">{me.user.full_name}</span>
          <button onClick={handleLogout} className="px-3 py-1.5 bg-slate-100 rounded-lg hover:bg-slate-200">Logout</button>
        </div>
      </header>

      {error && <div className="bg-red-50 text-red-700 px-6 py-2 text-sm flex justify-between">{error}<button onClick={() => setError("")}>x</button></div>}

      {tab === "overview" && analytics && (
        <main className="p-6 max-w-7xl w-full mx-auto space-y-6">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="bg-white p-5 rounded-xl border shadow-sm">
              <div className="text-xs font-semibold text-slate-500 uppercase">Total Projects</div>
              <div className="text-3xl font-bold mt-1 text-slate-900">{analytics.total_projects}</div>
            </div>
            <div className="bg-white p-5 rounded-xl border shadow-sm">
              <div className="text-xs font-semibold text-slate-500 uppercase">Total Tasks</div>
              <div className="text-3xl font-bold mt-1 text-slate-900">{analytics.total_tasks}</div>
            </div>
            <div className="bg-white p-5 rounded-xl border shadow-sm">
              <div className="text-xs font-semibold text-slate-500 uppercase">Completion Rate</div>
              <div className="text-3xl font-bold mt-1 text-emerald-600">{analytics.completion_rate}%</div>
              <div className="w-full bg-slate-100 h-2 rounded-full mt-2">
                <div className="bg-emerald-500 h-2 rounded-full transition-all" style={{ width: `${analytics.completion_rate}%` }} />
              </div>
            </div>
            <div className="bg-white p-5 rounded-xl border shadow-sm">
              <div className="text-xs font-semibold text-slate-500 uppercase">Overdue Tasks</div>
              <div className={`text-3xl font-bold mt-1 ${analytics.overdue_tasks > 0 ? "text-red-600" : "text-slate-900"}`}>{analytics.overdue_tasks}</div>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="bg-white p-5 rounded-xl border shadow-sm space-y-4">
              <h3 className="font-semibold text-slate-800">Tasks by Status</h3>
              {STATUSES.map((s) => {
                const count = analytics.tasks_by_status[s.key] || 0;
                const pct = analytics.total_tasks ? Math.round((count / analytics.total_tasks) * 100) : 0;
                return (
                  <div key={s.key} className="space-y-1">
                    <div className="flex justify-between text-sm"><span>{s.label}</span><span className="font-medium">{count} ({pct}%)</span></div>
                    <div className="w-full bg-slate-100 h-2.5 rounded-full"><div className="bg-indigo-600 h-2.5 rounded-full" style={{ width: `${pct}%` }} /></div>
                  </div>
                );
              })}
              <h3 className="font-semibold text-slate-800 pt-3 border-t">Tasks by Priority</h3>
              {(["high", "medium", "low"] as const).map((p) => {
                const count = analytics.tasks_by_priority[p] || 0;
                const pct = analytics.total_tasks ? Math.round((count / analytics.total_tasks) * 100) : 0;
                const bar = p === "high" ? "bg-rose-500" : p === "medium" ? "bg-amber-500" : "bg-sky-500";
                return (
                  <div key={p} className="space-y-1">
                    <div className="flex justify-between text-sm capitalize"><span>{p}</span><span className="font-medium">{count} ({pct}%)</span></div>
                    <div className="w-full bg-slate-100 h-2.5 rounded-full"><div className={`${bar} h-2.5 rounded-full`} style={{ width: `${pct}%` }} /></div>
                  </div>
                );
              })}
            </div>

            <div className="bg-white p-5 rounded-xl border shadow-sm space-y-4">
              <h3 className="font-semibold text-slate-800">Project Progress</h3>
              <div className="space-y-3">
                {analytics.project_progress.map((pp) => (
                  <div key={pp.project_id} className="p-3 rounded-lg bg-slate-50 border space-y-1.5 cursor-pointer hover:border-indigo-300" onClick={() => { setSelectedProject(pp.project_id); setTab("board"); }}>
                    <div className="flex justify-between text-sm font-medium">
                      <span>{pp.project_name}</span>
                      <span>{pp.done_tasks}/{pp.total_tasks} done ({pp.completion_pct}%)</span>
                    </div>
                    <div className="w-full bg-slate-200 h-2 rounded-full"><div className="bg-indigo-600 h-2 rounded-full" style={{ width: `${pp.completion_pct}%` }} /></div>
                  </div>
                ))}
                {analytics.project_progress.length === 0 && <p className="text-sm text-slate-500">No projects yet.</p>}
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="bg-white p-5 rounded-xl border shadow-sm space-y-3">
              <h3 className="font-semibold text-slate-800">Team Workload</h3>
              <div className="space-y-2">
                {analytics.workload_by_member.map((w) => (
                  <div key={w.user_id} className="flex items-center justify-between text-sm border-b pb-2">
                    <div><span className="font-medium">{w.full_name}</span> <span className="text-xs text-slate-400 uppercase">({w.role})</span></div>
                    <div className="text-slate-600">{w.completed_tasks}/{w.assigned_tasks} completed</div>
                  </div>
                ))}
              </div>
            </div>
            <div className="bg-white p-5 rounded-xl border shadow-sm space-y-3">
              <h3 className="font-semibold text-slate-800">Recent Activity</h3>
              <div className="space-y-2 max-h-60 overflow-auto">
                {analytics.recent_activity.map((act) => (
                  <div key={act.id} className="text-sm flex justify-between border-b pb-1.5 gap-2">
                    <span><span className="font-medium text-indigo-600">{act.actor}:</span> {act.title}</span>
                    <span className="text-xs text-slate-400 shrink-0">{new Date(act.created_at).toLocaleDateString()}</span>
                  </div>
                ))}
                {analytics.recent_activity.length === 0 && <p className="text-sm text-slate-500">No recent activity.</p>}
              </div>
            </div>
          </div>
        </main>
      )}

      {tab === "board" && (
        <div className="flex flex-1">
          <aside className="w-64 bg-white border-r p-4 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="font-semibold text-xs text-slate-500 uppercase">Projects</h2>
              {canEdit && <button onClick={() => setProjectModal({ mode: "create", name: "", description: "" })} className="text-xs text-indigo-600 font-semibold">+ Add</button>}
            </div>
            <div className="space-y-1">
              {projects.map((p) => (
                <div key={p.id} className={`flex items-center justify-between px-2.5 py-2 rounded-lg text-sm cursor-pointer ${selectedProject === p.id ? "bg-indigo-50 text-indigo-700 font-semibold" : "hover:bg-slate-50"}`}>
                  <span className="flex-1 truncate" onClick={() => setSelectedProject(p.id)}>{p.name}</span>
                  {canEdit && <button onClick={() => setProjectModal({ mode: "edit", id: p.id, name: p.name, description: p.description })} className="text-xs text-slate-400 hover:text-indigo-600 ml-2">Edit</button>}
                  {isAdmin && <button onClick={() => deleteProject(p.id)} className="text-xs text-red-400 hover:text-red-600 ml-2">x</button>}
                </div>
              ))}
            </div>
          </aside>

          <main className="flex-1 p-6 space-y-4 overflow-auto">
            {activeProjectObj && (
              <div className="bg-white p-4 rounded-xl border flex flex-wrap items-center justify-between gap-4">
                <div>
                  <h2 className="text-lg font-bold text-slate-900">{activeProjectObj.name}</h2>
                  <p className="text-sm text-slate-500">{activeProjectObj.description || "No description"}</p>
                </div>
                <div className="flex gap-1 bg-slate-100 p-1 rounded-lg text-sm">
                  <button onClick={() => setView("kanban")} className={`px-3 py-1 rounded ${view === "kanban" ? "bg-white shadow-sm font-medium" : ""}`}>Kanban</button>
                  <button onClick={() => setView("list")} className={`px-3 py-1 rounded ${view === "list" ? "bg-white shadow-sm font-medium" : ""}`}>List</button>
                </div>
              </div>
            )}

            <div className="flex flex-wrap gap-2">
              <input className="border rounded-lg px-3 py-1.5 text-sm bg-white" placeholder="Search tasks..." value={search} onChange={(e) => setSearch(e.target.value)} />
              <select className="border rounded-lg px-2.5 py-1.5 text-sm bg-white" value={filterStatus} onChange={(e) => setFilterStatus(e.target.value)}>
                <option value="">All Status</option>
                {STATUSES.map((s) => <option key={s.key} value={s.key}>{s.label}</option>)}
              </select>
              <select className="border rounded-lg px-2.5 py-1.5 text-sm bg-white" value={filterPriority} onChange={(e) => setFilterPriority(e.target.value)}>
                <option value="">All Priority</option>
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
              </select>
              <select className="border rounded-lg px-2.5 py-1.5 text-sm bg-white" value={filterAssignee} onChange={(e) => setFilterAssignee(e.target.value)}>
                <option value="">All Assignees</option>
                {members.map((m) => <option key={m.user_id} value={m.user_id}>{m.full_name}</option>)}
              </select>
            </div>

            {canEdit && selectedProject && (
              <form onSubmit={createTask} className="flex flex-wrap gap-2 bg-white p-3 rounded-xl border shadow-sm">
                <input className="flex-1 min-w-[180px] border rounded-lg px-3 py-1.5 text-sm" placeholder="Task title..." value={newTask.title} onChange={(e) => setNewTask({ ...newTask, title: e.target.value })} required />
                <input className="flex-1 min-w-[180px] border rounded-lg px-3 py-1.5 text-sm" placeholder="Description..." value={newTask.description} onChange={(e) => setNewTask({ ...newTask, description: e.target.value })} />
                <select className="border rounded-lg px-2 py-1.5 text-sm" value={newTask.priority} onChange={(e) => setNewTask({ ...newTask, priority: e.target.value as TaskPriority })}>
                  <option value="low">Low</option>
                  <option value="medium">Medium</option>
                  <option value="high">High</option>
                </select>
                <select className="border rounded-lg px-2 py-1.5 text-sm" value={newTask.assignee_id} onChange={(e) => setNewTask({ ...newTask, assignee_id: e.target.value })}>
                  <option value="">Unassigned</option>
                  {members.map((m) => <option key={m.user_id} value={m.user_id}>{m.full_name}</option>)}
                </select>
                <input type="date" className="border rounded-lg px-2 py-1.5 text-sm" value={newTask.due_date} onChange={(e) => setNewTask({ ...newTask, due_date: e.target.value })} />
                <button className="bg-indigo-600 text-white px-4 py-1.5 rounded-lg text-sm font-medium">Add Task</button>
              </form>
            )}

            {canEdit && selectedTaskIds.length > 0 && (
              <div className="bg-indigo-50 border border-indigo-200 px-4 py-2 rounded-lg flex items-center justify-between text-sm">
                <span className="font-medium text-indigo-800">{selectedTaskIds.length} selected</span>
                <div className="flex gap-2">
                  <button onClick={() => runBulkAction("mark_done")} className="px-3 py-1 bg-emerald-600 text-white rounded">Mark Done</button>
                  <button onClick={() => runBulkAction("mark_todo")} className="px-3 py-1 bg-slate-600 text-white rounded">Mark To Do</button>
                  <button onClick={() => runBulkAction("delete")} className="px-3 py-1 bg-red-600 text-white rounded">Delete</button>
                </div>
              </div>
            )}

            {view === "kanban" ? (
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                {STATUSES.map((col) => (
                  <div
                    key={col.key}
                    onDragOver={(e) => e.preventDefault()}
                    onDrop={(e) => {
                      const id = e.dataTransfer.getData("text/plain");
                      if (id && canEdit) updateTask(id, { status: col.key });
                    }}
                    className="bg-slate-100 rounded-xl p-3 min-h-[420px] space-y-2.5"
                  >
                    <div className="flex justify-between items-center px-1">
                      <h3 className="font-semibold text-sm text-slate-700">{col.label}</h3>
                      <span className="text-xs bg-white px-2 py-0.5 rounded-full text-slate-500">{tasks.filter((t) => t.status === col.key).length}</span>
                    </div>
                    {tasks.filter((t) => t.status === col.key).map((t) => (
                      <div
                        key={t.id}
                        draggable={canEdit}
                        onDragStart={(e) => e.dataTransfer.setData("text/plain", t.id)}
                        onClick={() => openTask(t)}
                        className="bg-white p-3 rounded-lg shadow-sm border cursor-pointer hover:border-indigo-400 space-y-2"
                      >
                        <div className="flex items-start gap-2">
                          <input
                            type="checkbox"
                            checked={t.status === "done"}
                            disabled={!canEdit}
                            onClick={(e) => e.stopPropagation()}
                            onChange={() => toggleTaskDone(t)}
                            className="mt-1 h-4 w-4 accent-indigo-600"
                          />
                          <div className={`font-medium text-sm flex-1 ${t.status === "done" ? "line-through text-slate-400" : ""}`}>{t.title}</div>
                        </div>
                        <div className="flex justify-between text-xs text-slate-500">
                          <span className="uppercase font-semibold">{t.priority}</span>
                          <span>{members.find((m) => m.user_id === t.assignee_id)?.full_name || "Unassigned"}</span>
                        </div>
                      </div>
                    ))}
                  </div>
                ))}
              </div>
            ) : (
              <div className="bg-white rounded-xl border overflow-hidden">
                <table className="w-full text-sm">
                  <thead className="bg-slate-50 border-b text-left">
                    <tr>
                      <th className="p-3 w-8">
                        <input
                          type="checkbox"
                          checked={tasks.length > 0 && selectedTaskIds.length === tasks.length}
                          onChange={(e) => setSelectedTaskIds(e.target.checked ? tasks.map((t) => t.id) : [])}
                        />
                      </th>
                      <th className="p-3">Done</th>
                      <th className="p-3">Title</th>
                      <th className="p-3">Status</th>
                      <th className="p-3">Priority</th>
                      <th className="p-3">Assignee</th>
                      <th className="p-3">Due</th>
                    </tr>
                  </thead>
                  <tbody>
                    {tasks.map((t) => (
                      <tr key={t.id} className="border-b hover:bg-slate-50 cursor-pointer" onClick={() => openTask(t)}>
                        <td className="p-3" onClick={(e) => e.stopPropagation()}>
                          <input
                            type="checkbox"
                            checked={selectedTaskIds.includes(t.id)}
                            onChange={(e) => setSelectedTaskIds((prev) => (e.target.checked ? [...prev, t.id] : prev.filter((x) => x !== t.id)))}
                          />
                        </td>
                        <td className="p-3" onClick={(e) => e.stopPropagation()}>
                          <input type="checkbox" disabled={!canEdit} checked={t.status === "done"} onChange={() => toggleTaskDone(t)} className="h-4 w-4 accent-emerald-600" />
                        </td>
                        <td className={`p-3 font-medium ${t.status === "done" ? "line-through text-slate-400" : ""}`}>{t.title}</td>
                        <td className="p-3" onClick={(e) => e.stopPropagation()}>
                          <select disabled={!canEdit} className="border rounded px-2 py-1 text-xs" value={t.status} onChange={(e) => updateTask(t.id, { status: e.target.value as TaskStatus })}>
                            {STATUSES.map((s) => <option key={s.key} value={s.key}>{s.label}</option>)}
                          </select>
                        </td>
                        <td className="p-3 uppercase text-xs font-semibold">{t.priority}</td>
                        <td className="p-3">{members.find((m) => m.user_id === t.assignee_id)?.full_name || "-"}</td>
                        <td className="p-3 text-xs text-slate-500">{t.due_date ? t.due_date.slice(0, 10) : "-"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </main>
        </div>
      )}

      {tab === "my_tasks" && (
        <main className="p-6 max-w-5xl w-full mx-auto space-y-4">
          <h2 className="text-xl font-bold">My Assigned Tasks</h2>
          <div className="bg-white rounded-xl border divide-y">
            {myTasks.map((t) => (
              <div key={t.id} className="p-4 flex items-center justify-between gap-4 hover:bg-slate-50">
                <div className="flex items-center gap-3">
                  <input type="checkbox" disabled={!canEdit} checked={t.status === "done"} onChange={() => toggleTaskDone(t)} className="h-4 w-4 accent-indigo-600" />
                  <div className="cursor-pointer" onClick={() => openTask(t)}>
                    <div className={`font-medium ${t.status === "done" ? "line-through text-slate-400" : ""}`}>{t.title}</div>
                    <div className="text-xs text-slate-500">{t.project_name} • Priority: {t.priority.toUpperCase()}</div>
                  </div>
                </div>
                <span className="text-xs text-slate-500">{t.due_date ? t.due_date.slice(0, 10) : "No due date"}</span>
              </div>
            ))}
            {myTasks.length === 0 && <div className="p-6 text-sm text-slate-500">No tasks assigned to you in this organization.</div>}
          </div>
        </main>
      )}

      {tab === "team" && (
        <main className="p-6 max-w-5xl w-full mx-auto space-y-6">
          <div className="bg-white p-5 rounded-xl border space-y-4">
            <h2 className="text-lg font-bold">Organization Members</h2>
            <table className="w-full text-sm">
              <thead className="bg-slate-50 border-b text-left">
                <tr>
                  <th className="p-3">Name</th>
                  <th className="p-3">Email</th>
                  <th className="p-3">Role</th>
                  {isAdmin && <th className="p-3">Actions</th>}
                </tr>
              </thead>
              <tbody>
                {members.map((m) => (
                  <tr key={m.id} className="border-b">
                    <td className="p-3 font-medium">{m.full_name}</td>
                    <td className="p-3 text-slate-600">{m.email}</td>
                    <td className="p-3">
                      {isAdmin && m.user_id !== me.user.id ? (
                        <select className="border rounded px-2 py-1 text-xs" value={m.role} onChange={(e) => changeMemberRole(m.id, e.target.value as Role)}>
                          <option value="owner">Owner</option>
                          <option value="admin">Admin</option>
                          <option value="member">Member</option>
                          <option value="viewer">Viewer</option>
                        </select>
                      ) : (
                        <span className="uppercase text-xs bg-slate-100 px-2 py-0.5 rounded">{m.role}</span>
                      )}
                    </td>
                    {isAdmin && (
                      <td className="p-3">
                        {m.user_id !== me.user.id && <button onClick={() => removeMember(m.id)} className="text-xs text-red-600 hover:underline">Remove</button>}
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {isAdmin && (
            <div className="bg-white p-5 rounded-xl border space-y-4">
              <h3 className="text-lg font-bold">Invite Member</h3>
              <form onSubmit={sendInvite} className="flex flex-wrap gap-2">
                <input className="flex-1 border rounded-lg px-3 py-2 text-sm" type="email" placeholder="Invite email..." value={inviteForm.email} onChange={(e) => setInviteForm({ ...inviteForm, email: e.target.value })} required />
                <select className="border rounded-lg px-3 py-2 text-sm" value={inviteForm.role} onChange={(e) => setInviteForm({ ...inviteForm, role: e.target.value as Role })}>
                  <option value="admin">Admin</option>
                  <option value="member">Member</option>
                  <option value="viewer">Viewer</option>
                </select>
                <button className="bg-indigo-600 text-white px-4 py-2 rounded-lg text-sm font-medium">Send Invite</button>
              </form>
              <div className="space-y-1 text-xs text-slate-600">
                {invites.map((i) => (
                  <div key={i.id} className="p-2 bg-slate-50 rounded flex justify-between">
                    <span>{i.email} ({i.role})</span>
                    <span>{i.accepted ? "Accepted" : `Token: ${i.token}`}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </main>
      )}

      {projectModal && (
        <div className="fixed inset-0 bg-black/40 flex items-center justify-center p-4" onClick={() => setProjectModal(null)}>
          <form onSubmit={saveProject} className="bg-white rounded-xl max-w-md w-full p-6 space-y-4" onClick={(e) => e.stopPropagation()}>
            <h3 className="text-lg font-bold">{projectModal.mode === "create" ? "Create Project" : "Edit Project"}</h3>
            <input className="w-full border rounded-lg px-3 py-2 text-sm" placeholder="Project name" value={projectModal.name} onChange={(e) => setProjectModal({ ...projectModal, name: e.target.value })} required />
            <textarea className="w-full border rounded-lg px-3 py-2 text-sm" rows={3} placeholder="Project description..." value={projectModal.description} onChange={(e) => setProjectModal({ ...projectModal, description: e.target.value })} />
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setProjectModal(null)} className="px-4 py-2 text-sm border rounded-lg">Cancel</button>
              <button className="px-4 py-2 text-sm bg-indigo-600 text-white rounded-lg font-medium">Save</button>
            </div>
          </form>
        </div>
      )}

      {activeTask && (
        <div className="fixed inset-0 bg-black/40 flex items-center justify-center p-4" onClick={() => setActiveTask(null)}>
          <div className="bg-white rounded-xl max-w-lg w-full p-6 space-y-4" onClick={(e) => e.stopPropagation()}>
            <div className="flex justify-between items-start gap-2">
              <h3 className="text-lg font-bold">{activeTask.title}</h3>
              {canEdit && <button onClick={() => deleteTask(activeTask.id)} className="text-sm text-red-600">Delete</button>}
            </div>
            {activeTask.description && <p className="text-sm text-slate-600">{activeTask.description}</p>}
            <div className="grid grid-cols-2 gap-2 text-sm">
              <select disabled={!canEdit} className="border rounded-lg p-2" value={activeTask.status} onChange={(e) => updateTask(activeTask.id, { status: e.target.value as TaskStatus })}>
                {STATUSES.map((s) => <option key={s.key} value={s.key}>{s.label}</option>)}
              </select>
              <select disabled={!canEdit} className="border rounded-lg p-2" value={activeTask.priority} onChange={(e) => updateTask(activeTask.id, { priority: e.target.value as TaskPriority })}>
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
              </select>
              <select disabled={!canEdit} className="border rounded-lg p-2 col-span-2" value={activeTask.assignee_id || ""} onChange={(e) => updateTask(activeTask.id, { assignee_id: e.target.value || null })}>
                <option value="">Unassigned</option>
                {members.map((m) => <option key={m.user_id} value={m.user_id}>{m.full_name}</option>)}
              </select>
            </div>
            <div className="space-y-2 max-h-48 overflow-auto border-t pt-3">
              {comments.map((c) => (
                <div key={c.id} className="text-sm bg-slate-50 p-2.5 rounded-lg">
                  <span className="font-semibold">{c.user_name}: </span>{c.body}
                </div>
              ))}
              {comments.length === 0 && <p className="text-xs text-slate-400">No comments yet.</p>}
            </div>
            {canEdit && (
              <form onSubmit={addComment} className="flex gap-2">
                <input className="flex-1 border rounded-lg px-3 py-1.5 text-sm" placeholder="Add comment..." value={commentBody} onChange={(e) => setCommentBody(e.target.value)} />
                <button className="bg-indigo-600 text-white px-4 py-1.5 rounded-lg text-sm">Send</button>
              </form>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
