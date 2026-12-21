import { useCallback, useEffect, useState } from "react";
import { RefreshCw, Save } from "lucide-react";
import { useAuth } from "./AuthGate";

const API = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8001";

type Profile = {
  headline: string | null;
  education: string | null;
  skills: string | null;
  experience: string | null;
  projects: string | null;
  preferred_location: string | null;
  preferred_job_type: string | null;
};

const emptyProfile: Profile = {
  headline: "",
  education: "",
  skills: "",
  experience: "",
  projects: "",
  preferred_location: "",
  preferred_job_type: "",
};

export default function ProfileManager() {
  const { token, user } = useAuth();
  const [profile, setProfile] = useState<Profile>(emptyProfile);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const loadProfile = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const response = await fetch(API + "/api/profile/", {
        headers: { Authorization: "Bearer " + token },
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not load profile.");
      setProfile({ ...emptyProfile, ...data });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Profile unavailable.");
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void loadProfile();
  }, [loadProfile]);

  async function saveProfile() {
    setSaving(true);
    setError("");
    setMessage("");
    try {
      const response = await fetch(API + "/api/profile/", {
        method: "PUT",
        headers: {
          Authorization: "Bearer " + token,
          "Content-Type": "application/json",
        },
        body: JSON.stringify(profile),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not save profile.");
      setProfile({ ...emptyProfile, ...data });
      setMessage("Career profile saved successfully.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save profile.");
    } finally {
      setSaving(false);
    }
  }

  function updateField(key: keyof Profile, value: string) {
    setProfile((current) => ({ ...current, [key]: value }));
  }

  const inputStyle: React.CSSProperties = {
    width: "100%",
    boxSizing: "border-box",
    background: "#0c1020",
    color: "white",
    border: "1px solid #343b58",
    borderRadius: 8,
    padding: 11,
    font: "inherit",
  };

  function field(key: keyof Profile, label: string, placeholder: string, multiline = false) {
    return (
      <label key={key} style={{ display: "grid", gap: 7, fontSize: 11, color: "#c3c9dc" }}>
        {label}
        {multiline ? (
          <textarea
            rows={4}
            value={profile[key] || ""}
            placeholder={placeholder}
            onChange={(event) => updateField(key, event.target.value)}
            style={{ ...inputStyle, resize: "vertical" }}
          />
        ) : (
          <input
            value={profile[key] || ""}
            placeholder={placeholder}
            onChange={(event) => updateField(key, event.target.value)}
            style={inputStyle}
          />
        )}
      </label>
    );
  }

  return (
    <section style={{ background: "#111526", border: "1px solid #ffffff20", borderRadius: 16, padding: 22, color: "#edf0ff" }}>
      <div style={{ color: "#b6a4ff", fontSize: 10, fontWeight: 800, letterSpacing: 1.2 }}>
        AI CANDIDATE PROFILE
      </div>
      <h2>{user?.full_name || "Your"} · Career Profile</h2>
      <p style={{ color: "#9da7c1", fontSize: 12 }}>
        Keep your information accurate for better job matching.
      </p>

      {loading ? (
        <p>Loading profile…</p>
      ) : (
        <>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))", gap: 14 }}>
            {field("headline", "Professional headline", "Cybersecurity & Network Security Student")}
            {field("preferred_location", "Preferred location", "India, Remote, Ludhiana")}
            {field("preferred_job_type", "Preferred job types", "Internship, Fresher, Full-time")}
            {field("skills", "Skills", "Python, Networking, Linux, SIEM…", true)}
            {field("education", "Education", "Degree, university, graduation year…", true)}
            {field("experience", "Experience", "Internships and responsibilities…", true)}
            {field("projects", "Projects", "Project names, technologies and outcomes…", true)}
          </div>
          <div style={{ display: "flex", gap: 10, marginTop: 16, flexWrap: "wrap" }}>
            <button onClick={() => void saveProfile()} disabled={saving} style={{ background: "#7558db", color: "white", border: 0, borderRadius: 8, padding: 11, cursor: "pointer" }}>
              <Save size={15} /> {saving ? "Saving…" : "Save career profile"}
            </button>
            <button onClick={() => void loadProfile()} style={{ padding: 11, borderRadius: 8, cursor: "pointer" }}>
              <RefreshCw size={15} /> Reload
            </button>
          </div>
        </>
      )}

      {message && <p style={{ color: "#9ce2bc" }}>{message}</p>}
      {error && <p style={{ color: "#ffaaaa" }}>{error}</p>}
    </section>
  );
}
