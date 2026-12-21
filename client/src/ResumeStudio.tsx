import { useCallback, useEffect, useRef, useState } from "react";
import { FileText, UploadCloud, Trash2, Sparkles, RefreshCw } from "lucide-react";
import { useAuth } from "./AuthGate";

const API = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8001";
type Resume = { id: number; filename: string; file_type: string; text_characters: number; uploaded_at: string };

export default function ResumeStudio() {
  const { token } = useAuth();
  const inputRef = useRef<HTMLInputElement>(null);
  const [items, setItems] = useState<Resume[]>([]);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [analysis, setAnalysis] = useState<any>(null);
  const headers = { Authorization: "Bearer " + token };

  const load = useCallback(async () => {
    try {
      const response = await fetch(API + "/api/resume/list", { headers });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not load resumes.");
      setItems(data.resumes || []);
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Resume library unavailable.");
    }
  }, [token]);

  useEffect(() => { void load(); }, [load]);

  async function upload(file?: File) {
    if (!file) return;
    if (!/\.(pdf|docx)$/i.test(file.name)) { setError("Only PDF and DOCX files are supported."); return; }
    if (items.length >= 4) { setError("You can keep up to four resumes. Delete one to add another."); return; }
    setBusy(true); setError(""); setMessage("");
    const body = new FormData(); body.append("file", file);
    try {
      const response = await fetch(API + "/api/resume/upload", { method: "POST", headers, body });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Upload failed.");
      setMessage("Resume uploaded and text extracted successfully.");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setBusy(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  }

  async function remove(id: number) {
    if (!window.confirm("Delete this resume?")) return;
    try {
      const response = await fetch(API + "/api/resume/" + id, { method: "DELETE", headers });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Delete failed.");
      setMessage("Resume deleted."); await load();
    } catch (err) { setError(err instanceof Error ? err.message : "Delete failed."); }
  }

  async function analyze() {
    setError(""); setMessage("");
    try {
      const response = await fetch(API + "/api/resume/analyze", { method: "POST", headers });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Analysis failed.");
      setAnalysis(data.candidate); setMessage(data.message || "Resume analysis complete.");
    } catch (err) { setError(err instanceof Error ? err.message : "Analysis failed."); }
  }

  const panel: React.CSSProperties = { background: "#111526", border: "1px solid #ffffff20", borderRadius: 16, padding: 22, color: "#edf0ff" };
  return (
    <div style={{ display: "grid", gap: 16 }}>
      <section style={panel}>
        <div style={{ color: "#b6a4ff", fontSize: 10, fontWeight: 800, letterSpacing: 1.3 }}>YOUR DOCUMENT WORKSPACE</div>
        <h2 style={{ margin: "9px 0" }}>Resume Library</h2>
        <p style={{ color: "#9da7c1", fontSize: 12 }}>Keep up to 4 resume versions in one place. Upload PDF or DOCX files (maximum 5 MB each).</p>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(150px,1fr))", gap: 10, margin: "16px 0" }}>
          {[0, 1, 2, 3].map((slot) => {
            const resume = items[slot];
            return <div key={slot} style={{ border: "1px dashed #62558e", borderRadius: 12, padding: 14, minHeight: 94, background: "#171b30" }}>
              <div style={{ color: "#b6a4ff", fontSize: 10, fontWeight: 800 }}>RESUME SLOT {slot + 1}</div>
              {resume ? <><strong style={{ display: "block", marginTop: 9, fontSize: 12, overflowWrap: "anywhere" }}>{resume.filename}</strong><span style={{ color: "#9da7c1", fontSize: 10 }}>{resume.file_type.toUpperCase()} · {resume.text_characters} chars</span></> : <span style={{ display: "block", color: "#8791ac", fontSize: 11, marginTop: 12 }}>Available for upload</span>}
            </div>;
          })}
        </div>
        <input ref={inputRef} hidden type="file" accept=".pdf,.docx" onChange={(event) => void upload(event.target.files?.[0])} />
        <button onClick={() => inputRef.current?.click()} disabled={busy || items.length >= 4} style={{ background: "#7558db", color: "white", border: 0, borderRadius: 9, padding: "11px 15px", cursor: "pointer", opacity: items.length >= 4 ? .55 : 1 }}>
          <UploadCloud size={16} /> {busy ? "Uploading…" : items.length >= 4 ? "4 resume limit reached" : "Upload another resume"}
        </button>
        <button onClick={() => void load()} style={{ marginLeft: 8, padding: 10, borderRadius: 8 }}><RefreshCw size={14} /> Refresh</button>
        {message && <p style={{ color: "#9ce2bc" }}>{message}</p>}
        {error && <p style={{ color: "#ffaaaa" }}>{error}</p>}
      </section>
      <section style={panel}>
        <h3>Manage your resumes ({items.length}/4)</h3>
        {items.length === 0 ? <p style={{ color: "#9da7c1" }}>No resume uploaded yet.</p> : items.map((item, index) => (
          <div key={item.id} style={{ display: "flex", alignItems: "center", gap: 12, padding: 12, borderTop: "1px solid #ffffff18" }}>
            <FileText /><div style={{ flex: 1, minWidth: 0 }}><strong>{index + 1}. {item.filename}</strong><div style={{ fontSize: 11, color: "#9da7c1" }}>{new Date(item.uploaded_at).toLocaleString()}</div></div>
            <button onClick={() => void remove(item.id)} title="Delete resume"><Trash2 size={16} /></button>
          </div>
        ))}
        <button disabled={!items.length} onClick={() => void analyze()} style={{ marginTop: 12, background: "#282344", color: "#d8ceff", padding: 10, borderRadius: 8, border: "1px solid #6c58a8" }}><Sparkles size={15} /> Analyze latest uploaded resume</button>
        <p style={{ color: "#8f99b4", fontSize: 11 }}>Resume analysis updates your career profile with detected education, skills, experience and projects. Review the extracted details before using them.</p>
      </section>
      {analysis && <section style={panel}><h3>Extracted resume details · Please review</h3>
        <div style={{ padding: 10, borderTop: "1px solid #ffffff18" }}><strong>CONTACT DETAILS</strong><p style={{ color: "#b5bdd2" }}>Name: {analysis.detected_name || "Not detected"}<br />Email: {analysis.resume_email || "Not detected"}<br />Phone: {analysis.phone || "Not detected"}<br />Links: {(analysis.professional_links || []).join(", ") || "Not detected"}</p></div>
        {(["summary", "education", "skills", "experience", "projects", "certifications", "achievements", "languages"] as const).map((key) => <div key={key} style={{ padding: 10, borderTop: "1px solid #ffffff18" }}><strong>{key.replaceAll("_", " ").toUpperCase()}</strong><p style={{ whiteSpace: "pre-wrap", color: "#b5bdd2" }}>{analysis[key] || "Not detected — check the original resume text and section heading."}</p></div>)}
        <p style={{ color: "#9da7c1", fontSize: 11 }}>Detected sections: {(analysis.found_sections || []).join(", ") || "None"}. Text extraction is rule-based; verify names, dates, certificate titles and issuer details against your original document. Scanned/image-only PDFs need OCR and may not be readable yet.</p>
      </section>}
    </div>
  );
}
