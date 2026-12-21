import { useEffect, useState } from "react";
import { Mail, ShieldCheck, RefreshCw, ExternalLink, CheckCircle2, AlertCircle, BriefcaseBusiness, Link2, LogOut } from "lucide-react";

const API = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8001";
type Lead = { id:number; sender:string; subject:string; company:string; job_title:string; apply_url:string|null; status:string; received_at:string|null };
type Application = { id:number; company:string; job_title:string; application_url:string|null; status:string };
type Profile = { id:number; profile_name:string; is_default:boolean };
type Resume = { id:number; filename:string; career_profile_id:number|null };
type HRMessage = { id:number; sender:string; subject:string; snippet:string; category:string; received_at:string|null };

export default function EmailAutomation() {
  const [token,setToken] = useState(() => localStorage.getItem("srjp_access_token") || "");
  const [mode,setMode] = useState<"login"|"register">("login");
  const [name,setName] = useState("");
  const [email,setEmail] = useState("");
  const [password,setPassword] = useState("");
  const [connected,setConnected] = useState(false);
  const [gmailEmail,setGmailEmail] = useState("");
  const [leads,setLeads] = useState<Lead[]>([]);
  const [applications,setApplications] = useState<Application[]>([]);
  const [hrMessages,setHrMessages] = useState<HRMessage[]>([]);
  const [replyDrafts,setReplyDrafts] = useState<Record<number,string>>({});
  const [sentReplyIds,setSentReplyIds] = useState<number[]>([]);
  const [profiles,setProfiles] = useState<Profile[]>([]);
  const [resumes,setResumes] = useState<Resume[]>([]);
  const [profileId,setProfileId] = useState<number | "">("");
  const [resumeId,setResumeId] = useState<number | "">("");
  const [recipient,setRecipient] = useState("");
  const [mailSubject,setMailSubject] = useState("Application for the advertised role");
  const [mailBody,setMailBody] = useState("Dear Hiring Team,\\n\\nI am interested in the advertised opportunity. Please find my resume attached for your consideration.\\n\\nRegards");
  const [busy,setBusy] = useState("");
  const [message,setMessage] = useState("");
  const [error,setError] = useState("");

  async function request(path:string, init:RequestInit = {}) {
    const response = await fetch(API + path, { ...init, headers: { "Content-Type":"application/json", ...(token ? {Authorization:`Bearer ${token}`} : {}), ...(init.headers || {}) } });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.detail || `Request failed (${response.status})`);
    return data;
  }

  async function refresh() {
    if (!token) return;
    setError("");
    try {
      const status = await request("/api/automation/gmail/status");
      setConnected(status.connected); setGmailEmail(status.email || "");
      const [leadData,appData,hrData,profileData,resumeData] = await Promise.all([request("/api/automation/leads"),request("/api/automation/applications"),request("/api/automation/hr-messages"),request("/api/career-profiles/"),request("/api/resume/list")]);
      setLeads(leadData.leads || []); setApplications(appData.applications || []); setHrMessages(hrData.messages || []);
      const profileRows:Profile[] = profileData.profiles || []; const resumeRows:Resume[] = resumeData.resumes || [];
      setProfiles(profileRows); setResumes(resumeRows);
      const active = profileRows.find(p => p.id === profileId) || profileRows.find(p => p.is_default) || profileRows[0];
      setProfileId(active?.id || "");
      setResumeId(current => current || resumeRows.find(r => r.career_profile_id === active?.id)?.id || "");
    } catch (e) { setError(e instanceof Error ? e.message : "Could not load email automation."); }
  }

  useEffect(() => { void refresh(); }, [token]);

  async function authenticate(e:React.FormEvent) {
    e.preventDefault(); setBusy("auth"); setError(""); setMessage("");
    try {
      const data = await request(`/api/auth/${mode === "login" ? "login" : "register"}`, {method:"POST", body:JSON.stringify(mode === "login" ? {email,password} : {full_name:name,email,password})});
      localStorage.setItem("srjp_access_token",data.access_token); setToken(data.access_token); setMessage("Signed in successfully.");
    } catch (e) { setError(e instanceof Error ? e.message : "Authentication failed."); }
    finally { setBusy(""); }
  }

  async function connect() {
    setBusy("connect"); setError(""); setMessage("");
    try { const data = await request("/api/automation/gmail/connect"); window.open(data.authorization_url,"_blank","noopener,noreferrer"); setMessage("Google consent opened in a new tab. Complete approval, then click Refresh status."); }
    catch(e) { setError(e instanceof Error ? e.message : "Could not start Gmail connection."); }
    finally { setBusy(""); }
  }

  async function scan() {
    setBusy("scan"); setError(""); setMessage("");
    try { const data = await request("/api/automation/gmail/scan",{method:"POST"}); setMessage(`Email scan complete. ${data.new_job_leads ?? "unknown"} new job leads found.`); await refresh(); }
    catch(e) { setError(e instanceof Error ? e.message : "Email scan failed."); }
    finally { setBusy(""); }
  }

  async function prepare(id:number) {
    setBusy(`prepare-${id}`); setError(""); setMessage("");
    try { await request(`/api/automation/leads/${id}/prepare`,{method:"POST"}); setMessage("Application added to your review queue."); await refresh(); }
    catch(e) { setError(e instanceof Error ? e.message : "Could not prepare application."); }
    finally { setBusy(""); }
  }

  async function sendApplicationEmail() {
    if (!profileId || !resumeId || !recipient.trim()) { setError("Select a career profile, linked resume and recipient email."); return; }
    const resume = resumes.find(item => item.id === resumeId);
    if (!window.confirm("Send this application email to " + recipient + " with " + (resume?.filename || "the selected resume") + " attached?")) return;
    setBusy("send"); setError(""); setMessage("");
    try {
      const data = await request("/api/automation/gmail/send-application", { method:"POST", body:JSON.stringify({ recipient, subject:mailSubject, body:mailBody, career_profile_id:profileId, resume_document_id:resumeId, confirm_send:true }) });
      setMessage(data.message || "Gmail confirmed the email was sent.");
    } catch(e) { setError(e instanceof Error ? e.message : "Email could not be sent."); }
    finally { setBusy(""); }
  }


  async function scanReplies() {
    setBusy("replies"); setError(""); setMessage("");
    try { const data = await request("/api/automation/gmail/scan-replies", { method: "POST" }); setMessage("Recruiter inbox scan complete. " + (data.new_hr_messages ?? 0) + " new replies found."); await refresh(); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not scan recruiter replies."); }
    finally { setBusy(""); }
  }

  function defaultReply(item: HRMessage) {
    if (item.category === "interview") return "Dear Hiring Team,\\n\\nThank you for considering my application and inviting me to interview. I appreciate the opportunity. I will review the details and confirm my availability after checking the proposed schedule.\\n\\nRegards";
    if (item.category === "rejection") return "Dear Hiring Team,\\n\\nThank you for letting me know and for considering my application. I appreciate your time and wish your team the best.\\n\\nRegards";
    return "Dear Hiring Team,\\n\\nThank you for the update and for considering my application. I appreciate your time. Please let me know if you need any additional information from me.\\n\\nRegards";
  }

  async function sendReply(item: HRMessage) {
    const body = replyDrafts[item.id] ?? defaultReply(item);
    if (!window.confirm("Send this reply to " + item.sender + "? Review the complete message before confirming.")) return;
    setBusy("reply-" + item.id); setError(""); setMessage("");
    try { const data = await request("/api/automation/hr-messages/" + item.id + "/reply", { method: "POST", body: JSON.stringify({ body, confirm_send: true }) }); setSentReplyIds(ids => [...ids, item.id]); setMessage(data.message || "Reply sent."); }
    catch (e) { setError(e instanceof Error ? e.message : "Reply could not be sent."); }
    finally { setBusy(""); }
  }

  async function disconnect() {
    setBusy("disconnect");
    try { await request("/api/automation/gmail/disconnect",{method:"DELETE"}); setConnected(false); setGmailEmail(""); setMessage("Gmail disconnected from SR JobPilot."); }
    catch(e) { setError(e instanceof Error ? e.message : "Disconnect failed."); }
    finally { setBusy(""); }
  }

  function signOut() { localStorage.removeItem("srjp_access_token"); setToken(""); setConnected(false); setLeads([]); setApplications([]); setHrMessages([]); }

  return <section className="jp-email-page">
    <div className="jp-email-hero"><div className="jp-email-hero-icon"><Mail size={27}/></div><div><div className="jp-eyebrow">EMAIL-POWERED JOB DISCOVERY</div><h2>Your inbox. <span>Your next opportunity.</span></h2><p>Connect Gmail to detect job leads and send application emails with your selected resume after explicit confirmation.</p></div></div>
    {message && <div className="jp-email-alert success"><CheckCircle2 size={17}/>{message}</div>}
    {error && <div className="jp-email-alert error"><AlertCircle size={17}/>{error}</div>}
    {!token ? <div className="jp-panel jp-email-auth"><div className="jp-panel-heading"><div><h3>Sign in to SR JobPilot</h3><p>Use your existing JobPilot account to protect your email connection.</p></div><ShieldCheck/></div>
      <form onSubmit={authenticate} className="jp-email-form">
        {mode === "register" && <label>Full name<input required minLength={2} value={name} onChange={e=>setName(e.target.value)} placeholder="Your name"/></label>}
        <label>Email address<input required type="email" value={email} onChange={e=>setEmail(e.target.value)} placeholder="you@example.com"/></label>
        <label>Password<input required minLength={8} type="password" value={password} onChange={e=>setPassword(e.target.value)} placeholder="At least 8 characters"/></label>
        <button className="jp-primary-button" disabled={busy==="auth"}>{busy==="auth"?"Please wait...":mode==="login"?"Sign in":"Create account"}</button>
      </form><button className="jp-text-button" onClick={()=>setMode(mode==="login"?"register":"login")}>{mode==="login"?"New to SR JobPilot? Create an account":"Already registered? Sign in"}</button>
    </div> : <>
      <div className="jp-panel jp-email-connect">
        <div className="jp-panel-heading"><div><h3>Gmail connection</h3><p>OAuth authorization · Gmail read and send permissions</p></div><span className={`jp-email-state ${connected?"is-connected":""}`}>{connected?"Connected":"Not connected"}</span></div>
        {connected ? <div className="jp-email-connected"><div className="jp-email-gmail"><Mail size={19}/><div><strong>{gmailEmail}</strong><span>SR JobPilot can scan job-related messages. Sending happens only after you confirm each email.</span></div></div><div className="jp-email-actions"><button className="jp-secondary-button" onClick={()=>void refresh()}><RefreshCw size={15}/> Refresh status</button><button className="jp-primary-button" disabled={busy==="scan"} onClick={()=>void scan()}><RefreshCw size={15}/>{busy==="scan"?"Scanning...":"Scan job emails"}</button><button className="jp-email-disconnect" disabled={busy==="disconnect"} onClick={()=>void disconnect()}>Disconnect</button></div></div> :
        <div className="jp-email-empty"><p>Connect the Gmail account where you receive job alerts and recruiter emails.</p><button className="jp-primary-button" disabled={busy==="connect"} onClick={()=>void connect()}><Link2 size={16}/>{busy==="connect"?"Opening Google...":"Connect Gmail"}</button><button className="jp-text-button" onClick={()=>void refresh()}><RefreshCw size={14}/> Refresh status</button></div>}
      </div>
      <div className="jp-panel" style={{ marginBottom: 16 }}>
        <div className="jp-panel-heading"><div><h3>Send an application email</h3><p>Choose a profile and its linked resume. Review every message before sending.</p></div><Mail/></div>
        <div className="jp-email-form">
          <label>Career profile<select value={profileId} onChange={e=>{const id=Number(e.target.value);setProfileId(id);setResumeId(resumes.find(r=>r.career_profile_id===id)?.id || "");}}>{profiles.map(p=><option key={p.id} value={p.id}>{p.profile_name}{p.is_default?" · Default":""}</option>)}</select></label>
          <label>Resume attachment<select value={resumeId} onChange={e=>setResumeId(e.target.value?Number(e.target.value):"")}><option value="">Select linked resume</option>{resumes.filter(r=>r.career_profile_id===profileId).map(r=><option key={r.id} value={r.id}>{r.filename}</option>)}</select></label>
          <label>Recipient email<input type="email" required value={recipient} onChange={e=>setRecipient(e.target.value)} placeholder="hr@company.com"/></label>
          <label>Subject<input value={mailSubject} onChange={e=>setMailSubject(e.target.value)}/></label>
          <label>Message<textarea rows={6} value={mailBody} onChange={e=>setMailBody(e.target.value)}/></label>
          <button className="jp-primary-button" disabled={busy==="send"||!connected} onClick={()=>void sendApplicationEmail()}><Mail size={15}/>{busy==="send"?"Sending…":"Review and send with resume"}</button>
          <p style={{fontSize:11,color:"#9da7c1"}}>If Gmail was connected before send permission was added, disconnect and reconnect it, then approve the updated Google consent screen. Automatic background sending is disabled.</p>
        </div>
      </div>

      <div className="jp-panel"><div className="jp-panel-heading"><div><h3>Recruiter replies & interview updates</h3><p>{hrMessages.length} classified messages · drafts stay editable and are never sent automatically</p></div><div className="jp-email-actions"><button className="jp-secondary-button" disabled={!connected||busy==="replies"} onClick={()=>void scanReplies()}><RefreshCw size={14}/>{busy==="replies"?"Scanning…":"Scan replies"}</button></div></div>
        {hrMessages.length===0?<div className="jp-email-empty small">No recruiter replies found. Connect Gmail and scan replies.</div>:<div className="jp-email-list">{hrMessages.map(item=><article className="jp-email-lead" key={item.id} style={{alignItems:"stretch"}}><div style={{flex:1,display:"grid",gap:7}}><strong>{item.category.replace(/_/g," ")} · {item.subject}</strong><span>{item.sender} · {item.received_at?new Date(item.received_at).toLocaleString():"Date unavailable"}</span><small>{item.snippet}</small><textarea rows={4} value={replyDrafts[item.id] ?? defaultReply(item)} onChange={e=>setReplyDrafts(v=>({...v,[item.id]:e.target.value}))} style={{width:"100%",boxSizing:"border-box",background:"#0c1020",color:"#edf0ff",border:"1px solid #303650",borderRadius:8,padding:10,fontSize:11}}/><button disabled={!connected||busy==="reply-"+item.id||sentReplyIds.includes(item.id)} onClick={()=>void sendReply(item)}>{sentReplyIds.includes(item.id)?"Reply sent":busy==="reply-"+item.id?"Sending…":"Review & send reply"}</button></div></article>)}</div>}
        <p style={{fontSize:10,color:"#9da7c1"}}>Interview scheduling, salary negotiation, accepting offers and legal commitments should be written and approved by you. JobPilot only sends after you review and confirm each reply.</p>
      </div>
      <div className="jp-email-grid">
        <div className="jp-panel"><div className="jp-panel-heading"><div><h3>Detected job leads</h3><p>{leads.length} messages identified from your inbox</p></div><BriefcaseBusiness/></div>
          {leads.length===0?<div className="jp-email-empty small">No job leads yet. Connect Gmail and scan your inbox.</div>:<div className="jp-email-list">{leads.map(lead=><article className="jp-email-lead" key={lead.id}><div><strong>{lead.job_title}</strong><span>{lead.company} · {lead.sender}</span><small>{lead.subject}</small></div><div className="jp-email-lead-actions">{lead.apply_url&&<a href={lead.apply_url} target="_blank" rel="noreferrer" aria-label="Open application link"><ExternalLink size={15}/></a>}<button disabled={busy===`prepare-${lead.id}`||lead.status==="prepared"} onClick={()=>void prepare(lead.id)}>{lead.status==="prepared"?"Prepared":"Prepare"}</button></div></article>)}</div>}
        </div>
        <div className="jp-panel"><div className="jp-panel-heading"><div><h3>Application review queue</h3><p>Prepared applications awaiting your decision</p></div><ShieldCheck/></div>
          {applications.length===0?<div className="jp-email-empty small">Your review queue is empty.</div>:<div className="jp-email-list">{applications.map(app=><article className="jp-email-lead" key={app.id}><div><strong>{app.job_title}</strong><span>{app.company}</span><small>Status: {app.status.replace(/_/g," ")}</small></div>{app.application_url&&<a href={app.application_url} target="_blank" rel="noreferrer"><ExternalLink size={15}/></a>}</article>)}</div>}
        </div>
      </div>
      <div className="jp-email-safety"><ShieldCheck size={17}/><p><strong>You stay in control.</strong> JobPilot reads Gmail with read-only permission. It never submits an external job application automatically; verify each lead and review the application yourself.</p><button onClick={signOut}><LogOut size={15}/> Sign out</button></div>
    </>}
    <style>{`.jp-email-page{display:grid;gap:15px}.jp-email-hero{display:flex;align-items:center;gap:16px;padding:24px;background:radial-gradient(ellipse at 85% 20%,#7055d733,transparent 45%),#15182b;border:1px solid #7962c44a;border-radius:14px}.jp-email-hero-icon{width:55px;height:55px;display:grid;place-items:center;border-radius:15px;background:#8f70ff24;color:#c3b2ff;flex-shrink:0}.jp-email-hero h2{font:700 25px 'Space Grotesk';margin:0}.jp-email-hero h2 span{color:#ad98ff}.jp-email-hero p,.jp-email-empty p{font-size:11px;line-height:1.7;color:#9da5c0;margin:7px 0 0}.jp-email-auth{max-width:560px}.jp-email-form{display:grid;gap:13px;max-width:410px;margin:20px 0}.jp-email-form label{display:grid;gap:6px;color:#aeb6cf;font-size:10px}.jp-email-form input{height:41px;border:1px solid #303650;border-radius:8px;padding:0 12px;background:#0c1020;color:white;outline:none}.jp-email-state{padding:7px 10px;border-radius:20px;background:#f0a95d16;color:#f0b66e;font-size:9px}.jp-email-state.is-connected{background:#4bcb9a18;color:#68d9ad}.jp-email-empty{display:flex;align-items:center;gap:12px;flex-wrap:wrap}.jp-email-empty p{margin:0;flex:1;min-width:220px}.jp-email-empty.small{font-size:10px;color:#8991ac;padding:12px 0}.jp-email-connected{display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap}.jp-email-gmail{display:flex;align-items:center;gap:11px;color:#b9a5ff}.jp-email-gmail div{display:grid;gap:4px}.jp-email-gmail strong{font-size:11px;color:#eee}.jp-email-gmail span{font-size:9px;color:#929ab4}.jp-email-actions{display:flex;gap:8px;flex-wrap:wrap}.jp-email-disconnect{border:1px solid #e27b7b55;background:#e27b7b12;color:#f0a2a2;border-radius:8px;padding:0 12px;font-size:10px;cursor:pointer}.jp-email-grid{display:grid;grid-template-columns:1fr 1fr;gap:14px}.jp-email-list{display:grid}.jp-email-lead{display:flex;align-items:center;justify-content:space-between;gap:10px;border-top:1px solid #ffffff12;padding:12px 0}.jp-email-lead>div:first-child{display:grid;gap:4px;min-width:0}.jp-email-lead strong{font-size:11px}.jp-email-lead span,.jp-email-lead small{font-size:9px;color:#929ab4;overflow-wrap:anywhere}.jp-email-lead-actions{display:flex;align-items:center;gap:9px;flex-shrink:0}.jp-email-lead a{color:#b29cff}.jp-email-lead button{border:1px solid #9478f755;background:#8b6aff1b;color:#c8b8ff;border-radius:7px;padding:7px 10px;font-size:9px;cursor:pointer}.jp-email-lead button:disabled{opacity:.55;cursor:default}.jp-email-alert{display:flex;align-items:center;gap:9px;padding:11px 13px;border-radius:9px;font-size:10px}.jp-email-alert.success{background:#4bcb9a12;color:#73dcb4;border:1px solid #4bcb9a33}.jp-email-alert.error{background:#e27b7b12;color:#f0a2a2;border:1px solid #e27b7b33}.jp-email-safety{display:flex;align-items:center;gap:10px;padding:13px;background:#8b6aff12;border:1px solid #8b6aff2a;border-radius:10px;color:#b6a4ff}.jp-email-safety p{font-size:9px;line-height:1.6;color:#a5abc2;flex:1;margin:0}.jp-email-safety strong{color:#cbbdff}.jp-email-safety button{display:flex;align-items:center;gap:6px;background:none;border:0;color:#a99aff;font-size:9px;cursor:pointer}@media(max-width:850px){.jp-email-grid{grid-template-columns:1fr}.jp-email-hero h2{font-size:20px}}@media(max-width:560px){.jp-email-hero{align-items:flex-start;padding:17px}.jp-email-hero-icon{width:42px;height:42px}.jp-email-empty{align-items:flex-start;flex-direction:column}.jp-email-safety{align-items:flex-start;flex-wrap:wrap}.jp-email-safety p{min-width:calc(100% - 30px)}}`}</style>
  </section>;
}
