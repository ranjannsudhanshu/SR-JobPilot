import { useCallback, useEffect, useState } from "react";
import { useAuth } from "./AuthGate";

const API = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8001";
type Metrics = Record<string, number>;
type Account = { id: number; full_name: string; email: string; role: string; is_active: boolean; email_verified: boolean; created_at: string };

export default function AdminPanel() {
  const { token } = useAuth();
  const [metrics, setMetrics] = useState<Metrics>({});
  const [users, setUsers] = useState<Account[]>([]);
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [busy, setBusy] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const headers = { Authorization: "Bearer " + token, "Content-Type": "application/json" };
  const load = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const [overviewResponse, usersResponse] = await Promise.all([
        fetch(API + "/api/admin/overview", { headers }),
        fetch(API + "/api/admin/users?page=" + page + "&page_size=20&search=" + encodeURIComponent(search), { headers })
      ]);
      const [overview, accountData] = await Promise.all([overviewResponse.json(), usersResponse.json()]);
      if (!overviewResponse.ok) throw new Error(overview.detail || "Admin overview could not load.");
      if (!usersResponse.ok) throw new Error(accountData.detail || "User list could not load.");
      setMetrics(overview.metrics || {}); setUsers(accountData.users || []); setTotal(accountData.total || 0);
    } catch (e) { setError(e instanceof Error ? e.message : "Admin dashboard unavailable."); }
    finally { setLoading(false); }
  }, [token, page, search]);

  useEffect(() => { void load(); }, [load]);

  async function setAccountStatus(account: Account) {
    setBusy(account.id); setError(""); setMessage("");
    try {
      const response = await fetch(API + "/api/admin/users/" + account.id + "/status", {
        method: "PATCH", headers, body: JSON.stringify({ is_active: !account.is_active })
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Account status could not be updated.");
      setMessage(account.full_name + (account.is_active ? " has been disabled." : " has been re-enabled."));
      await load();
    } catch (e) { setError(e instanceof Error ? e.message : "Update failed."); }
    finally { setBusy(null); }
  }

  const cards = [
    ["Total users", "users_total"], ["Active users", "users_active"], ["Disabled users", "users_disabled"],
    ["Career profiles", "career_profiles"], ["Resumes", "resumes"], ["Saved jobs", "saved_jobs"],
    ["Applications", "applications"], ["Potential leads", "job_leads"], ["Follow-ups", "follow_ups"]
  ];
  const panel: React.CSSProperties = { background: "#111526", border: "1px solid #ffffff20", borderRadius: 14, padding: 16, color: "#edf0ff" };
  return <div style={{ display: "grid", gap: 16 }}>
    <section style={{ ...panel, display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
      <div><small style={{ color: "#aa96ff", fontWeight: 800, letterSpacing: 1 }}>SR JOBPILOT CONTROL CENTER</small><h2 style={{ margin: "7px 0" }}>Administration</h2><p style={{ margin: 0, color: "#9da7c1", fontSize: 12 }}>Platform metrics and account safety controls. Private resumes and Gmail content are not exposed here.</p></div>
      <button onClick={() => void load()} style={{ background: "#7558db", color: "white", border: 0, borderRadius: 8, padding: "10px 14px", cursor: "pointer" }}>Refresh data</button>
    </section>
    {error && <div role="alert" style={{ ...panel, color: "#ff9caa" }}>{error}</div>}
    {message && <div role="status" style={{ ...panel, color: "#70ddb1" }}>{message}</div>}
    <section style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(145px,1fr))", gap: 10 }}>
      {cards.map(([label, key]) => <div key={key} style={panel}><div style={{ color: "#9da7c1", fontSize: 11 }}>{label}</div><strong style={{ display: "block", fontSize: 27, marginTop: 8 }}>{metrics[key] ?? "—"}</strong></div>)}
    </section>
    <section style={{ ...panel, display: "grid", gap: 12 }}>
      <div style={{ display: "flex", justifyContent: "space-between", gap: 12, flexWrap: "wrap", alignItems: "center" }}><div><h3 style={{ margin: 0 }}>User management</h3><p style={{ color: "#9da7c1", fontSize: 11 }}>Showing {users.length} of {total} accounts</p></div><input aria-label="Search users" value={search} onChange={e => { setPage(1); setSearch(e.target.value); }} placeholder="Search name or email" style={{ minWidth: 220, background: "#0c1020", color: "white", border: "1px solid #343b58", borderRadius: 8, padding: 10 }}/></div>
      {loading ? <p>Loading platform data…</p> : users.length === 0 ? <p style={{ color: "#9da7c1" }}>No matching accounts.</p> : <div style={{ overflowX: "auto" }}><table style={{ width: "100%", borderCollapse: "collapse", minWidth: 680, fontSize: 12 }}><thead><tr>{["Account","Role","Email verification","Status","Joined","Action"].map(x => <th key={x} style={{ textAlign: "left", padding: 10, color: "#9da7c1", borderBottom: "1px solid #ffffff20" }}>{x}</th>)}</tr></thead><tbody>{users.map(account => <tr key={account.id}><td style={{ padding: 10, borderBottom: "1px solid #ffffff12" }}><strong>{account.full_name}</strong><div style={{ color: "#9da7c1" }}>{account.email}</div></td><td style={{ padding: 10 }}>{account.role}</td><td style={{ padding: 10 }}>{account.email_verified ? "Verified" : "Pending"}</td><td style={{ padding: 10, color: account.is_active ? "#70ddb1" : "#ffad8a" }}>{account.is_active ? "Active" : "Disabled"}</td><td style={{ padding: 10 }}>{new Date(account.created_at).toLocaleDateString()}</td><td style={{ padding: 10 }}>{account.role === "admin" ? "Protected" : <button disabled={busy === account.id} onClick={() => void setAccountStatus(account)} style={{ background: account.is_active ? "#63384a" : "#285b4a", color: "white", border: 0, borderRadius: 7, padding: "7px 10px", cursor: "pointer" }}>{busy === account.id ? "Saving…" : account.is_active ? "Disable" : "Enable"}</button>}</td></tr>)}</tbody></table></div>}
      <div style={{ display: "flex", justifyContent: "flex-end", alignItems: "center", gap: 12 }}><button disabled={page <= 1 || loading} onClick={() => setPage(x => x - 1)}>Previous</button><span style={{ color: "#9da7c1", fontSize: 11 }}>Page {page} / {Math.max(1, Math.ceil(total / 20))}</span><button disabled={page >= Math.ceil(total / 20) || loading} onClick={() => setPage(x => x + 1)}>Next</button></div>
    </section>
    <p style={{ color: "#8d96b0", fontSize: 11 }}>Admin access is assigned only through the server-side ADMIN_EMAILS allowlist. Admin accounts cannot be disabled from this screen.</p>
  </div>;
}
