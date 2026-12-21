import { useCallback, useEffect, useState } from "react";
import { RefreshCw, Save, UserRound, GraduationCap, Code2, BriefcaseBusiness, Target } from "lucide-react";
import { useAuth } from "./AuthGate";

const API = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8001";
type Profile = { headline: string | null; education: string | null; skills: string | null; experience: string | null; projects: string | null; preferred_location: string | null; preferred_job_type: string | null };
const emptyProfile: Profile = { headline: "", education: "", skills: "", experience: "", projects: "", preferred_location: "", preferred_job_type: "" };

export default function ProfileManager() {
  const { token, user } = useAuth();
  const [profile, setProfile] = useState<Profile>(emptyProfile);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const loadProfile = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const response = await fetch(API + "/api/profile/", { headers: { Authorization: "Bearer " + token } });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not load profile.");
      setProfile({ ...emptyProfile, ...data });
    } catch (err) { setError(err instanceof Error ? err.message : "Profile unavailable."); }
    finally { setLoading(false); }
  }, [token]);

  useEffect(() => { void loadProfile(); }, [loadProfile]);

  async function saveProfile() {
    setSaving(true); setError(""); setMessage("");
    try {
      const response = await fetch(API + "/api/profile/", { method: "PUT", headers: { Authorization: "Bearer " + token, "Content-Type": "application/json" }, body: JSON.stringify(profile) });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not save profile.");
      setProfile({ ...emptyProfile, ...data }); setMessage("Career profile saved successfully.");
    } catch (err) { setError(err instanceof Error ? err.message : "Could not save profile."); }
    finally { setSaving(false); }
  }

  function updateField(key: keyof Profile, value: string) { setProfile((current) => ({ ...current, [key]: value })); }

  const inputStyle: React.CSSProperties = { width: "100%", boxSizing: "border-box", background: "#0c1020", color: "white", border: "1px solid #343b58", borderRadius: 8, padding: 11, font: "inherit" };
  function field(key: keyof Profile, label: string, placeholder: string, multiline = false) {
    return <label key={key} style={{ display: "grid", gap: 7, fontSize: 11, color: "#c3c9dc" }}>{label}
      {multiline ? <textarea rows={4} value={profile[key] || ""} placeholder={placeholder} onChange={(event) => updateField(key, event.target.value)} style={{ ...inputStyle, resize: "vertical" }} /> :
        <input value={profile[key] || ""} placeholder={placeholder} onChange={(event) => updateField(key, event.target.value)} style={inputStyle} />}
    </label>;
  }
  const sectionStyle: React.CSSProperties = { background: "#151a2d", border: "1px solid #ffffff18", borderRadius: 13, padding: 17, display: "grid", gap: 13 };
  const gridStyle: React.CSSProperties = { display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(230px,1fr))", gap: 13 };

  return <section style={{ background: "#111526", border: "1px solid #ffffff20", borderRadius: 16, padding: 22, color: "#edf0ff", display: "grid", gap: 16 }}>
    <div><div style={{ color: "#b6a4ff", fontSize: 10, fontWeight: 800, letterSpacing: 1.2 }}>AI CANDIDATE PROFILE</div><h2 style={{ marginBottom: 5 }}>{user?.full_name || "Your"} · Career Profile</h2><p style={{ color: "#9da7c1", fontSize: 12 }}>Complete each section to improve job matching and resume selection.</p></div>
    {loading ? <p>Loading profile…</p> : <>
      <div style={sectionStyle}><h3 style={{ margin: 0, display: "flex", gap: 9, alignItems: "center" }}><UserRound size={18} /> 1. Personal & Professional Summary</h3><div style={{ ...gridStyle, alignItems: "start" }}><label style={{ display: "grid", gap: 7, fontSize: 11, color: "#c3c9dc" }}>Full name<input readOnly value={user?.full_name || ""} style={{ ...inputStyle, opacity: .75 }} /></label><label style={{ display: "grid", gap: 7, fontSize: 11, color: "#c3c9dc" }}>Account email<input readOnly value={user?.email || ""} style={{ ...inputStyle, opacity: .75 }} /></label>{field("headline", "Professional headline", "Cybersecurity & Network Security Student")}</div></div>
      <div style={sectionStyle}><h3 style={{ margin: 0, display: "flex", gap: 9, alignItems: "center" }}><GraduationCap size={18} /> 2. Education & Certifications</h3><div style={gridStyle}>{field("education", "Education details", "Degree, university, specialization, graduation year, certifications…", true)}</div><p style={{ color: "#8994b0", fontSize: 10, margin: 0 }}>Add each qualification, course, certification and completion year on a separate line.</p></div>
      <div style={sectionStyle}><h3 style={{ margin: 0, display: "flex", gap: 9, alignItems: "center" }}><Code2 size={18} /> 3. Skills & Projects</h3><div style={gridStyle}>{field("skills", "Technical & soft skills", "Python, Linux, Networking, SIEM, communication…", true)}{field("projects", "Projects & portfolio", "Project name, GitHub link, technologies and outcome…", true)}</div></div>
      <div style={sectionStyle}><h3 style={{ margin: 0, display: "flex", gap: 9, alignItems: "center" }}><BriefcaseBusiness size={18} /> 4. Experience & Internships</h3>{field("experience", "Work experience", "Company, role, duration, responsibilities, achievements…", true)}</div>
      <div style={sectionStyle}><h3 style={{ margin: 0, display: "flex", gap: 9, alignItems: "center" }}><Target size={18} /> 5. Job Preferences</h3><div style={gridStyle}>{field("preferred_location", "Preferred locations", "India, Ludhiana, Remote, Hybrid…")}{field("preferred_job_type", "Preferred job types", "Internship, Fresher, Full-time, Part-time…")}</div></div>
      <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}><button onClick={() => void saveProfile()} disabled={saving} style={{ background: "#7558db", color: "white", border: 0, borderRadius: 8, padding: 11, cursor: "pointer" }}><Save size={15} /> {saving ? "Saving…" : "Save all profile sections"}</button><button onClick={() => void loadProfile()} style={{ padding: 11, borderRadius: 8, cursor: "pointer" }}><RefreshCw size={15} /> Reload</button></div>
    </>}
    {message && <p style={{ color: "#9ce2bc", margin: 0 }}>{message}</p>}{error && <p style={{ color: "#ffaaaa", margin: 0 }}>{error}</p>}
  </section>;
}
