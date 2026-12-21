import { useCallback, useEffect, useState } from "react";
import { RefreshCw, Save, UserRound, GraduationCap, Code2, BriefcaseBusiness, Target, Plus, Trash2, Star } from "lucide-react";
import { useAuth } from "./AuthGate";

const API = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8001";
type Profile = {
  id: number; profile_name: string; contact_name: string | null; contact_email: string | null; contact_phone: string | null; headline: string | null; summary: string | null;
  education: string | null; skills: string | null; experience: string | null; projects: string | null;
  certifications: string | null; achievements: string | null; languages: string | null;
  professional_links: string | null; preferred_roles: string | null; preferred_location: string | null;
  preferred_job_type: string | null; work_mode: string | null; salary_min: number | null; salary_max: number | null;
  is_default: boolean;
};
const blank = (name = "New Career Profile"): Omit<Profile, "id" | "is_default"> => ({
  profile_name: name, contact_name: "", contact_email: "", contact_phone: "", headline: "", summary: "", education: "", skills: "", experience: "", projects: "",
  certifications: "", achievements: "", languages: "", professional_links: "", preferred_roles: "",
  preferred_location: "", preferred_job_type: "", work_mode: "", salary_min: null, salary_max: null
});

export default function ProfileManager() {
  const { token, user } = useAuth();
  const [profiles, setProfiles] = useState<Profile[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [draft, setDraft] = useState<any>(blank());
  const [newName, setNewName] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const headers = { Authorization: "Bearer " + token, "Content-Type": "application/json" };

  const load = useCallback(async (preferredId?: number) => {
    setLoading(true); setError("");
    try {
      const response = await fetch(API + "/api/career-profiles/", { headers });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not load career profiles.");
      const rows: Profile[] = data.profiles || [];
      setProfiles(rows);
      const active = rows.find(x => x.id === (preferredId ?? selectedId)) || rows.find(x => x.is_default) || rows[0];
      if (active) { setSelectedId(active.id); setDraft({ ...active }); }
    } catch (err) { setError(err instanceof Error ? err.message : "Profiles unavailable."); }
    finally { setLoading(false); }
  }, [token, selectedId]);

  useEffect(() => { void load(); }, [load]);

  function choose(id: number) {
    const item = profiles.find(x => x.id === id);
    if (item) { setSelectedId(id); setDraft({ ...item }); setMessage(""); setError(""); }
  }
  async function createProfile() {
    const name = newName.trim();
    if (!name) { setError("Enter a name for the new career profile."); return; }
    setSaving(true); setError(""); setMessage("");
    try {
      const response = await fetch(API + "/api/career-profiles/", { method: "POST", headers, body: JSON.stringify({ profile_name: name }) });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not create profile.");
      setNewName(""); await load(data.profile.id); setMessage("New independent career profile created.");
    } catch (err) { setError(err instanceof Error ? err.message : "Could not create profile."); }
    finally { setSaving(false); }
  }
  async function saveProfile() {
    if (!selectedId) return;
    setSaving(true); setError(""); setMessage("");
    try {
      const response = await fetch(API + "/api/career-profiles/" + selectedId, { method: "PUT", headers, body: JSON.stringify(draft) });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not save profile.");
      setDraft({ ...data.profile }); setProfiles(rows => rows.map(x => x.id === selectedId ? data.profile : x));
      setMessage("Career profile saved.");
    } catch (err) { setError(err instanceof Error ? err.message : "Could not save profile."); }
    finally { setSaving(false); }
  }
  async function makeDefault() {
    if (!selectedId) return;
    const response = await fetch(API + "/api/career-profiles/" + selectedId + "/make-default", { method: "POST", headers });
    const data = await response.json();
    if (!response.ok) { setError(data.detail || "Could not set default profile."); return; }
    await load(selectedId); setMessage("Default career profile updated.");
  }
  async function deleteProfile() {
    if (!selectedId || profiles.length <= 1 || !window.confirm("Delete this profile? Its resumes and application history will be retained but unlinked.")) return;
    const response = await fetch(API + "/api/career-profiles/" + selectedId, { method: "DELETE", headers });
    const data = await response.json();
    if (!response.ok) { setError(data.detail || "Could not delete profile."); return; }
    setMessage(data.message || "Profile deleted."); await load();
  }
  function update(key: string, value: string | number | null) { setDraft((current: any) => ({ ...current, [key]: value })); }
  const input: React.CSSProperties = { width: "100%", boxSizing: "border-box", background: "#0c1020", color: "white", border: "1px solid #343b58", borderRadius: 8, padding: 11, font: "inherit" };
  const section: React.CSSProperties = { background: "#151a2d", border: "1px solid #ffffff18", borderRadius: 13, padding: 17, display: "grid", gap: 13 };
  const grid: React.CSSProperties = { display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(220px,1fr))", gap: 13 };
  function field(key: string, label: string, placeholder: string, multiline = false) {
    return <label key={key} style={{ display: "grid", gap: 7, fontSize: 11, color: "#c3c9dc" }}>{label}
      {multiline ? <textarea rows={4} value={draft[key] || ""} placeholder={placeholder} onChange={e => update(key, e.target.value)} style={{ ...input, resize: "vertical" }} /> :
      <input value={draft[key] ?? ""} placeholder={placeholder} onChange={e => update(key, e.target.value)} style={input} />}
    </label>;
  }
  return <section style={{ background: "#111526", border: "1px solid #ffffff20", borderRadius: 16, padding: 22, color: "#edf0ff", display: "grid", gap: 16 }}>
    <div><div style={{ color: "#b6a4ff", fontSize: 10, fontWeight: 800, letterSpacing: 1.2 }}>MULTI-PROFILE CAREER WORKSPACE</div><h2 style={{ marginBottom: 5 }}>{user?.full_name || "Your"} · Career Profiles</h2><p style={{ color: "#9da7c1", fontSize: 12 }}>Create one independent career profile for each resume or career direction. Jobs and applications can use the exact profile and resume.</p></div>
    <div style={{ ...section, gridTemplateColumns: "minmax(180px,1fr) minmax(180px,1fr) auto", alignItems: "end" }}>
      <label style={{ display: "grid", gap: 7, fontSize: 11 }}>Select career profile<select value={selectedId ?? ""} onChange={e => choose(Number(e.target.value))} style={input}>{profiles.map(p => <option key={p.id} value={p.id}>{p.profile_name}{p.is_default ? " · Default" : ""}</option>)}</select></label>
      <label style={{ display: "grid", gap: 7, fontSize: 11 }}>Create another profile<input value={newName} onChange={e => setNewName(e.target.value)} placeholder="e.g. AI / ML Engineer" style={input} /></label>
      <button onClick={() => void createProfile()} disabled={saving} style={{ background: "#7558db", color: "white", border: 0, borderRadius: 8, padding: 11 }}><Plus size={15} /> Create</button>
    </div>
    {loading ? <p>Loading profiles…</p> : selectedId && <>
      <div style={{ ...section, gap: 12 }}><h3 style={{ margin: 0, display: "flex", gap: 9, alignItems: "center" }}><UserRound size={18} /> 1. Profile identity</h3><div style={grid}>{field("profile_name", "Profile name", "Cybersecurity / Developer / AI-ML")}{field("contact_name", "Resume name", "Full name")}{field("contact_email", "Resume email", "name@example.com")}{field("contact_phone", "Phone", "+91…")}{field("headline", "Professional headline", "SOC Analyst Intern / Python Developer")}{field("summary", "Professional summary", "Short profile summary…", true)}</div></div>
      <div style={section}><h3 style={{ margin: 0, display: "flex", gap: 9, alignItems: "center" }}><GraduationCap size={18} /> 2. Education & credentials</h3><div style={grid}>{field("education", "Education", "Degree, institution, graduation year…", true)}{field("certifications", "Certifications & courses", "Certificate title, issuer, date…", true)}{field("achievements", "Achievements", "Awards, accomplishments…", true)}{field("languages", "Languages", "English, Hindi…")}</div></div>
      <div style={section}><h3 style={{ margin: 0, display: "flex", gap: 9, alignItems: "center" }}><Code2 size={18} /> 3. Skills & portfolio</h3><div style={grid}>{field("skills", "Skills", "Python, Linux, Networking, SIEM…", true)}{field("projects", "Projects", "Projects, GitHub links, outcomes…", true)}{field("professional_links", "LinkedIn / GitHub / Portfolio", "https://…", true)}</div></div>
      <div style={section}><h3 style={{ margin: 0, display: "flex", gap: 9, alignItems: "center" }}><BriefcaseBusiness size={18} /> 4. Experience</h3>{field("experience", "Experience & internships", "Company, role, duration, responsibilities…", true)}</div>
      <div style={section}><h3 style={{ margin: 0, display: "flex", gap: 9, alignItems: "center" }}><Target size={18} /> 5. Job preferences</h3><div style={grid}>{field("preferred_roles", "Target roles", "SOC Analyst, Security Intern, Python Developer…", true)}{field("preferred_location", "Locations", "India, Ludhiana, Remote…")}{field("preferred_job_type", "Employment types", "Internship, Fresher, Full-time…")}<label style={{ display: "grid", gap: 7, fontSize: 11 }}>Work mode<select value={draft.work_mode || ""} onChange={e => update("work_mode", e.target.value)} style={input}><option value="">Any</option><option>Remote</option><option>Hybrid</option><option>On-site</option></select></label><label style={{ display: "grid", gap: 7, fontSize: 11 }}>Minimum salary (annual INR)<input type="number" value={draft.salary_min ?? ""} onChange={e => update("salary_min", e.target.value ? Number(e.target.value) : null)} style={input} /></label><label style={{ display: "grid", gap: 7, fontSize: 11 }}>Maximum salary (annual INR)<input type="number" value={draft.salary_max ?? ""} onChange={e => update("salary_max", e.target.value ? Number(e.target.value) : null)} style={input} /></label></div></div>
      <div style={{ display: "flex", gap: 9, flexWrap: "wrap" }}><button onClick={() => void saveProfile()} disabled={saving} style={{ background: "#7558db", color: "white", border: 0, borderRadius: 8, padding: 11 }}><Save size={15} /> {saving ? "Saving…" : "Save profile"}</button><button onClick={() => void makeDefault()} style={{ padding: 11, borderRadius: 8 }}><Star size={15} /> Make default</button><button onClick={() => void deleteProfile()} disabled={profiles.length <= 1} style={{ padding: 11, borderRadius: 8, color: "#ffaaaa" }}><Trash2 size={15} /> Delete profile</button><button onClick={() => void load(selectedId)} style={{ padding: 11, borderRadius: 8 }}><RefreshCw size={15} /> Reload</button></div>
    </>}
    {message && <p style={{ color: "#9ce2bc", margin: 0 }}>{message}</p>}{error && <p style={{ color: "#ffaaaa", margin: 0 }}>{error}</p>}
  </section>;
}
