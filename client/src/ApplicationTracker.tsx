import { useCallback, useEffect, useState } from "react";
import { BriefcaseBusiness, ExternalLink, Plus, RefreshCw, CalendarDays, MessageSquareText, Download } from "lucide-react";
import { useAuth } from "./AuthGate";

const API = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8001";
type Application = { id: number; company: string; job_title: string; application_url: string | null; status: string; source?: string; notes: string | null; career_profile_id?: number | null; resume_document_id?: number | null; created_at: string; updated_at: string };
type Profile = { id: number; profile_name: string; is_default: boolean };
type Resume = { id: number; filename: string; career_profile_id: number | null; profile_name?: string | null };
const statuses = ["planning", "needs_review", "applied", "interview", "rejected", "offer", "withdrawn"];
const filterStatuses = [...statuses, "approved_to_apply", "submitted"];
const label = (value: string) => value.replace(/_/g, " ").replace(/\b\w/g, (letter: string) => letter.toUpperCase());

export default function ApplicationTracker() {
  const { token } = useAuth();
  const [items, setItems] = useState<Application[]>([]);
  const [profiles, setProfiles] = useState<Profile[]>([]);
  const [resumes, setResumes] = useState<Resume[]>([]);
  const [selectedProfileId, setSelectedProfileId] = useState<number | "">("");
  const [selectedResumeId, setSelectedResumeId] = useState<number | "">("");
  const [company, setCompany] = useState("");
  const [role, setRole] = useState("");
  const [url, setUrl] = useState("");
  const [notes, setNotes] = useState("");
  const [status, setStatus] = useState("planning");
  const [filter, setFilter] = useState("all");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [readiness, setReadiness] = useState<Record<number, any>>({});
  const [checkingId, setCheckingId] = useState<number | null>(null);
  const headers = { Authorization: "Bearer " + token, "Content-Type": "application/json" };

  const load = useCallback(async () => {
    try {
      const [response, profileResponse, resumeResponse] = await Promise.all([
        fetch(API + "/api/automation/applications", { headers: { Authorization: "Bearer " + token } }),
        fetch(API + "/api/career-profiles/", { headers: { Authorization: "Bearer " + token } }),
        fetch(API + "/api/resume/list", { headers: { Authorization: "Bearer " + token } })
      ]);
      const [data, profileData, resumeData] = await Promise.all([response.json(), profileResponse.json(), resumeResponse.json()]);
      if (!response.ok) throw new Error(data.detail || "Could not load applications.");
      if (!profileResponse.ok) throw new Error(profileData.detail || "Could not load profiles.");
      if (!resumeResponse.ok) throw new Error(resumeData.detail || "Could not load resumes.");
      setItems(data.applications || []);
      const profileRows: Profile[] = profileData.profiles || [];
      const resumeRows: Resume[] = resumeData.resumes || [];
      setProfiles(profileRows); setResumes(resumeRows);
      const activeProfile = profileRows.find(p => p.id === selectedProfileId) || profileRows.find(p => p.is_default) || profileRows[0];
      setSelectedProfileId(activeProfile?.id || "");
      setSelectedResumeId(current => current || resumeRows.find(r => r.career_profile_id === activeProfile?.id)?.id || "");
      setError("");
    } catch (err) { setError(err instanceof Error ? err.message : "Application tracker unavailable."); }
  }, [token, selectedProfileId]);
  useEffect(() => { void load(); }, [load]);

  async function addApplication(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError(""); setMessage("");
    try {
      const response = await fetch(API + "/api/automation/applications", { method: "POST", headers, body: JSON.stringify({ company, job_title: role, application_url: url, notes, status, career_profile_id: selectedProfileId || null, resume_document_id: selectedResumeId || null }) });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not add application.");
      setCompany(""); setRole(""); setUrl(""); setNotes(""); setStatus("planning");
      setMessage("Application added to your tracker."); await load();
    } catch (err) { setError(err instanceof Error ? err.message : "Could not add application."); }
    finally { setBusy(false); }
  }


  async function checkReadiness(id: number) {
    setCheckingId(id); setError(""); setMessage("");
    try {
      const response = await fetch(API + "/api/automation/applications/" + id + "/readiness", { headers: { Authorization: "Bearer " + token } });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not check application readiness.");
      setReadiness(current => ({ ...current, [id]: data }));
    } catch (err) { setError(err instanceof Error ? err.message : "Readiness check failed."); }
    finally { setCheckingId(null); }
  }

  async function downloadAutofillPackage(id: number) {
    setCheckingId(id); setError(""); setMessage("");
    try {
      const response = await fetch(API + "/api/automation/applications/" + id + "/autofill-package", {
        headers: { Authorization: "Bearer " + token },
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not prepare the autofill package.");
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const objectUrl = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = objectUrl;
      link.download = "sr-jobpilot-autofill-" + id + ".json";
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(objectUrl);
      setMessage("Autofill package downloaded. Run the local application-agent to fill the supported form; it will not submit.");
    } catch (err) { setError(err instanceof Error ? err.message : "Could not prepare autofill package."); }
    finally { setCheckingId(null); }
  }

  async function approveApplication(id: number) {
    setError(""); setMessage(""); setCheckingId(id);
    try {
      const readinessResponse = await fetch(API + "/api/automation/applications/" + id + "/readiness", { headers: { Authorization: "Bearer " + token } });
      const readinessData = await readinessResponse.json();
      if (!readinessResponse.ok) throw new Error(readinessData.detail || "Could not check application readiness.");
      setReadiness(current => ({ ...current, [id]: readinessData }));
      if (!readinessData.ready_for_review) {
        const missing = (readinessData.required_items || []).join(", ");
        throw new Error("Approval blocked. Complete required items: " + (missing || "review your profile and resume."));
      }
      const response = await fetch(API + "/api/automation/applications/" + id + "/approve", { method: "POST", headers: { Authorization: "Bearer " + token } });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not approve application.");
      setItems(current => current.map(item => item.id === id ? { ...item, status: "approved_to_apply", updated_at: new Date().toISOString(), notes: item.notes || "" } : item));
      setMessage(data.message || "Application passed readiness and was approved for manual submission.");
    } catch (err) { setError(err instanceof Error ? err.message : "Approval failed."); }
    finally { setCheckingId(null); }
  }

  async function confirmSubmission(id: number) {
    const reference = window.prompt(
      "Paste the employer confirmation ID, confirmation URL, or other proof reference. Do not enter passwords or OTPs."
    );
    if (!reference || reference.trim().length < 3) return;

    setError("");
    setMessage("");
    try {
      const response = await fetch(
        API + "/api/automation/applications/" + id + "/confirm-submission",
        {
          method: "POST",
          headers,
          body: JSON.stringify({
            confirm_submission: true,
            confirmation_reference: reference.trim(),
          }),
        }
      );
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail || "Could not record submission.");
      }
      setItems((current) =>
        current.map((item) =>
          item.id === id
            ? { ...item, status: "submitted", updated_at: new Date().toISOString() }
            : item
        )
      );
      setMessage(data.message || "Submission confirmation recorded.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not record submission.");
    }
  }

  async function scheduleFollowUp(item: Application) {
    const suggested = new Date(Date.now() + 7 * 86400000); suggested.setHours(10, 0, 0, 0);
    const entered = window.prompt("Enter follow-up date and time (YYYY-MM-DDTHH:mm)", suggested.toISOString().slice(0, 16));
    if (!entered) return;
    const due = new Date(entered);
    if (!Number.isFinite(due.getTime()) || due <= new Date()) { setError("Choose a valid future date and time."); return; }
    setError(""); setMessage("");
    try {
      const response = await fetch(API + "/api/automation/applications/" + item.id + "/follow-up", { method: "POST", headers, body: JSON.stringify({ due_at: due.toISOString() }) });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not create reminder.");
      setMessage(data.message || "Follow-up reminder created.");
    } catch (err) { setError(err instanceof Error ? err.message : "Could not create reminder."); }
  }

  async function updateStatus(id: number, nextStatus: string) {
    setError(""); setMessage("");
    try {
      const response = await fetch(API + "/api/automation/applications/" + id, { method: "PATCH", headers, body: JSON.stringify({ status: nextStatus }) });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not update status.");
      setItems((current) => current.map((item) => item.id === id ? { ...item, status: nextStatus, updated_at: new Date().toISOString() } : item));
      setMessage("Application status updated.");
    } catch (err) { setError(err instanceof Error ? err.message : "Could not update status."); }
  }

  const visible = filter === "all" ? items : items.filter((item) => item.status === filter);
  const panel: React.CSSProperties = { background: "#111526", border: "1px solid #ffffff20", borderRadius: 15, padding: 18, color: "#edf0ff" };
  const field: React.CSSProperties = { width: "100%", boxSizing: "border-box", background: "#0c1020", color: "white", border: "1px solid #343b58", borderRadius: 8, padding: 10 };
  return <div style={{ display: "grid", gap: 15 }}>
    <section style={panel}><div style={{ color: "#b6a4ff", fontSize: 10, fontWeight: 800, letterSpacing: 1.2 }}>CAREER PIPELINE</div><h2 style={{ margin: "8px 0" }}>Application Tracker</h2><p style={{ color: "#9da7c1", fontSize: 12 }}>Track applications, interviews, offers and follow-ups. Approval only marks an application ready for you to apply; it does not submit to an employer. “Submitted” is recorded only with an employer confirmation reference.</p>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(110px,1fr))", gap: 9, marginTop: 15 }}>{[["Total", items.length], ["Submitted", items.filter(x => x.status === "submitted" || x.status === "applied").length], ["Interviews", items.filter(x => x.status === "interview").length], ["Offers", items.filter(x => x.status === "offer").length]].map(([name, count]) => <div key={String(name)} style={{ background: "#191e34", borderRadius: 10, padding: 12 }}><div style={{ color: "#9da7c1", fontSize: 10 }}>{name}</div><strong style={{ fontSize: 23 }}>{count}</strong></div>)}</div>
    </section>
    <form onSubmit={addApplication} style={{ ...panel, display: "grid", gap: 11 }}><h3 style={{ margin: 0, display: "flex", gap: 8, alignItems: "center" }}><Plus size={17} /> Add an application</h3>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(190px,1fr))", gap: 10 }}>
        <label style={{ fontSize: 11 }}>Career profile<select required value={selectedProfileId} onChange={e => { const id = Number(e.target.value); setSelectedProfileId(id); setSelectedResumeId(resumes.find(r => r.career_profile_id === id)?.id || ""); }} style={{ ...field, marginTop: 6 }}><option value="">Select profile</option>{profiles.map(p => <option key={p.id} value={p.id}>{p.profile_name}{p.is_default ? " · Default" : ""}</option>)}</select></label>
        <label style={{ fontSize: 11 }}>Resume to use<select value={selectedResumeId} onChange={e => setSelectedResumeId(e.target.value ? Number(e.target.value) : "")} style={{ ...field, marginTop: 6 }}><option value="">No resume linked</option>{resumes.filter(r => r.career_profile_id === selectedProfileId).map(r => <option key={r.id} value={r.id}>{r.filename}</option>)}</select></label>
      </div>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(190px,1fr))", gap: 10 }}><label style={{ fontSize: 11 }}>Company *<input required value={company} onChange={e => setCompany(e.target.value)} placeholder="Company name" style={{ ...field, marginTop: 6 }} /></label><label style={{ fontSize: 11 }}>Job role *<input required value={role} onChange={e => setRole(e.target.value)} placeholder="SOC Analyst Intern" style={{ ...field, marginTop: 6 }} /></label><label style={{ fontSize: 11 }}>Application URL<input value={url} onChange={e => setUrl(e.target.value)} placeholder="https://…" style={{ ...field, marginTop: 6 }} /></label><label style={{ fontSize: 11 }}>Current status<select value={status} onChange={e => setStatus(e.target.value)} style={{ ...field, marginTop: 6 }}>{statuses.map(s => <option key={s} value={s}>{label(s)}</option>)}</select></label></div>
      <label style={{ fontSize: 11 }}>Notes / follow-up details<textarea value={notes} onChange={e => setNotes(e.target.value)} rows={2} placeholder="Recruiter contact, next follow-up date, interview notes…" style={{ ...field, marginTop: 6, resize: "vertical" }} /></label>
      <button disabled={busy} style={{ justifySelf: "start", background: "#7558db", color: "white", border: 0, borderRadius: 8, padding: "10px 14px", cursor: "pointer" }}><Plus size={15} /> {busy ? "Adding…" : "Add to tracker"}</button>
    </form>
    <section style={panel}><div style={{ display: "flex", justifyContent: "space-between", gap: 10, alignItems: "center", flexWrap: "wrap" }}><div><h3 style={{ margin: 0 }}>Your applications ({visible.length})</h3><p style={{ color: "#9da7c1", fontSize: 11 }}>Update each status as your application progresses.</p></div><div style={{ display: "flex", gap: 8 }}><select value={filter} onChange={e => setFilter(e.target.value)} style={{ ...field, width: "auto" }}><option value="all">All statuses</option>{filterStatuses.map(s => <option key={s} value={s}>{label(s)}</option>)}</select><button onClick={() => void load()} style={{ padding: 9, borderRadius: 8 }}><RefreshCw size={15} /></button></div></div>
      {visible.length === 0 ? <p style={{ color: "#9da7c1", padding: 15 }}>No applications in this view yet. Add your first entry above or prepare one from an email lead.</p> : <div style={{ display: "grid", gap: 10 }}>{visible.map(item => <article key={item.id} style={{ background: "#171c30", border: "1px solid #ffffff18", borderRadius: 11, padding: 14, display: "grid", gap: 10 }}><div style={{ display: "flex", justifyContent: "space-between", gap: 10, flexWrap: "wrap" }}><div><strong style={{ fontSize: 15 }}>{item.job_title}</strong><div style={{ color: "#b6a4ff", fontSize: 12 }}>{item.company}<div style={{ color: "#9da7c1", fontSize: 10, marginTop: 4 }}>Profile: {profiles.find(p => p.id === item.career_profile_id)?.profile_name || "Not linked"} · Resume: {resumes.find(r => r.id === item.resume_document_id)?.filename || "Not linked"}</div></div></div><label style={{ fontSize: 10, color: "#9da7c1" }}>STATUS<select value={item.status} onChange={e => void updateStatus(item.id, e.target.value)} style={{ ...field, display: "block", marginTop: 4 }}>{item.status === "approved_to_apply" && <option value="approved_to_apply" disabled>Approved to apply</option>}{statuses.filter(s => s !== "approved_to_apply").map(s => <option key={s} value={s}>{label(s)}</option>)}</select></label></div>
      <div style={{ color: "#929db8", fontSize: 10, display: "flex", gap: 14, flexWrap: "wrap" }}><span><CalendarDays size={12} /> Added {new Date(item.created_at).toLocaleDateString()}</span><span>Updated {new Date(item.updated_at).toLocaleDateString()}</span><span>Source: {item.source || "Manual entry"}</span></div>
      {item.notes && <div style={{ color: "#c2c9dc", fontSize: 11, display: "flex", gap: 7 }}><MessageSquareText size={14} />{item.notes}</div>}
      {readiness[item.id] && <div style={{ background: "#0c1425", border: "1px solid #52638a66", borderRadius: 9, padding: 12, display: "grid", gap: 7 }}><div style={{ display: "flex", justifyContent: "space-between", gap: 10, flexWrap: "wrap" }}><strong style={{ color: "#d8ceff", fontSize: 12 }}>Application readiness · {readiness[item.id].readiness_score}%</strong><span style={{ color: "#9da7c1", fontSize: 10 }}>Detected: {readiness[item.id].ats_platform}</span></div>{readiness[item.id].required_items?.length > 0 && <div style={{ color: "#ffcb9a", fontSize: 11 }}>Required: {readiness[item.id].required_items.join(" · ")}</div>}{readiness[item.id].recommended_items?.length > 0 && <div style={{ color: "#c3cbea", fontSize: 11 }}>Recommended: {readiness[item.id].recommended_items.join(" · ")}</div>}<div style={{ color: "#9da7c1", fontSize: 10 }}>{readiness[item.id].next_step}</div><div style={{ color: "#e4b77a", fontSize: 10 }}>{readiness[item.id].notice}</div></div>}<div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}><button disabled={checkingId === item.id} onClick={() => void checkReadiness(item.id)} style={{ background: "#1e3040", color: "#c6eaff", border: "1px solid #5ba4d866", borderRadius: 7, padding: "8px 10px", cursor: "pointer", fontSize: 10 }}>{checkingId === item.id ? "Checking..." : "Check apply readiness"}</button><button disabled={checkingId === item.id} onClick={() => void downloadAutofillPackage(item.id)} style={{ background: "#302653", color: "#e1d8ff", border: "1px solid #9278e066", borderRadius: 7, padding: "8px 10px", cursor: "pointer", fontSize: 10 }}><Download size={13} /> {checkingId === item.id ? "Preparing..." : "Prepare automatic form fill"}</button><button onClick={() => void scheduleFollowUp(item)} style={{ background: "#292447", color: "#d8ceff", border: "1px solid #7558db66", borderRadius: 7, padding: "8px 10px", cursor: "pointer", fontSize: 10 }}><CalendarDays size={13} /> Set follow-up reminder</button>{item.application_url && <a href={item.application_url} target="_blank" rel="noreferrer" style={{ color: "#b6a4ff", fontSize: 11, textDecoration: "none" }}>Open application link <ExternalLink size={13} /></a>}{item.status === "approved_to_apply" && <button onClick={() => void confirmSubmission(item.id)} style={{ justifySelf: "start", background: "#245b48", color: "#d7ffea", border: "1px solid #4bcb9a66", borderRadius: 8, padding: "9px 12px", cursor: "pointer" }}>I submitted — record confirmation</button>}{["planning", "needs_review"].includes(item.status) && item.application_url && <button onClick={() => void approveApplication(item.id)} style={{ justifySelf: "start", background: "#7558db", color: "white", border: 0, borderRadius: 7, padding: "8px 11px", cursor: "pointer", fontSize: 10 }}>{checkingId === item.id ? "Checking…" : "Check readiness & approve"}</button>}</div></article>)}</div>}
    </section>
    {message && <p style={{ color: "#9ce2bc", margin: 0 }}>{message}</p>}{error && <p style={{ color: "#ffaaaa", margin: 0 }}>{error}</p>}
  </div>;
}
