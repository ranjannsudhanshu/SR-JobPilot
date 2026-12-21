import { useCallback, useEffect, useRef, useState } from "react";
import { FileText, UploadCloud, Trash2, Sparkles, RefreshCw, UserRound, CheckCircle2, Download } from "lucide-react";
import { useAuth } from "./AuthGate";

const API = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8001";
type Profile = { id: number; profile_name: string; is_default: boolean };
type Resume = { id: number; filename: string; file_type: string; text_characters: number; uploaded_at: string; career_profile_id: number | null; profile_name?: string | null };

export default function ResumeStudio() {
  const { token } = useAuth();
  const inputRef = useRef<HTMLInputElement>(null);
  const [items, setItems] = useState<Resume[]>([]);
  const [profiles, setProfiles] = useState<Profile[]>([]);
  const [selectedProfileId, setSelectedProfileId] = useState<number | "">("");
  const [selectedResumeId, setSelectedResumeId] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [analysis, setAnalysis] = useState<any>(null);
  const headers = { Authorization: "Bearer " + token };

  const load = useCallback(async () => {
    try {
      const [resumeResponse, profileResponse] = await Promise.all([
        fetch(API + "/api/resume/list", { headers }),
        fetch(API + "/api/career-profiles/", { headers })
      ]);
      const [resumeData, profileData] = await Promise.all([resumeResponse.json(), profileResponse.json()]);
      if (!resumeResponse.ok) throw new Error(resumeData.detail || "Could not load resumes.");
      if (!profileResponse.ok) throw new Error(profileData.detail || "Could not load career profiles.");
      const resumeRows: Resume[] = resumeData.resumes || [];
      const profileRows: Profile[] = profileData.profiles || [];
      setItems(resumeRows); setProfiles(profileRows);
      setSelectedProfileId(current => current || profileRows.find(p => p.is_default)?.id || profileRows[0]?.id || "");
      setSelectedResumeId(current => current && resumeRows.some(r => r.id === current) ? current : resumeRows[0]?.id ?? null);
      setError("");
    } catch (err) { setError(err instanceof Error ? err.message : "Resume library unavailable."); }
  }, [token]);

  useEffect(() => { void load(); }, [load]);

  async function upload(file?: File) {
    if (!file) return;
    if (!/\.(pdf|docx)$/i.test(file.name)) { setError("Only PDF and DOCX files are supported."); return; }
    if (items.length >= 4) { setError("You can keep up to four resumes. Delete one to add another."); return; }
    if (!selectedProfileId) { setError("Create or select a career profile before uploading a resume."); return; }
    setBusy(true); setError(""); setMessage("");
    const body = new FormData(); body.append("file", file);
    try {
      const response = await fetch(API + "/api/resume/upload?profile_id=" + selectedProfileId, { method: "POST", headers, body });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Upload failed.");
      setMessage("Resume uploaded and linked to " + (data.resume.profile_name || "your selected profile") + ".");
      setSelectedResumeId(data.resume.id); await load();
    } catch (err) { setError(err instanceof Error ? err.message : "Upload failed."); }
    finally { setBusy(false); if (inputRef.current) inputRef.current.value = ""; }
  }

  async function downloadResume(item: Resume) {
    setError(""); setMessage("");
    try {
      const response = await fetch(API + "/api/resume/" + item.id + "/download", { headers });
      if (!response.ok) {
        let detail = "Could not download this resume.";
        try { const data = await response.json(); detail = data.detail || detail; } catch { /* Keep the safe fallback message. */ }
        throw new Error(detail);
      }
      const blob = await response.blob();
      const objectUrl = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = objectUrl;
      anchor.download = item.filename;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(objectUrl);
      setMessage("Resume download started.");
    } catch (err) { setError(err instanceof Error ? err.message : "Download failed."); }
  }

  async function remove(id: number) {
    if (!window.confirm("Delete this resume? Application history will remain.")) return;
    try {
      const response = await fetch(API + "/api/resume/" + id, { method: "DELETE", headers });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Delete failed.");
      setMessage("Resume deleted."); if (selectedResumeId === id) setAnalysis(null); await load();
    } catch (err) { setError(err instanceof Error ? err.message : "Delete failed."); }
  }

  async function moveResume(id: number, profileId: number) {
    try {
      const response = await fetch(API + "/api/resume/" + id + "/profile", { method: "PATCH", headers: { ...headers, "Content-Type": "application/json" }, body: JSON.stringify({ career_profile_id: profileId }) });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not move resume.");
      setMessage("Resume linked to " + data.profile_name + "."); setAnalysis(null); await load();
    } catch (err) { setError(err instanceof Error ? err.message : "Could not move resume."); }
  }

  async function analyze(id: number) {
    setError(""); setMessage(""); setBusy(true);
    try {
      const item = items.find(x => x.id === id);
      const targetProfile = item?.career_profile_id || selectedProfileId;
      const suffix = targetProfile ? "?profile_id=" + targetProfile : "";
      const response = await fetch(API + "/api/resume/analyze/" + id + suffix, { method: "POST", headers });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Analysis failed.");
      setAnalysis(data.candidate); setSelectedResumeId(id);
      setMessage("Extracted details saved to profile: " + data.profile_name + ". Please review them.");
    } catch (err) { setError(err instanceof Error ? err.message : "Analysis failed."); }
    finally { setBusy(false); }
  }

  const panel: React.CSSProperties = { background: "#111526", border: "1px solid #ffffff20", borderRadius: 16, padding: 22, color: "#edf0ff" };
  const inputStyle: React.CSSProperties = { background: "#0c1020", color: "white", border: "1px solid #343b58", borderRadius: 8, padding: 10 };
  return <div style={{ display: "grid", gap: 16 }}>
    <section style={panel}>
      <div style={{ color: "#b6a4ff", fontSize: 10, fontWeight: 800, letterSpacing: 1.3 }}>MULTI-RESUME WORKSPACE</div>
      <h2 style={{ margin: "9px 0" }}>Resume Library</h2>
      <p style={{ color: "#9da7c1", fontSize: 12 }}>Keep up to 4 resume versions. Every resume is linked to a separate career profile so matching and applications can use the correct document.</p>
      <label style={{ display: "grid", gap: 7, maxWidth: 460, color: "#c3c9dc", fontSize: 11, margin: "15px 0" }}><span><UserRound size={14} /> Upload this resume into profile</span><select value={selectedProfileId} onChange={e => setSelectedProfileId(Number(e.target.value))} style={inputStyle}>{profiles.map(p => <option key={p.id} value={p.id}>{p.profile_name}{p.is_default ? " · Default" : ""}</option>)}</select></label>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(150px,1fr))", gap: 10, margin: "16px 0" }}>
        {[0, 1, 2, 3].map(slot => { const resume = items[slot]; return <div key={slot} style={{ border: "1px dashed #62558e", borderRadius: 12, padding: 14, minHeight: 94, background: "#171b30" }}>
          <div style={{ color: "#b6a4ff", fontSize: 10, fontWeight: 800 }}>RESUME SLOT {slot + 1}</div>
          {resume ? <><strong style={{ display: "block", marginTop: 9, fontSize: 12, overflowWrap: "anywhere" }}>{resume.filename}</strong><span style={{ color: "#9da7c1", fontSize: 10 }}>{resume.file_type.toUpperCase()} · {resume.text_characters} chars</span><div style={{ color: "#b8a4ff", fontSize: 10, marginTop: 5 }}>{resume.profile_name || "Profile not assigned"}</div></> : <span style={{ display: "block", color: "#8791ac", fontSize: 11, marginTop: 12 }}>Available for upload</span>}
        </div>; })}
      </div>
      <input ref={inputRef} hidden type="file" accept=".pdf,.docx" onChange={e => void upload(e.target.files?.[0])} />
      <button onClick={() => inputRef.current?.click()} disabled={busy || items.length >= 4 || !profiles.length} style={{ background: "#7558db", color: "white", border: 0, borderRadius: 9, padding: "11px 15px", cursor: "pointer", opacity: items.length >= 4 ? .55 : 1 }}><UploadCloud size={16} /> {busy ? "Working…" : items.length >= 4 ? "4 resume limit reached" : "Upload resume to selected profile"}</button>
      <button onClick={() => void load()} style={{ marginLeft: 8, padding: 10, borderRadius: 8 }}><RefreshCw size={14} /> Refresh</button>
      {message && <p style={{ color: "#9ce2bc" }}>{message}</p>}{error && <p style={{ color: "#ffaaaa" }}>{error}</p>}
    </section>
    <section style={panel}>
      <h3>Manage resumes ({items.length}/4)</h3>
      {items.length === 0 ? <p style={{ color: "#9da7c1" }}>No resume uploaded yet. Create career profiles first, then upload a resume for each.</p> : items.map((item, index) => (
        <div key={item.id} style={{ display: "flex", alignItems: "center", gap: 12, padding: 12, borderTop: "1px solid #ffffff18", background: selectedResumeId === item.id ? "#25213c" : "transparent", borderRadius: 8 }}>
          <FileText /><div style={{ flex: 1, minWidth: 0 }}><strong>{index + 1}. {item.filename}</strong><div style={{ fontSize: 11, color: "#b6a4ff" }}>{item.profile_name || "Unassigned profile"}</div><div style={{ fontSize: 10, color: "#9da7c1" }}>{new Date(item.uploaded_at).toLocaleString()}</div><select aria-label="Move resume to profile" value={item.career_profile_id || ""} onChange={e => void moveResume(item.id, Number(e.target.value))} style={{ ...inputStyle, marginTop: 7, maxWidth: 260, fontSize: 10 }}>{profiles.map(p => <option key={p.id} value={p.id}>{p.profile_name}</option>)}</select></div>
          <button onClick={() => void downloadResume(item)} title="Download resume" style={{ padding: 8, borderRadius: 8 }}><Download size={16} /></button>
          <button onClick={() => void analyze(item.id)} disabled={busy} title="Analyze this resume" style={{ padding: 8, borderRadius: 8 }}><Sparkles size={16} /></button>
          <button onClick={() => void remove(item.id)} title="Delete resume" style={{ padding: 8, borderRadius: 8 }}><Trash2 size={16} /></button>
        </div>
      ))}
      <p style={{ color: "#8f99b4", fontSize: 11 }}>Analyze any resume separately. Its detected education, skills, experience, projects, certifications, achievements, languages and links are saved to its linked profile.</p>
    </section>
    {analysis && <section style={panel}><h3><CheckCircle2 size={17} /> Extracted resume details · Please review</h3>
      <div style={{ padding: 10, borderTop: "1px solid #ffffff18" }}><strong>CONTACT DETAILS</strong><p style={{ color: "#b5bdd2" }}>Name: {analysis.detected_name || "Not detected"}<br />Email: {analysis.resume_email || "Not detected"}<br />Phone: {analysis.phone || "Not detected"}<br />Links: {(analysis.professional_links || []).join(", ") || "Not detected"}</p></div>
      {(["summary", "education", "skills", "experience", "projects", "certifications", "achievements", "languages"] as const).map(key => <div key={key} style={{ padding: 10, borderTop: "1px solid #ffffff18" }}><strong>{key.replace(/_/g, " ").toUpperCase()}</strong><p style={{ whiteSpace: "pre-wrap", color: "#b5bdd2" }}>{analysis[key] || "Not detected — check the original resume text and section heading."}</p></div>)}
      <p style={{ color: "#9da7c1", fontSize: 11 }}>Text extraction is rule-based; verify names, dates and certificate details. Scanned/image-only PDFs still need OCR.</p>
    </section>}
  </div>;
}
