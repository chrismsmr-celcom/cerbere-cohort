import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { ClipboardList, Plus, RefreshCw, RotateCcw } from "lucide-react";
import { api } from "../lib/api";
import { Card, Empty, PageHead, TableSkeleton, Tag, useToast } from "../components/ui";

type Task = {
  task_id: string; title: string; payload: unknown;
  status: "pending" | "assigned" | "running" | "completed" | "failed";
  assigned_agent_id: string | null; lease_expires_at: number | null;
  fencing_token: number; attempt_count: number; result: unknown; error: string | null;
  created_at: number; updated_at: number;
};
type TaskEvent = { event_id: string; task_id: string; agent_id: string | null; action: string; fencing_token: number; payload: Record<string, unknown>; created_at: number };

const statusTone: Record<Task["status"], "default" | "ok" | "warn" | "err"> = {
  pending: "default", assigned: "warn", running: "warn", completed: "ok", failed: "err",
};
const dateTime = (value: number | null) => value ? new Date(value * 1000).toLocaleString() : "—";
const pretty = (value: unknown) => JSON.stringify(value ?? {}, null, 2);

export default function Tasks() {
  const toast = useToast();
  const [items, setItems] = useState<Task[]>([]);
  const [events, setEvents] = useState<TaskEvent[]>([]);
  const [selected, setSelected] = useState("");
  const [loading, setLoading] = useState(true);
  const [eventsLoading, setEventsLoading] = useState(false);
  const [error, setError] = useState("");
  const [title, setTitle] = useState("");
  const [payloadText, setPayloadText] = useState("{}");
  const [creating, setCreating] = useState(false);
  const [retrying, setRetrying] = useState("");

  const load = useCallback(async (preferredId?: string) => {
    setLoading(true); setError("");
    try {
      const result = await api<{ items: Task[] }>("/tasks?limit=100");
      const next = result.items || [];
      setItems(next);
      setSelected((current) => {
        const wanted = preferredId || current;
        return next.some((task) => task.task_id === wanted) ? wanted : next[0]?.task_id || "";
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load tasks.");
    } finally { setLoading(false); }
  }, []);

  useEffect(() => { void load(); }, [load]);
  const active = items.find((task) => task.task_id === selected) || null;

  const loadEvents = useCallback(async (taskId: string) => {
    if (!taskId) { setEvents([]); return; }
    setEventsLoading(true);
    try {
      const result = await api<{ items: TaskEvent[] }>(`/tasks/${encodeURIComponent(taskId)}/events`);
      setEvents(result.items || []);
    } catch (err) {
      setEvents([]);
      setError(err instanceof Error ? err.message : "Unable to load task events.");
    } finally { setEventsLoading(false); }
  }, []);
  useEffect(() => { void loadEvents(selected); }, [selected, loadEvents]);

  const create = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    let payload: unknown;
    try { payload = JSON.parse(payloadText); }
    catch { setError("Payload must be valid JSON."); return; }
    setCreating(true); setError("");
    try {
      const created = await api<Task>("/tasks", {
        method: "POST",
        headers: { "Idempotency-Key": crypto.randomUUID() },
        body: JSON.stringify({ title: title.trim(), payload }),
      });
      setTitle(""); setPayloadText("{}"); toast("Task created");
      await load(created.task_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to create task.");
    } finally { setCreating(false); }
  };

  const retry = async (task: Task) => {
    if (task.status !== "failed") return;
    setRetrying(task.task_id); setError("");
    try {
      await api(`/tasks/${encodeURIComponent(task.task_id)}/retry`, { method: "POST" });
      toast("Task requeued"); await load(task.task_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to retry task.");
    } finally { setRetrying(""); }
  };

  return <div className="page">
    <PageHead title="Tasks" description="Create and track work assigned to Cohort agents." actions={
      <button className="btn btn-secondary" type="button" onClick={() => void load()} disabled={loading}><RefreshCw size={14} />Refresh</button>
    } />
    <div className="notice" style={{ marginBottom: 16 }}>
      <strong>Task ownership stays with agents.</strong> Create work here; an authenticated agent claims it through Cohort and receives its lease and fencing token. Workspace users cannot claim tasks on behalf of an agent.
    </div>
    {error && <div className="notice warn" role="alert" style={{ marginBottom: 16 }}>{error}</div>}
    <div className="grid">
      <Card className="c5" title="Create a task" description="Add a unit of work to this workspace.">
        <form className="stack" onSubmit={(event) => void create(event)} style={{ padding: "0 24px 20px", gap: 12 }}>
          <label className="field">Task title
            <input value={title} onChange={(event) => setTitle(event.target.value)} required maxLength={200} placeholder="e.g. Test GitHub publication gateway" />
          </label>
          <label className="field">Payload <span className="muted">(JSON)</span>
            <textarea value={payloadText} onChange={(event) => setPayloadText(event.target.value)} rows={8} spellCheck={false} style={{ fontFamily: "var(--data)", resize: "vertical" }} />
          </label>
          <button className="btn btn-primary" type="submit" disabled={creating || !title.trim()}><Plus size={15} />{creating ? "Creating…" : "Create task"}</button>
        </form>
      </Card>
      <Card className="c7" title="Task queue" description={`${items.length} task${items.length === 1 ? "" : "s"} in this workspace`}>
        {loading ? <TableSkeleton rows={4} /> : items.length === 0 ? <Empty icon={<ClipboardList size={20} />} title="No tasks yet">Create the first task. Connected agents can discover and claim pending work.</Empty> :
          <div className="tbl-wrap"><table><thead><tr><th>Task</th><th>Status</th><th>Agent</th><th>Attempts</th><th /></tr></thead><tbody>
            {items.map((task) => <tr key={task.task_id}>
              <td><button className="btn-link" type="button" onClick={() => setSelected(task.task_id)}><strong>{task.title}</strong></button><small className="muted" style={{ display: "block" }}>{task.task_id.slice(0, 8)} · {dateTime(task.created_at)}</small></td>
              <td><Tag tone={statusTone[task.status]}>{task.status}</Tag></td>
              <td>{task.assigned_agent_id || "—"}</td><td className="num">{task.attempt_count}</td>
              <td><div className="cell-actions">
                <button className="btn-link" type="button" onClick={() => setSelected(task.task_id)}>Details</button>
                {task.status === "failed" && <button className="btn-link" type="button" disabled={retrying === task.task_id} onClick={() => void retry(task)}><RotateCcw size={13} />Retry</button>}
              </div></td>
            </tr>)}
          </tbody></table></div>}
      </Card>
      {active && <Card className="c12" title={active.title} description={`Task ${active.task_id}`}>
        <div className="grid" style={{ padding: "0 24px 20px" }}>
          <div className="c6 stack">
            <div className="row wrap"><Tag tone={statusTone[active.status]}>{active.status}</Tag><span className="muted">Attempt {active.attempt_count}</span><span className="muted">Fencing token {active.fencing_token}</span></div>
            <div><strong>Assigned agent</strong><p className="muted">{active.assigned_agent_id || "Not claimed"}</p></div>
            <div><strong>Lease expires</strong><p className="muted">{dateTime(active.lease_expires_at)}</p></div>
            <div><strong>Updated</strong><p className="muted">{dateTime(active.updated_at)}</p></div>
            {active.error && <div className="notice warn">{active.error}</div>}
            {active.result !== null && <div><strong>Result</strong><pre className="code">{pretty(active.result)}</pre></div>}
          </div>
          <div className="c6 stack">
            <strong>Task payload</strong><pre className="code">{pretty(active.payload)}</pre>
            <strong>Lifecycle events</strong>
            {eventsLoading ? <TableSkeleton rows={2} /> : events.length ? <div className="stack" style={{ gap: 8 }}>{events.map((item) => <div key={item.event_id} className="notice">
              <div className="row between"><strong>{item.action}</strong><small className="muted">{dateTime(item.created_at)}</small></div>
              <small className="muted">{item.agent_id || "Workspace"} · fencing token {item.fencing_token}</small>
            </div>)}</div> : <p className="muted">No lifecycle events.</p>}
          </div>
        </div>
      </Card>}
    </div>
  </div>;
}
