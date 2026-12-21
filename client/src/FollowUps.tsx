import { useCallback, useEffect, useState } from "react";
import { CalendarClock, CheckCircle2, Plus, RefreshCw } from "lucide-react";
import { useAuth } from "./AuthGate";

const API = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8001";
type FollowUp = { id: number; title: string; application_id?: number | null; application_label?: string | null; due_at: string; status: string };
type Application = { id: number; company: string; job_title: string };

export default function FollowUps() {
  const { token } = useAuth();
  const [items, setItems] = useState<FollowUp[]>([]);
  const [applications, setApplications] = useState<Application[]>([]);
  const [title, setTitle] = useState("");
  const [dueAt, setDueAt] = useState("");
  const [applicationId, setApplicationId] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const load = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const [followResponse, appResponse] = await Promise.all([
        fetch(API + "/api/reports/follow-ups", { headers: { Authorization: "Bearer " + token } }),
        fetch(API + "/api/automation/applications", { headers: { Authorization: "Bearer " + token } })
      ]);
      const followData = await followResponse.json();
      const appData = await appResponse.json();
      if (!followResponse.ok) throw new Error(followData.detail || "Could not load follow-ups.");
      setItems(followData.follow_ups || []);
      setApplications(appResponse.ok ? (appData.applications || []) : []);
    } catch (e) { setError(e instanceof Error ? e.message : "Could not load follow-ups."); }
    finally { setLoading(false); }
  }, [token]);

  useEffect(() => { void load(); }, [load]);

  async function create(event: React.FormEvent) {
    event.preventDefault(); setBusy(true); setError(""); setMessage("");
    try {
      if (!dueAt) throw new Error("Choose a due date and time.");
      const response = await fetch(API + "/api/reports/follow-ups", {
        method: "POST",
        headers: { Authorization: "Bearer " + token, "Content-Type": "application/json" },
        body: JSON.stringify({ title, due_at: new Date(dueAt).toISOString(), application_id: applicationId ? Number(applicationId) : null })
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not create follow-up.");
      setTitle(""); setDueAt(""); setApplicationId(""); setMessage("Follow-up reminder created."); await load();
    } catch (e) { setError(e instanceof Error ? e.message : "Could not create follow-up."); }
    finally { setBusy(false); }
  }

  async function complete(id: number) {
    setBusy(true); setError(""); setMessage("");
    try {
      const response = await fetch(API + "/api/reports/follow-ups/" + id + "/complete", { method: "PATCH", headers: { Authorization: "Bearer " + token } });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not complete reminder.");
      setItems(previous => previous.map(item => item.id === id ? { ...item, status: "completed" } : item));
    } catch (e) { setError(e instanceof Error ? e.message : "Could not complete reminder."); }
    finally { setBusy(false); }
  }

  const panel: React.CSSProperties = { background: "#111526", border: "1px solid #ffffff20", borderRadius: 14, padding: 18, color: "#edf0ff" };
  const field: React.CSSProperties = { width: "100%", minWidth: 0, boxSizing: "border-box", background: "#0c1020", color: "white", border: "1px solid #343b58", borderRadius: 8, padding: 11 };
  const ordered = [...items].sort((a,b) => new Date(a.due_at).getTime() - new Date(b.due_at).getTime());
  return <div style={{ display: "grid", gap: 16 }}>
    <section style={panel}>
      <div style={{ display: "flex", alignItems: "center", gap: 9, color: "#b6a4ff" }}><CalendarClock size={19}/><strong>Follow-up reminders</strong></div>
      <p style={{ color: "#9da7c1", fontSize: 12, lineHeight: 1.6 }}>Plan recruiter follow-ups and interview reminders. SR JobPilot records reminders; it does not send messages automatically.</p>
      <form onSubmit={create} style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(190px,1fr))", gap: 10, alignItems: "end" }}>
        <label style={{ display: "grid", gap: 6, fontSize: 11 }}>Reminder title<input required minLength={3} maxLength={300} value={title} onChange={e => setTitle(e.target.value)} placeholder="Follow up with recruiter" style={field}/></label>
        <label style={{ display: "grid", gap: 6, fontSize: 11 }}>Due date & time<input required type="datetime-local" value={dueAt} onChange={e => setDueAt(e.target.value)} style={field}/></label>
        <label style={{ display: "grid", gap: 6, fontSize: 11 }}>Related application<select value={applicationId} onChange={e => setApplicationId(e.target.value)} style={field}><option value="">No linked application</option>{applications.map(app => <option key={app.id} value={app.id}>{app.company} — {app.job_title}</option>)}</select></label>
        <button disabled={busy} style={{ display: "inline-flex", justifyContent: "center", alignItems: "center", gap: 7, padding: 12, border: 0, borderRadius: 8, color: "white", background: "#7558db", cursor: busy ? "wait" : "pointer" }}><Plus size={16}/> Add reminder</button>
      </form>
      {message && <p style={{ color: "#9ce2bc", fontSize: 11 }}>{message}</p>}
      {error && <p style={{ color: "#ffaaaa", fontSize: 11 }}>{error}</p>}
    </section>
    <section style={panel}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 10 }}><h3 style={{ margin: 0 }}>Your reminders</h3><button onClick={() => void load()} style={{ background: "#242b46", border: "1px solid #414a6d", color: "#dcd8ff", borderRadius: 8, padding: "8px 11px", cursor: "pointer" }}><RefreshCw size={14}/></button></div>
      {loading ? <p style={{ color: "#9da7c1" }}>Loading reminders…</p> : ordered.length === 0 ? <p style={{ color: "#9da7c1", fontSize: 12 }}>No reminders yet. Create one above.</p> : ordered.map(item => <div key={item.id} style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12, padding: "14px 0", borderTop: "1px solid #ffffff14" }}>
        <div><strong style={{ fontSize: 12, textDecoration: item.status === "completed" ? "line-through" : "none" }}>{item.title}</strong><div style={{ color: "#9da7c1", fontSize: 10, marginTop: 5 }}>{new Date(item.due_at).toLocaleString()} · {item.status}{item.application_label ? " · " + item.application_label : ""}</div></div>
        {item.status !== "completed" && <button disabled={busy} onClick={() => void complete(item.id)} style={{ display: "inline-flex", alignItems: "center", gap: 6, background: "#4bcb9a12", border: "1px solid #4bcb9a44", color: "#8ce0ba", borderRadius: 8, padding: "8px 10px", cursor: "pointer", whiteSpace: "nowrap" }}><CheckCircle2 size={14}/> Complete</button>}
      </div>)}
    </section>
  </div>;
}
