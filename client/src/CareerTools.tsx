import { useEffect, useState } from "react";
import { useAuth } from "./AuthGate";
import { Sparkles, Clipboard, ShieldAlert, Target, FileCheck2, MessageCircle, BookOpen } from "lucide-react";

const API = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8001";
type Props = { mode: "interview" | "career" };
type Profile = { id: number; profile_name: string };
type Resume = { id: number; filename: string; career_profile_id: number | null };

export default function CareerTools({ mode }: Props) {
  const { token } = useAuth();
  const [profiles, setProfiles] = useState<Profile[]>([]);
  const [resumes, setResumes] = useState<Resume[]>([]);
  const [profileId, setProfileId] = useState<number | "">("");
  const [resumeId, setResumeId] = useState<number | "">("");
  const [role, setRole] = useState("");
  const [company, setCompany] = useState("");
  const [location, setLocation] = useState("");
  const [description, setDescription] = useState("");
  const [interviewQuestion, setInterviewQuestion] = useState("");
  const [interviewAnswer, setInterviewAnswer] = useState("");
  const [senderEmail, setSenderEmail] = useState("");
  const [url, setUrl] = useState("");
  const [offerA, setOfferA] = useState({ base: "", variable: "", bonus: "" });
  const [offerB, setOfferB] = useState({ base: "", variable: "", bonus: "" });
  const [experienceLevel, setExperienceLevel] = useState("entry level");
  const [busy, setBusy] = useState("");
  const [result, setResult] = useState<any>(null);
  const [error, setError] = useState("");
  const [copilotQuestion, setCopilotQuestion] = useState("");
  const [copilotAnswer, setCopilotAnswer] = useState("");
  const headers = { Authorization: "Bearer " + token, "Content-Type": "application/json" };

  useEffect(() => {
    Promise.all([
      fetch(API + "/api/career-profiles/", { headers: { Authorization: "Bearer " + token } }).then(r => r.json()),
      fetch(API + "/api/resume/list", { headers: { Authorization: "Bearer " + token } }).then(r => r.json())
    ]).then(([p, r]) => {
      const ps: Profile[] = p.profiles || []; const rs: Resume[] = r.resumes || [];
      setProfiles(ps); setResumes(rs);
      const active = ps[0]; if (active) {
        setProfileId(active.id);
        fetch(API + "/api/career-tools/learning-roadmap/latest?profile_id=" + active.id, { headers: { Authorization: "Bearer " + token } }).then(response => response.json()).then(data => { if (data.plan) setResult({ ...data.plan, tool: "learning-roadmap" }); }).catch(() => undefined);
      }
      const resume = rs.find(x => x.career_profile_id === active?.id); if (resume) setResumeId(resume.id);
    }).catch(() => setError("Could not load your profiles and resumes."));
  }, [token]);

  async function run(tool: string) {
    setBusy(tool); setError(""); setResult(null);
    try {
      const payload: any = { profile_id: profileId, resume_id: resumeId, role, company, job_description: description, sender_email: senderEmail, url, question: interviewQuestion, answer: interviewAnswer, location, a_base: offerA.base, a_variable: offerA.variable, a_bonus: offerA.bonus, b_base: offerB.base, b_variable: offerB.variable, b_bonus: offerB.bonus, experience_level: experienceLevel };
      const response = await fetch(API + "/api/career-tools/" + tool, { method: "POST", headers, body: JSON.stringify(payload) });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "The career tool could not complete this request.");
      setResult({ ...data, tool });
    } catch (err) { setError(err instanceof Error ? err.message : "Tool failed."); }
    finally { setBusy(""); }
  }

  async function askCopilot() {
    setBusy("ai-assistant"); setError(""); setCopilotAnswer("");
    try {
      const response = await fetch(API + "/api/career-tools/ai-assistant", { method: "POST", headers, body: JSON.stringify({ profile_id: profileId, resume_id: resumeId, question: copilotQuestion, job_description: description }) });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "AI Career Copilot could not complete this request.");
      setCopilotAnswer(data.answer || "No response was returned.");
    } catch (err) { setError(err instanceof Error ? err.message : "AI Career Copilot failed."); }
    finally { setBusy(""); }
  }

  async function savePublicLead(job: any) {
    setBusy("save-lead"); setError("");
    try {
      const response = await fetch(API + "/api/career-tools/company-lead-searches/save", { method: "POST", headers, body: JSON.stringify({ company: job.company, job_title: job.title, application_url: job.url, profile_id: profileId || null, resume_id: resumeId || null }) });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not save this listing.");
      setResult((current: any) => ({ ...current, saved_urls: [...(current.saved_urls || []), job.url] }));
    } catch (err) { setError(err instanceof Error ? err.message : "Could not save this listing."); }
    finally { setBusy(""); }
  }

  async function toggleRoadmapTask(taskId: string, completed: boolean) {
    if (!result?.plan_id) return;
    try {
      const response = await fetch(API + "/api/career-tools/learning-roadmap/" + result.plan_id + "/progress", { method: "PATCH", headers, body: JSON.stringify({ task_id: taskId, completed }) });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not save roadmap progress.");
      setResult((current: any) => ({ ...current, completed_task_ids: data.completed_task_ids }));
    } catch (err) { setError(err instanceof Error ? err.message : "Progress update failed."); }
  }

  const panel: React.CSSProperties = { background: "#111526", border: "1px solid #ffffff20", borderRadius: 15, padding: 18, color: "#edf0ff", display: "grid", gap: 12 };
  const field: React.CSSProperties = { width: "100%", boxSizing: "border-box", background: "#0c1020", color: "white", border: "1px solid #343b58", borderRadius: 8, padding: 10 };
  const button: React.CSSProperties = { background: "#7558db", color: "white", border: 0, borderRadius: 8, padding: "10px 13px", cursor: "pointer", display: "inline-flex", alignItems: "center", gap: 7 };
  function label(text: string, value: string, set: (v: string) => void, placeholder: string, multiline = false) {
    return <label style={{ display: "grid", gap: 6, fontSize: 11, color: "#c3c9dc" }}>{text}{multiline ? <textarea rows={5} value={value} onChange={e => set(e.target.value)} placeholder={placeholder} style={{ ...field, resize: "vertical" }} /> : <input value={value} onChange={e => set(e.target.value)} placeholder={placeholder} style={field} />}</label>;
  }
  const isInterview = mode === "interview";
  return <div style={{ display: "grid", gap: 15 }}>
    <section style={panel}>
      <div style={{ color: "#b6a4ff", fontSize: 10, fontWeight: 800, letterSpacing: 1.2 }}>{isInterview ? "INTERVIEW PREPARATION" : "CAREER INTELLIGENCE WORKSPACE"}</div>
      <h2 style={{ margin: 0 }}>{isInterview ? "Interview Coach" : "Career Insights & Resume Tools"}</h2>
      <p style={{ color: "#9da7c1", fontSize: 12, margin: 0 }}>{isInterview ? "Generate role-specific technical and behavioral practice questions from your selected career profile." : "Run an ATS-style keyword check, build a 90-day learning roadmap, research company hiring signals, draft a cover letter and screen suspicious job messages. Scam checks are heuristic warnings, not proof that a vacancy is fraudulent."}</p>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(210px,1fr))", gap: 10 }}>
        <label style={{ display: "grid", gap: 6, fontSize: 11 }}>Career profile<select value={profileId} onChange={e => { const id = Number(e.target.value); setProfileId(id); setResumeId(resumes.find(r => r.career_profile_id === id)?.id || ""); }} style={field}>{profiles.map(p => <option key={p.id} value={p.id}>{p.profile_name}</option>)}</select></label>
        <label style={{ display: "grid", gap: 6, fontSize: 11 }}>Linked resume<select value={resumeId} onChange={e => setResumeId(e.target.value ? Number(e.target.value) : "")} style={field}><option value="">No resume selected</option>{resumes.filter(r => r.career_profile_id === profileId).map(r => <option key={r.id} value={r.id}>{r.filename}</option>)}</select></label>
      </div>
      {label("Target role", role, setRole, "SOC Analyst Intern / Python Developer")}
      {!isInterview && <>{label("Company (for cover letter / scam check)", company, setCompany, "Company name")}{label("Preferred location (for company lead research)", location, setLocation, "India / Remote / Ludhiana")}</>}
      {label("Job description or message text", description, setDescription, "Paste the job description, required skills or recruiter message…", true)}
      {!isInterview && <details style={{ border: "1px solid #ffffff20", borderRadius: 9, padding: 10 }}><summary style={{ cursor: "pointer" }}>Offer comparison inputs (annual amounts)</summary><p style={{ fontSize: 10, color: "#9da7c1" }}>Enter amounts in INR or another single currency, using the same unit for both offers.</p><div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(180px,1fr))", gap: 10 }}>{(["base","variable","bonus"] as const).map(k => <label key={k} style={{ display: "grid", gap: 5, fontSize: 11 }}>Offer A {k}<input type="number" min="0" value={offerA[k]} onChange={e => setOfferA(v => ({ ...v, [k]: e.target.value }))} style={field} /></label>)}{(["base","variable","bonus"] as const).map(k => <label key={k} style={{ display: "grid", gap: 5, fontSize: 11 }}>Offer B {k}<input type="number" min="0" value={offerB[k]} onChange={e => setOfferB(v => ({ ...v, [k]: e.target.value }))} style={field} /></label>)}</div></details>}
      {!isInterview && <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(210px,1fr))", gap: 10 }}>{label("Recruiter email", senderEmail, setSenderEmail, "hr@company.com")}{label("Job / application URL", url, setUrl, "https://company.com/careers")}</div>}
      {isInterview ? <><button disabled={!!busy || !profileId} onClick={() => void run("interview")} style={button}><MessageCircle size={16} /> {busy ? "Preparing…" : "Generate interview questions"}</button><div style={{ borderTop: "1px solid #ffffff20", paddingTop: 12, display: "grid", gap: 9 }}><strong>Practice an answer</strong>{label("Interview question", interviewQuestion, setInterviewQuestion, "Paste one question from your interview practice…", true)}{label("Your answer", interviewAnswer, setInterviewAnswer, "Write how you would answer in a real interview…", true)}<button disabled={!!busy || !profileId || interviewQuestion.trim().length < 8 || interviewAnswer.trim().length < 30} onClick={() => void run("interview/evaluate")} style={button}><Target size={15} /> {busy ? "Reviewing…" : "Evaluate my answer"}</button></div></> :
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <button disabled={!!busy || !profileId} onClick={() => void run("ats")} style={button}><FileCheck2 size={15} /> ATS check</button>
          <button disabled={!!busy || !profileId} onClick={() => void run("skill-gap")} style={button}><Target size={15} /> Skill gap</button>
          <button disabled={!!busy || !profileId} onClick={() => void run("learning-roadmap")} style={button}><BookOpen size={15} /> 90-day roadmap</button>
          <button disabled={!!busy || !profileId} onClick={() => void run("company-lead-searches")} style={button}><Sparkles size={15} /> Find company leads</button>
          <button disabled={!!busy} onClick={() => void run("offer-compare")} style={button}>Compare job offers</button>
          <label style={{display:"grid",gap:5,fontSize:11}}>Experience level<select value={experienceLevel} onChange={e=>setExperienceLevel(e.target.value)} style={field}><option value="entry level">Entry level / fresher</option><option value="0-2 years">0–2 years</option><option value="3-5 years">3–5 years</option><option value="6-10 years">6–10 years</option><option value="10+ years">10+ years</option></select></label>
          <button disabled={!!busy} onClick={() => void run("salary-research")} style={button}>Research market salary</button>
          <button disabled={!!busy || !profileId || !resumeId || description.trim().length < 80} onClick={() => void run("resume-tailor")} style={button}><FileCheck2 size={15} /> Tailor resume</button>
          <button disabled={!!busy || !profileId} onClick={() => void run("cover-letter")} style={button}><BookOpen size={15} /> Cover letter</button>
          <button disabled={!!busy} onClick={() => void run("scam-check")} style={{ ...button, background: "#9a6332" }}><ShieldAlert size={15} /> Scam check</button>
        </div>}
      {error && <p style={{ color: "#ffaaaa", margin: 0 }}>{error}</p>}
    </section>
    <section style={panel}>
      <div style={{ color: "#b6a4ff", fontSize: 10, fontWeight: 800, letterSpacing: 1.2 }}>GROUNDED AI CAREER COPILOT</div>
      <h3 style={{ margin: 0 }}>Ask your career assistant</h3>
      <p style={{ color: "#9da7c1", fontSize: 11, margin: 0 }}>Get personalized help using your selected profile, linked resume and optional job description. Requires an AI provider key configured by the server administrator.</p>
      <textarea rows={3} value={copilotQuestion} onChange={e => setCopilotQuestion(e.target.value)} placeholder="Example: Based on my resume, what should I improve for an entry-level SOC Analyst role?" style={{ ...field, resize: "vertical" }} />
      <button disabled={!!busy || !profileId || copilotQuestion.trim().length < 8} onClick={() => void askCopilot()} style={button}><Sparkles size={15} /> {busy === "ai-assistant" ? "Thinking…" : "Ask AI Career Copilot"}</button>
      {copilotAnswer && <div style={{ border: "1px solid #ffffff20", borderRadius: 10, padding: 14, whiteSpace: "pre-wrap", lineHeight: 1.7, fontSize: 12 }}>{copilotAnswer}<p style={{ color: "#f0c17b", fontSize: 10, marginBottom: 0 }}>AI-generated guidance. Verify facts; no application or message has been sent.</p></div>}
    </section>
    {result && <section style={panel}>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8 }}><h3 style={{ margin: 0 }}>Result</h3><span style={{ color: "#9da7c1", fontSize: 10 }}>Rule-based assistance · verify before use</span></div>
      {result.tool === "ats" && <><div style={{ fontSize: 42, fontWeight: 800, color: "#b6a4ff" }}>{result.ats_score}/100</div><p style={{ color: "#9da7c1", fontSize: 11 }}>Heuristic ATS-style score for {result.resume_filename}</p><strong>Matched skills</strong><p>{(result.matched_skills || []).join(", ") || "No detected matches"}</p><strong>Missing skills</strong><p>{(result.missing_skills || []).join(", ") || "No missing skills detected"}</p><ul>{(result.suggestions || []).map((x: string) => <li key={x}>{x}</li>)}</ul></>}
      {result.tool === "skill-gap" && <><strong>Skill coverage: {result.coverage_percent}%</strong><p>Matched: {(result.matched_skills || []).join(", ") || "None"}</p><p>Missing: {(result.missing_skills || []).join(", ") || "None"}</p>{Object.entries(result.roadmap || {}).map(([period, tasks]: any) => <div key={period}><strong>{period.replace("_", " ").toUpperCase()}</strong><ul>{tasks.map((task: string) => <li key={task}>{task}</li>)}</ul></div>)}</>}
      {result.tool === "company-lead-searches" && <><h3 style={{ margin: 0 }}>Hiring research · {result.role}</h3><p style={{ color: "#9da7c1", fontSize: 11 }}>Search location: {result.location}</p>{(result.leads || []).map((lead: any) => <div key={lead.label} style={{ borderTop: "1px solid #ffffff18", padding: "11px 0", display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12 }}><div><strong>{lead.label}</strong><p style={{ color: "#9da7c1", fontSize: 10, margin: "5px 0 0" }}>{lead.query}</p></div><a href={lead.search_url} target="_blank" rel="noreferrer" style={{ color: "#b6a4ff", fontSize: 10, whiteSpace: "nowrap" }}>Search results ↗</a></div>)}<p style={{ color: "#f0c17b", fontSize: 10 }}>{result.notice}</p><p style={{ color: "#9da7c1", fontSize: 10 }}>{result.method}</p></>}
      {result.tool === "learning-roadmap" && <><h3 style={{ margin: 0 }}>{result.target_role} · {result.estimated_duration_weeks}-week plan</h3><p style={{ color: "#9da7c1", fontSize: 11 }}>Current detected skills: {(result.current_skills || []).join(", ") || "Add skills and experience to your profile for better personalization."}</p><strong>Priority skill gaps</strong><p>{(result.priority_gaps || []).join(", ") || "No priority gaps detected by this keyword check."}</p><div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(160px,1fr))", gap: 8 }}>{(result.milestones || []).map((m: any) => <div key={m.day} style={{ border: "1px solid #ffffff20", borderRadius: 9, padding: 10 }}><strong>Day {m.day}</strong><p style={{ color: "#aab3cc", fontSize: 10 }}>{m.goal}</p></div>)}</div><strong>Weekly learning plan</strong>{(result.weekly_plan || []).map((w: any) => <div key={w.week} style={{ borderTop: "1px solid #ffffff18", padding: "10px 0" }}><strong>Week {w.week} · {w.phase}</strong>{w.tasks.map((task: string, index: number) => { const taskId = `week-${w.week}-task-${index}`; return <label key={taskId} style={{ display: "flex", gap: 8, alignItems: "flex-start", padding: "5px 0", fontSize: 12 }}><input type="checkbox" checked={(result.completed_task_ids || []).includes(taskId)} onChange={e => void toggleRoadmapTask(taskId, e.target.checked)} /><span>{task}</span></label>; })}</div>)}<strong>Portfolio project idea</strong><p>{result.project_idea}</p><p style={{ color: "#9da7c1", fontSize: 10 }}>{result.guardrail} {result.method}</p></>}
      {result.tool === "company-lead-searches" && <><strong>Live configured public board vacancies</strong>{(result.public_board_vacancies || []).map((job: any) => <div key={job.url} style={{ borderTop: "1px solid #ffffff18", padding: 9 }}><strong>{job.title}</strong><p style={{ margin: "4px 0", fontSize: 11 }}>{job.company} · {job.location} · {job.source}</p><div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}><a href={job.url} target="_blank" rel="noreferrer" style={{ color: "#b6a4ff" }}>View employer listing ↗</a><button disabled={!!busy || (result.saved_urls || []).includes(job.url)} onClick={() => void savePublicLead(job)} style={button}>{(result.saved_urls || []).includes(job.url) ? "Saved to tracker" : "Save to tracker"}</button></div><p style={{ fontSize: 10, color: "#9da7c1" }}>{job.verification_note}</p></div>)}<p style={{ fontSize: 10, color: "#9da7c1" }}>{result.public_board_note}</p></>}
      {result.tool === "salary-research" && <><strong>Market salary research · {result.role}</strong><p>Location: {result.location} · Experience: {result.experience_level}</p>{result.sources.map((source: any) => <div key={source.name} style={{borderTop:"1px solid #ffffff18",padding:"9px 0",display:"flex",justifyContent:"space-between",gap:10}}><span><strong>{source.name}</strong><small style={{display:"block",color:"#9da7c1"}}>{source.domain}</small></span><a href={source.search_url} target="_blank" rel="noreferrer" style={{color:"#b6a4ff"}}>Research salary ↗</a></div>)}<p style={{fontSize:10,color:"#f0c17b"}}>{result.notice}</p></>}
      {result.tool === "offer-compare" && <><strong>Offer comparison · {result.currency}</strong><div>Offer A: recurring annual cash {result.offer_a.recurring_annual_cash.toLocaleString()} · first-year cash {result.offer_a.first_year_cash.toLocaleString()}</div><div>Offer B: recurring annual cash {result.offer_b.recurring_annual_cash.toLocaleString()} · first-year cash {result.offer_b.first_year_cash.toLocaleString()}</div><strong>{result.higher_first_year_cash} has higher first-year cash</strong><p>{result.notice}</p></>}
      {result.tool === "cover-letter" && <><textarea readOnly rows={16} value={result.cover_letter} style={{ ...field, whiteSpace: "pre-wrap" }} /><button style={button} onClick={() => void navigator.clipboard.writeText(result.cover_letter)}><Clipboard size={15} /> Copy cover letter</button><p style={{ color: "#9da7c1", fontSize: 10 }}>{result.method}</p></>}
      {result.tool === "resume-tailor" && <><p>Target role: <strong>{result.targeted_role}</strong> · Resume: {result.resume_filename}</p><strong>Skills already supported by your profile</strong><p>{(result.matched_skills || []).join(", ") || "No matching skills detected"}</p><strong>Skills not evidenced yet</strong><p>{(result.missing_skills || []).join(", ") || "No gaps detected by this keyword check"}</p>{(result.tailoring_sections || []).map((section: any) => <div key={section.section} style={{ borderTop: "1px solid #ffffff18", padding: "10px 0" }}><strong>{section.section}</strong><p>{section.action}</p><p style={{ color: "#9da7c1", fontSize: 11 }}>{Array.isArray(section.evidence) ? section.evidence.join(", ") : section.evidence}</p></div>)}<p style={{ color: "#9da7c1", fontSize: 10 }}>{result.truthfulness_guardrail} {result.method}</p></>}
      {result.tool === "interview" && <><p>Practice for: <strong>{result.role}</strong></p>{result.questions.map((q: any, i: number) => <div key={i} style={{ borderTop: "1px solid #ffffff18", padding: "10px 0" }}><span style={{ color: "#b6a4ff", fontSize: 10 }}>{q.category}</span><div>{i + 1}. {q.question}</div></div>)}</>}
      {result.tool === "interview/evaluate" && <><div style={{ fontSize: 34, fontWeight: 800, color: "#b6a4ff" }}>{result.practice_score}/100</div><p style={{ color: "#9da7c1", fontSize: 11 }}>Practice rubric score · {result.word_count} words</p><strong>Rubric</strong><ul>{Object.entries(result.rubric || {}).map(([key, value]) => <li key={key}>{key.replace(/_/g, " ")}: {String(value)}</li>)}</ul><strong>Strengths</strong><ul>{(result.strengths || []).map((x: string) => <li key={x}>{x}</li>)}</ul><strong>Improvements</strong><ul>{(result.improvements || []).map((x: string) => <li key={x}>{x}</li>)}</ul><p style={{ color: "#9da7c1", fontSize: 10 }}>{result.method}</p></>}
      {result.tool === "scam-check" && <><div style={{ fontSize: 28, fontWeight: 800, color: result.risk_level === "high" ? "#ff8585" : result.risk_level === "medium" ? "#f4be70" : "#7edbb0" }}>{result.risk_level.toUpperCase()} RISK · {result.risk_score}/100</div><p style={{ color: "#9da7c1", fontSize: 10 }}>Risk score is a screening signal only. A low score does not verify the employer.</p><ul>{result.warning_signs.map((x: string) => <li key={x}>{x}</li>)}</ul><ul>{result.checks.map((x: string) => <li key={x}>{x}</li>)}</ul><p style={{ color: "#9da7c1", fontSize: 10 }}>{result.disclaimer}</p></>}
    </section>}
  </div>;
}
