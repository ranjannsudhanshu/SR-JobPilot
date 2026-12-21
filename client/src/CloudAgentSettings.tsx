import { useEffect, useState } from "react";
import { useAuth } from "./AuthGate";

const API = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8001";
type Settings = { background_search_enabled: boolean; gmail_monitor_enabled: boolean; daily_report_enabled: boolean; daily_digest_email_enabled: boolean; search_interval_hours: number; last_search_at?: string | null; last_gmail_scan_at?: string | null };

export default function CloudAgentSettings() {
  const { token, signOut } = useAuth();
  const [settings, setSettings] = useState<Settings>({ background_search_enabled: false, gmail_monitor_enabled: false, daily_report_enabled: true, daily_digest_email_enabled: false, search_interval_hours: 6 });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [deletePassword, setDeletePassword] = useState("");
  const [deleteConfirmation, setDeleteConfirmation] = useState("");
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    let active = true;
    fetch(API + "/api/agent/settings", { headers: { Authorization: "Bearer " + token } })
      .then(async response => { const data = await response.json(); if (!response.ok) throw new Error(data.detail || "Could not load agent settings."); if (active) setSettings(data.settings); })
      .catch(e => { if (active) setError(e instanceof Error ? e.message : "Settings unavailable."); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [token]);

  async function save(patch: Partial<Settings>) {
    setSaving(true); setMessage(""); setError("");
    const next = { ...settings, ...patch };
    try {
      const response = await fetch(API + "/api/agent/settings", { method: "PUT", headers: { Authorization: "Bearer " + token, "Content-Type": "application/json" }, body: JSON.stringify(patch) });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not save settings.");
      setSettings(next); setMessage(data.message || "Preferences saved.");
    } catch (e) { setError(e instanceof Error ? e.message : "Save failed."); }
    finally { setSaving(false); }
  }

  async function exportData() {
    setError(""); setMessage("");
    try {
      const response = await fetch(API + "/api/account/export", { headers: { Authorization: "Bearer " + token } });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not export account data.");
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const objectUrl = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = objectUrl;
      link.download = "sr-jobpilot-account-export.json";
      link.click();
      URL.revokeObjectURL(objectUrl);
      setMessage("Your account data export has been prepared.");
    } catch (e) { setError(e instanceof Error ? e.message : "Export failed."); }
  }

  async function deleteAccount() {
    if (deleteConfirmation !== "DELETE") { setError("Type DELETE exactly to confirm account deletion."); return; }
    if (!window.confirm("Permanently delete your SR JobPilot account, resumes, applications and all workspace data? This cannot be undone.")) return;
    setDeleting(true); setError(""); setMessage("");
    try {
      const response = await fetch(API + "/api/account", {
        method: "DELETE",
        headers: { Authorization: "Bearer " + token, "Content-Type": "application/json" },
        body: JSON.stringify({ password: deletePassword, confirmation: deleteConfirmation })
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Account deletion failed.");
      signOut();
    } catch (e) { setError(e instanceof Error ? e.message : "Account deletion failed."); }
    finally { setDeleting(false); }
  }

  const toggle = (key: "background_search_enabled" | "gmail_monitor_enabled" | "daily_report_enabled" | "daily_digest_email_enabled", label: string, description: string) => (
    <label className="ca-toggle-row"><span><strong>{label}</strong><small>{description}</small></span>
      <input type="checkbox" checked={settings[key]} disabled={loading || saving} onChange={e => void save({ [key]: e.target.checked })} />
    </label>
  );

  return <section className="ca-panel">
    <style>{".ca-panel{background:#111526;border:1px solid #ffffff1b;border-radius:16px;padding:22px;color:#edf0ff;margin-bottom:18px}.ca-panel h3{margin:0 0 6px;font-size:18px}.ca-panel p{margin:0 0 18px;color:#9da7c1;font-size:12px}.ca-toggle-row{display:flex;align-items:center;justify-content:space-between;gap:18px;padding:16px 0;border-top:1px solid #ffffff12;cursor:pointer}.ca-toggle-row span{display:grid;gap:5px}.ca-toggle-row strong{font-size:13px}.ca-toggle-row small{font-size:11px;color:#9da7c1;max-width:540px;line-height:1.5}.ca-toggle-row input{width:18px;height:18px;accent-color:#9a7bff}.ca-select{background:#0c1020;color:white;border:1px solid #343b58;border-radius:8px;padding:9px 12px}.ca-message{color:#9ce2bc;font-size:11px;margin-top:10px}.ca-error{color:#ffaaaa;font-size:11px;margin-top:10px}.ca-note{padding:12px;border-radius:10px;background:#8b75ff16;color:#c4b9ff;font-size:11px;line-height:1.6;margin-top:14px}"}</style>
    <h3>24×7 Cloud Career Agent</h3>
    <p>Choose which background tasks SR JobPilot may run for your account. Automatic job search and Gmail monitoring are opt-in.</p>
    <button type="button" onClick={() => void exportData()} disabled={loading || saving} style={{ background: "#7558db", color: "white", border: 0, borderRadius: 8, padding: "10px 14px", cursor: "pointer", justifySelf: "start" }}>Export my account data (JSON)</button>
    {loading ? <p>Loading preferences…</p> : <>
      {toggle("background_search_enabled", "Automatic job discovery", "Find and record matching jobs while you are offline.")}
      {toggle("gmail_monitor_enabled", "Gmail and HR inbox monitoring", "Check connected Gmail for job leads, recruiter replies and interview messages.")}
      {toggle("daily_report_enabled", "Daily career report", "Keep daily career metrics available in your workspace.")}
      {toggle("daily_digest_email_enabled", "Email me a daily career digest", "Send a daily summary to your connected Gmail. This is a separate opt-in and requires the cloud worker plus Gmail send permission.")}
      <div className="ca-toggle-row"><span><strong>Search frequency</strong><small>How often the cloud worker checks public job feeds.</small></span>
        <select className="ca-select" value={settings.search_interval_hours} disabled={saving} onChange={e => void save({ search_interval_hours: Number(e.target.value) })}>
          <option value={1}>Every hour</option><option value={3}>Every 3 hours</option><option value={6}>Every 6 hours</option><option value={12}>Every 12 hours</option><option value={24}>Daily</option>
        </select>
      </div>
      <div className="ca-note">Cloud tasks execute only after the separate background worker is deployed and running. Gmail monitoring requires a connected Gmail account. This setting does not authorize sending emails or submitting job applications.</div>
      {settings.last_search_at && <p>Last background search: {new Date(settings.last_search_at).toLocaleString()}</p>}
      {settings.last_gmail_scan_at && <p>Last Gmail scan: {new Date(settings.last_gmail_scan_at).toLocaleString()}</p>}
    </>}
    <div className="ca-note" style={{ border: "1px solid #b45b5b55", background: "#b45b5b12", color: "#f0b4b4" }}>
      <strong>Delete account permanently</strong>
      <p style={{ margin: "8px 0" }}>This permanently removes your profile, resumes, saved jobs, applications, follow-ups, Gmail connection record and workspace data. This action cannot be undone.</p>
      <label style={{ display: "grid", gap: 6, marginTop: 10 }}>Current password
        <input type="password" autoComplete="current-password" value={deletePassword} onChange={e => setDeletePassword(e.target.value)} style={{ background: "#0c1020", color: "white", border: "1px solid #55404a", borderRadius: 7, padding: 10 }} />
      </label>
      <label style={{ display: "grid", gap: 6, marginTop: 10 }}>Type DELETE to confirm
        <input value={deleteConfirmation} onChange={e => setDeleteConfirmation(e.target.value)} placeholder="DELETE" style={{ background: "#0c1020", color: "white", border: "1px solid #55404a", borderRadius: 7, padding: 10 }} />
      </label>
      <button type="button" onClick={() => void deleteAccount()} disabled={deleting || !deletePassword || deleteConfirmation !== "DELETE"} style={{ marginTop: 12, background: "#9f3e50", color: "white", border: 0, borderRadius: 8, padding: "10px 14px", cursor: "pointer", opacity: deleting ? .6 : 1 }}>{deleting ? "Deleting account…" : "Permanently delete my account"}</button>
      <small style={{ display: "block", marginTop: 9 }}>Gmail access should also be revoked from your Google Account security settings after deletion.</small>
    </div>
    {saving && <div className="ca-message">Saving…</div>}{message && <div className="ca-message">{message}</div>}{error && <div className="ca-error">{error}</div>}
  </section>;
}
