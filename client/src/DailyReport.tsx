import { useCallback, useEffect, useState } from "react";
import { Activity, BriefcaseBusiness, CalendarClock, Mail, MessageSquare, Search, Send } from "lucide-react";
import { useAuth } from "./AuthGate";

const API = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8001";
type Metrics = { jobs_discovered: number; applications_submitted: number; pending_approval: number; hr_replies: number; interviews: number; follow_ups_due: number };

export default function DailyReport() {
  const { token } = useAuth();
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const load = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const response = await fetch(API + "/api/reports/daily", { headers: { Authorization: "Bearer " + token } });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Daily report is not available.");
      setMetrics(data.metrics);
    } catch (e) { setError(e instanceof Error ? e.message : "Could not load report."); }
    finally { setLoading(false); }
  }, [token]);
  useEffect(() => { void load(); }, [load]);
  const cards = metrics ? [
    { label: "Jobs discovered today", value: metrics.jobs_discovered, icon: Search },
    { label: "Applications submitted", value: metrics.applications_submitted, icon: Send },
    { label: "Awaiting approval", value: metrics.pending_approval, icon: BriefcaseBusiness },
    { label: "HR replies", value: metrics.hr_replies, icon: Mail },
    { label: "Interviews detected", value: metrics.interviews, icon: MessageSquare },
    { label: "Follow-ups due", value: metrics.follow_ups_due, icon: CalendarClock },
  ] : [];
  return <section className="dr-panel">
    <style>{".dr-panel{background:#111526;border:1px solid #ffffff1b;border-radius:16px;padding:20px;margin:0 0 20px;color:#edf0ff}.dr-head{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:15px}.dr-head h3{margin:0;font-size:16px}.dr-head p{margin:5px 0 0;color:#9da7c1;font-size:11px}.dr-refresh{background:#242b46;border:1px solid #414a6d;color:#dcd8ff;border-radius:8px;padding:8px 11px;cursor:pointer;font-size:11px}.dr-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}.dr-card{padding:13px;border:1px solid #ffffff12;border-radius:11px;background:#0d1222}.dr-card-top{display:flex;justify-content:space-between;color:#a99aff}.dr-card strong{display:block;font-size:23px;margin:9px 0 3px}.dr-card span{font-size:10px;color:#a5aec7}@media(max-width:700px){.dr-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}"}</style>
    <div className="dr-head"><div><h3>Daily career report</h3><p>Your account activity · UTC day</p></div><button className="dr-refresh" onClick={() => void load()}>Refresh</button></div>
    {loading ? <p>Loading your daily metrics…</p> : error ? <p>{error}</p> : <div className="dr-grid">{cards.map(card => { const Icon = card.icon; return <div className="dr-card" key={card.label}><div className="dr-card-top"><Activity size={14}/><Icon size={16}/></div><strong>{card.value}</strong><span>{card.label}</span></div>; })}</div>}
  </section>;
}
