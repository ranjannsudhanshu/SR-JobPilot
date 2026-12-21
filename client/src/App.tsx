
import { useEffect, useMemo, useRef, useState } from "react";
import EmailAutomation from "./EmailAutomation";
import CloudAgentSettings from "./CloudAgentSettings";
import DailyReport from "./DailyReport";
import FollowUps from "./FollowUps";
import ResumeStudio from "./ResumeStudio";
import ProfileManager from "./ProfileManager";
import ApplicationTracker from "./ApplicationTracker";
import AdminPanel from "./AdminPanel";
import CareerTools from "./CareerTools";
import AuthGate, { useAuth } from "./AuthGate";
import {
  Activity, ArrowUpRight, Bell, Bookmark, BriefcaseBusiness, Mail,
  Building2, Check, ChevronDown, FileText, Filter, Globe2,
  LayoutDashboard, MapPin, Menu, MessageSquare, Search,
  Settings, ShieldCheck, Sparkles, Target, TrendingUp,
  Users, X, Zap, ExternalLink, Clock3, RefreshCw,
  GraduationCap, Send, CircleCheck, Briefcase, Code2
} from "lucide-react";

type Job = {
  id: string;
  title: string;
  company: string;
  location: string;
  remote: boolean;
  description: string;
  tags: string[];
  job_types: string[];
  url: string;
  source: string;
  posted_at?: string | null;
  freshness?: string;
  age_days?: number | null;
  match_score: number;
  match_reasons?: string[];
  experience_fit?: string;
  agent_discovered?: boolean;
  external_id?: string;
};

type Page =
  | "Overview"
  | "Discover Jobs"
  | "Saved Jobs"
  | "Applications"
  | "Follow-ups"
  | "Email Automation"
  | "Resume Studio"
  | "My Profile"
  | "Interview Coach"
  | "Career Insights"
  | "Settings"
  | "Admin";

const navGroups = [
  {
    label: "WORKSPACE",
    items: [
      { name: "Overview" as Page, icon: LayoutDashboard },
      { name: "Discover Jobs" as Page, icon: Search },
      { name: "Saved Jobs" as Page, icon: Bookmark },
      { name: "Applications" as Page, icon: BriefcaseBusiness },
      { name: "Follow-ups" as Page, icon: Clock3 },
      { name: "My Profile" as Page, icon: Users },
      { name: "Email Automation" as Page, icon: Mail },
    ],
  },
  {
    label: "AI CAREER TOOLS",
    items: [
      { name: "Resume Studio" as Page, icon: FileText },
      { name: "Interview Coach" as Page, icon: MessageSquare },
      { name: "Career Insights" as Page, icon: TrendingUp },
    ],
  },
];

const API = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8001";

function cleanText(value: string) {
  return (value || "")
    .replace(/<[^>]*>/g, " ")
    .replace(/&nbsp;/gi, " ")
    .replace(/&amp;/gi, "&")
    .replace(/&quot;/gi, '"')
    .replace(/&#39;/gi, "'")
    .replace(/\s+/g, " ")
    .trim();
}

function getInitials(name: string) {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((word) => word[0])
    .join("")
    .toUpperCase() || "JP";
}

function timeAgo(date?: string | null) {
  if (!date) return "Recently listed";
  const diff = Math.max(0, Date.now() - new Date(date).getTime());
  if (!Number.isFinite(diff)) return "Recently listed";
  const days = Math.floor(diff / 86400000);
  if (days === 0) return "Today";
  if (days === 1) return "1 day ago";
  return `${days} days ago`;
}

function Dashboard() {
  const { token, user, signOut } = useAuth();
  const [page, setPage] = useState<Page>("Overview");
  const [jobs, setJobs] = useState<Job[]>([]);
  const [profileOptions, setProfileOptions] = useState<{id:number;profile_name:string;is_default:boolean}[]>([]);
  const [activeProfileId, setActiveProfileId] = useState<number | "">("");
  const [saved, setSaved] = useState<string[]>([]);
  const [savedJobs, setSavedJobs] = useState<Job[]>([]);
  const [savedRecordIds, setSavedRecordIds] = useState<Record<string, number>>({});
  const [applied, setApplied] = useState<string[]>([]);
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("all");
  const [remoteOnly, setRemoteOnly] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [apiOnline, setApiOnline] = useState(false);
  const [mobileMenu, setMobileMenu] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const jobsRequestId = useRef(0);

  async function loadJobs() {
    const requestId = ++jobsRequestId.current;
    setLoading(true);
    setError("");
    try {
      const profileQuery = activeProfileId ? `&profile_id=${activeProfileId}` : "";
      const response = await fetch(`${API}/api/jobs/recommended?page=1${profileQuery}`, { headers: { Authorization: `Bearer ${token}` } });
      if (!response.ok) {
        throw new Error(`Job service returned ${response.status}`);
      }
      const data = await response.json();
      if (!data.success || !Array.isArray(data.jobs)) {
        throw new Error("Unexpected response from job service.");
      }
      if (requestId !== jobsRequestId.current) return;
      setJobs(data.jobs);
      const trackerResponse = await fetch(`${API}/api/automation/applications`, { headers: { Authorization: `Bearer ${token}` } });
      if (requestId !== jobsRequestId.current) return;
      if (trackerResponse.ok) {
        const trackerData = await trackerResponse.json();
        const trackedUrls = new Set((trackerData.applications || []).map((item: any) => item.application_url).filter(Boolean));
        setApplied(data.jobs.filter((job: Job) => trackedUrls.has(job.url)).map((job: Job) => job.id));
      }
      if (requestId === jobsRequestId.current) setApiOnline(true);
    } catch {
      if (requestId === jobsRequestId.current) {
        setError("Unable to load live jobs. Check the backend connection and try again.");
        setApiOnline(false);
      }
    } finally {
      if (requestId === jobsRequestId.current) {
        setLoading(false);
        setRefreshing(false);
      }
    }
  }

  useEffect(() => {
    let active = true;
    fetch(`${API}/api/career-profiles/`, { headers: { Authorization: `Bearer ${token}` } })
      .then(response => {
        if (!response.ok) throw new Error(`Career profiles returned HTTP ${response.status}`);
        return response.json();
      })
      .then(data => {
        if (!active) return;
        const rows = Array.isArray(data.profiles) ? data.profiles : [];
        setProfileOptions(rows);
        setActiveProfileId(current => current || rows.find((p:any) => p.is_default)?.id || rows[0]?.id || "");
      })
      .catch(() => { if (active) setProfileOptions([]); });
    return () => { active = false; };
  }, [token]);

  useEffect(() => {
    void loadJobs();
    return () => { jobsRequestId.current += 1; };
  }, [token, activeProfileId]);

  useEffect(() => {
    let active = true;
    fetch(`${API}/api/account/saved-jobs`, { headers: { Authorization: `Bearer ${token}` } })
      .then(async response => { const data = await response.json(); if (!response.ok) throw new Error(data.detail || "Could not load saved jobs."); return data; })
      .then(data => {
        if (!active) return;
        const rows: Job[] = (data.jobs || []).map((row: any): Job => ({
          id: row.external_job_id, external_id: row.external_job_id, title: row.title,
          company: row.company, location: row.location || "Not specified", remote: false,
          description: "Saved opportunity. Open the original listing to review its latest details.",
          tags: [], job_types: [], url: row.job_url, source: row.job_source,
          match_score: 0,
        }));
        setSavedJobs(rows);
        setSaved(rows.map(job => job.id));
        setSavedRecordIds(Object.fromEntries((data.jobs || []).map((row: any) => [row.external_job_id, row.id])));
      })
      .catch(() => { if (active) setSavedJobs([]); });
    return () => { active = false; };
  }, [token]);

  const filteredJobs = useMemo(() => {
    return jobs.filter((job) => {
      const text = [
        job.title,
        job.company,
        job.location,
        job.description,
        ...(job.tags || []),
      ].join(" ").toLowerCase();

      const matchesSearch = text.includes(search.toLowerCase().trim());
      const roleText = `${job.title} ${(job.tags || []).join(" ")} ${job.description || ""}`;
      const isCyber = /cyber|security|soc analyst|penetration|information security|network security/i.test(roleText);
      const isSoftware = /software|developer|frontend|front-end|backend|back-end|full[- ]stack|web development|mobile development|application development|programming|javascript|typescript|react|node\.?js|python developer|java developer|\.net|c\+\+ developer/i.test(roleText);
      const matchesCategory =
        category === "all" ||
        (category === "cybersecurity" && isCyber) ||
        (category === "software" && isSoftware);

      return matchesSearch && matchesCategory && (!remoteOnly || job.remote);
    });
  }, [jobs, search, category, remoteOnly]);

  const appliedJobs = jobs.filter((job) => applied.includes(job.id));

  async function toggleSaved(id: string) {
    const isSaved = saved.includes(id);
    try {
      if (isSaved) {
        const recordId = savedRecordIds[id];
        if (!recordId) throw new Error("Saved job record not found. Refresh the page and try again.");
        const response = await fetch(`${API}/api/account/saved-jobs/${recordId}`, { method: "DELETE", headers: { Authorization: `Bearer ${token}` } });
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || "Could not remove saved job.");
        setSaved(previous => previous.filter(item => item !== id));
        setSavedJobs(previous => previous.filter(job => job.id !== id));
        setSavedRecordIds(previous => { const next = { ...previous }; delete next[id]; return next; });
      } else {
        const job = jobs.find(item => item.id === id);
        if (!job) throw new Error("Job details are unavailable. Refresh listings and try again.");
        const response = await fetch(`${API}/api/account/saved-jobs`, {
          method: "POST", headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
          body: JSON.stringify({ job_source: job.source, external_job_id: job.external_id || job.id, title: job.title, company: job.company, location: job.location, job_url: job.url })
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || "Could not save this job.");
        const key = job.external_id || job.id;
        setSaved(previous => previous.includes(key) ? previous : [...previous, key]);
        setSavedRecordIds(previous => ({ ...previous, [key]: data.id }));
        setSavedJobs(previous => previous.some(item => item.id === key) ? previous : [{ ...job, id: key }, ...previous]);
      }
    } catch (err) {
      window.alert(err instanceof Error ? err.message : "Saved jobs could not be updated.");
    }
  }

  async function markApplied(id: string) {
    if (applied.includes(id)) return;
    const job = jobs.find(item => item.id === id);
    if (!job || !activeProfileId) return;
    try {
      const resumeResponse = await fetch(`${API}/api/resume/list`, { headers: { Authorization: `Bearer ${token}` } });
      const resumeData = await resumeResponse.json();
      const resume = (resumeData.resumes || []).find((item: any) => item.career_profile_id === activeProfileId);
      const response = await fetch(`${API}/api/automation/applications`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
        body: JSON.stringify({
          company: job.company, job_title: job.title, application_url: job.url,
          status: "planning", career_profile_id: activeProfileId,
          resume_document_id: resume?.id || null,
          notes: "Saved from job discovery. This entry is tracked only; no external application was submitted."
        })
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || "Could not add this job to the application tracker.");
      setApplied(previous => [...previous, id]);
    } catch (err) {
      window.alert(err instanceof Error ? err.message : "Could not track this job.");
    }
  }

  function navigate(next: Page) {
    setPage(next);
    setMobileMenu(false);
  }

  return (
    <div className="jp-app">
      <style>{styles}</style>

      {mobileMenu && (
        <button
          className="jp-mobile-overlay"
          aria-label="Close navigation"
          onClick={() => setMobileMenu(false)}
        />
      )}

      <aside className={`jp-sidebar ${mobileMenu ? "jp-sidebar-open" : ""}`}>
        <div className="jp-brand">
          <div className="jp-brand-icon"><Zap size={23} fill="currentColor" /></div>
          <div>
            <div className="jp-brand-name">SR JobPilot</div>
            <div className="jp-brand-sub">AI CAREER COMMAND CENTER</div>
          </div>
          <button className="jp-close-menu" onClick={() => setMobileMenu(false)}>
            <X size={19} />
          </button>
        </div>

        <div className="jp-profile-mini">
          <div className="jp-avatar">{user.full_name.split(/\\s+/).map((part) => part[0]).slice(0, 2).join("").toUpperCase()}</div>
          <div className="jp-profile-text">
            <strong>{user.full_name}</strong>
            <span>Job Seeker Account</span>
          </div>
          <span className="jp-online-dot" />
        </div>

        <div className="jp-nav">
          {navGroups.map((group) => (
            <div className="jp-nav-group" key={group.label}>
              <div className="jp-nav-label">{group.label}</div>
              {group.items.map((item) => {
                const Icon = item.icon;
                return (
                  <button
                    key={item.name}
                    className={`jp-nav-item ${page === item.name ? "active" : ""}`}
                    onClick={() => navigate(item.name)}
                  >
                    <Icon size={18} />
                    <span>{item.name}</span>
                    {item.name === "Saved Jobs" && saved.length > 0 && (
                      <span className="jp-nav-count">{saved.length}</span>
                    )}
                  </button>
                );
              })}
            </div>
          ))}
        </div>

        {user.role === "admin" && <div className="jp-nav-group"><div className="jp-nav-label">ADMINISTRATION</div><button className={`jp-nav-item ${page === "Admin" ? "active" : ""}`} onClick={() => navigate("Admin")}><ShieldCheck size={18}/><span>Admin Dashboard</span></button></div>}

        <div className="jp-sidebar-bottom">
          <button
            className={`jp-nav-item ${page === "Settings" ? "active" : ""}`}
            onClick={() => navigate("Settings")}
          >
            <Settings size={18} /><span>Settings</span>
          </button>

          <div className="jp-upgrade">
            <div className="jp-upgrade-icon"><Sparkles size={19} /></div>
            <strong>Your career, accelerated.</strong>
            <p>Discover opportunities and organize your job search in one place.</p>
            <button onClick={() => navigate("Discover Jobs")}>
              Explore jobs <ArrowUpRight size={15} />
            </button>
          </div>
          <button className="jp-nav-item" onClick={signOut}><Users size={18}/><span>Sign out</span></button><div className="jp-sidebar-footer">POWERED BY SR CYBERLAB</div>
        </div>
      </aside>

      <main className="jp-main">
        <header className="jp-topbar">
          <div className="jp-top-left">
            <button className="jp-menu-button" onClick={() => setMobileMenu(true)}>
              <Menu size={21} />
            </button>
            <div>
              <div className="jp-breadcrumb">Workspace <span>/</span> {page}</div>
              <h1>{page}</h1>
            </div>
          </div>
          <div className="jp-top-actions">
            {profileOptions.length > 0 && <select aria-label="Active career profile" title="Jobs are matched against this profile" value={activeProfileId} onChange={event => setActiveProfileId(Number(event.target.value))} style={{ maxWidth: 190, background: "#151a2b", color: "#d9d8ed", border: "1px solid rgba(155,164,210,.2)", borderRadius: 8, padding: "8px 9px", fontSize: 10 }}>
              {profileOptions.map(profile => <option key={profile.id} value={profile.id}>{profile.profile_name}{profile.is_default ? " · Default" : ""}</option>)}
            </select>}
            <div className={`jp-status ${apiOnline ? "online" : "offline"}`}>
              <span /> {apiOnline ? "Live service connected" : "Service offline"}
            </div>
            <button className="jp-icon-button" title="Notifications">
              <Bell size={19} /><i />
            </button>
            <div className="jp-top-avatar">{user.full_name.split(/\\s+/).map((part) => part[0]).slice(0, 2).join("").toUpperCase()}</div>
          </div>
        </header>

        <div className="jp-content">
          {page === "Overview" && (
            <>
              <section className="jp-welcome">
                <div>
                  <div className="jp-eyebrow"><Sparkles size={14} /> YOUR CAREER COMMAND CENTER</div>
                  <h2>Make your next career move<br /><span>count.</span></h2>
                  <p>Discover opportunities, track applications and build your career with SR JobPilot.</p>
                  <div className="jp-welcome-buttons">
                    <button className="jp-primary-button" onClick={() => navigate("Discover Jobs")}>
                      Find opportunities <ArrowUpRight size={17} />
                    </button>
                    <button className="jp-secondary-button" onClick={() => navigate("Resume Studio")}>
                      <FileText size={16} /> Resume Studio
                    </button>
                  </div>
                </div>
                <div className="jp-welcome-art">
                  <div className="jp-orbit orbit-one" />
                  <div className="jp-orbit orbit-two" />
                  <div className="jp-art-center"><Target size={54} /></div>
                  <div className="jp-float-card float-top"><ShieldCheck size={17} /> Career focused</div>
                  <div className="jp-float-card float-bottom"><Zap size={17} /> Smart discovery</div>
                </div>
              </section>

              <div className="jp-section-heading">
                <div><h3>Your job search at a glance</h3><p>Live overview of your workspace</p></div>
                <button className="jp-text-button" onClick={() => navigate("Discover Jobs")}>View jobs <ArrowUpRight size={15} /></button>
              </div>

              <div className="jp-stats-grid">
                <Metric icon={<Globe2 />} label="Jobs discovered" value={String(jobs.length)} note="Live listings from provider" color="purple" />
                <Metric icon={<Bookmark />} label="Saved jobs" value={String(saved.length)} note="Your shortlisted roles" color="blue" />
                <Metric icon={<Send />} label="Tracked applications" value={String(applied.length)} note="Marked by you" color="orange" />
                <Metric icon={<Activity />} label="Backend status" value={apiOnline ? "Online" : "Offline"} note={apiOnline ? "API connected" : "Connection needed"} color="green" />
              </div>

              <DailyReport />

              <div className="jp-dashboard-grid">
                <section className="jp-panel jp-recent-panel">
                  <div className="jp-panel-heading">
                    <div><h3>Latest opportunities</h3><p>Recently discovered external listings</p></div>
                    <button className="jp-text-button" onClick={() => navigate("Discover Jobs")}>See all <ArrowUpRight size={15} /></button>
                  </div>
                  {loading ? <Loading /> : error ? <ErrorState message={error} retry={loadJobs} /> :
                    jobs.slice(0, 4).map((job) => (
                      <JobRow key={job.id} job={job} onSave={toggleSaved} saved={saved.includes(job.id)} />
                    ))}
                </section>

                <section className="jp-panel jp-focus-panel">
                  <div className="jp-panel-heading"><div><h3>Career focus</h3><p>Your opportunity areas</p></div><Target size={20} /></div>
                  <div className="jp-focus-card purple-focus">
                    <div className="jp-focus-icon"><ShieldCheck size={21} /></div>
                    <div><strong>Cybersecurity</strong><span>Security, SOC and network roles</span></div>
                    <button onClick={() => { setCategory("cybersecurity"); navigate("Discover Jobs"); }}>Explore <ArrowUpRight size={15} /></button>
                  </div>
                  <div className="jp-focus-card blue-focus">
                    <div className="jp-focus-icon"><Code2 size={21} /></div>
                    <div><strong>Software Development</strong><span>Python, backend and web roles</span></div>
                    <button onClick={() => { setCategory("software"); navigate("Discover Jobs"); }}>Explore <ArrowUpRight size={15} /></button>
                  </div>
                  <div className="jp-tip">
                    <Sparkles size={18} />
                    <div><strong>Job search tip</strong><p>Review each job's location, eligibility and requirements before applying.</p></div>
                  </div>
                </section>
              </div>
              <div className="jp-provider-note"><Globe2 size={15} /> Live listings are provided by external job boards. Availability and eligibility may change.</div>
            </>
          )}

          {page === "Discover Jobs" && (
            <>
              <section className="jp-page-intro">
                <div><div className="jp-eyebrow"><Search size={14} /> OPPORTUNITY DISCOVERY</div><h2>Find your next <span>opportunity.</span></h2><p>Search real listings from the connected external job feed.</p></div>
                <button className="jp-secondary-button" onClick={() => { setRefreshing(true); loadJobs(); }} disabled={loading}><RefreshCw size={16} /> Refresh listings</button>
              </section>

              <div className="jp-search-panel">
                <div className="jp-search-box"><Search size={19} /><input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search job title, company, skill or location..." /><kbd>SEARCH</kbd></div>
                <div className="jp-filter-row">
                  <div className="jp-category-tabs">
                    {[
                      { label: "All opportunities", value: "all" },
                      { label: "Cybersecurity", value: "cybersecurity" },
                      { label: "Software", value: "software" },
                    ].map((item) => <button key={item.value} className={category === item.value ? "selected" : ""} onClick={() => setCategory(item.value)}>{item.label}</button>)}
                  </div>
                  <button className={`jp-filter-button ${remoteOnly ? "selected" : ""}`} onClick={() => setRemoteOnly(!remoteOnly)}><Filter size={15} /> Remote only</button>
                </div>
              </div>

              <div className="jp-results-heading">
                <div><h3>{loading ? "Searching opportunities..." : `${filteredJobs.length} opportunities found`}</h3><p>External listings · Source details shown on each job</p></div>
                <span className="jp-live-label"><i /> LIVE DATA</span>
              </div>

              {loading ? <Loading /> : error ? <ErrorState message={error} retry={loadJobs} /> :
                filteredJobs.length === 0 ? <EmptyState icon={<Search size={27} />} title="No matching jobs found" text="Try another keyword or clear your filters." action={<button className="jp-primary-button" onClick={() => { setSearch(""); setCategory("all"); setRemoteOnly(false); }}>Clear filters</button>} /> :
                  <div className="jp-job-grid">{filteredJobs.map((job) => <JobCard key={job.id} job={job} saved={saved.includes(job.id)} applied={applied.includes(job.id)} onSave={toggleSaved} onApply={markApplied} />)}</div>}

              <div className="jp-provider-note"><Globe2 size={15} /> This provider's feed primarily covers Germany, Europe and remote roles. It is not an India-focused job feed.</div>
            </>
          )}

          {page === "Saved Jobs" && (
            <SimpleJobPage title="Your shortlisted opportunities" subtitle="Jobs you have saved for later." jobs={savedJobs} saved={saved} applied={applied} onSave={toggleSaved} onApply={markApplied} emptyTitle="No saved jobs yet" emptyText="Save interesting opportunities from Discover Jobs to build your shortlist." />
          )}

          {page === "Applications" && <ApplicationTracker />}

          {page === "Follow-ups" && <FollowUps />}

          {page === "Email Automation" && <EmailAutomation />}

          {page === "My Profile" && <ProfileManager />}

          {page === "Resume Studio" && (
            <ResumeStudio />
          )}

          {page === "Interview Coach" && <CareerTools mode="interview" />}

          {page === "Career Insights" && <CareerTools mode="career" />}

          {page === "Admin" && user.role === "admin" && <AdminPanel />}

          {page === "Settings" && (
            <>
            <CloudAgentSettings />
            <section className="jp-panel jp-settings-panel">
              <div className="jp-panel-heading"><div><h3>Workspace settings</h3><p>SR JobPilot connection and profile details</p></div><Settings size={20} /></div>
              <div className="jp-setting-row"><div><strong>Profile</strong><span>{user.full_name} · {user.email}</span></div><span className="jp-setting-tag">Job seeker</span></div>
              <div className="jp-setting-row"><div><strong>Backend API</strong><span>{API}</span></div><span className={`jp-setting-tag ${apiOnline ? "good" : "bad"}`}>{apiOnline ? "Connected" : "Offline"}</span></div>
              <div className="jp-setting-row"><div><strong>Job data providers</strong><span>Arbeitnow, Remotive and RemoteOK public feeds</span></div><span className="jp-setting-tag">Multi-source</span></div>
              <div className="jp-setting-row"><div><strong>Saved opportunities</strong><span>{saved.length} saved to your account and synced across sessions</span></div></div>
              <div className="jp-setting-row"><div><strong>Tracked applications</strong><span>{applied.length} currently matched in this job feed</span></div></div>
              <button className="jp-primary-button" onClick={() => { setRefreshing(true); loadJobs(); }}><RefreshCw size={16} /> Test and refresh connection</button>
            </section>
            </>
          )}
        </div>
        <footer className="jp-footer"><span>© 2026 SR JobPilot</span><span>Built by SR CyberLab <span className="jp-footer-dot">●</span> Your career workspace</span></footer>
      </main>
    </div>
  );
}

function Metric({ icon, label, value, note, color }: { icon: React.ReactNode; label: string; value: string; note: string; color: string }) {
  return (
    <div className="jp-metric">
      <div className={`jp-metric-icon ${color}`}>{icon}</div>
      <div className="jp-metric-label">{label}</div>
      <div className="jp-metric-value">{value}</div>
      <div className="jp-metric-note">{note}</div>
    </div>
  );
}

function JobRow({ job, onSave, saved }: { job: Job; onSave: (id: string) => void; saved: boolean }) {
  return (
    <div className="jp-job-row">
      <div className="jp-company-logo">{getInitials(job.company)}</div>
      <div className="jp-job-row-info"><strong>{job.title}</strong><span>{job.company} · {job.location}</span></div>
      <button className={`jp-save-small ${saved ? "is-saved" : ""}`} onClick={() => onSave(job.id)} title="Save job"><Bookmark size={17} fill={saved ? "currentColor" : "none"} /></button>
      <a className="jp-row-open" href={job.url} target="_blank" rel="noreferrer" aria-label="View job"><ArrowUpRight size={17} /></a>
    </div>
  );
}

function JobCard({ job, saved, applied, onSave, onApply }: { job: Job; saved: boolean; applied: boolean; onSave: (id: string) => void; onApply: (id: string) => void }) {
  return (
    <article className="jp-job-card">
      <div className="jp-job-card-top">
        <div className="jp-company-logo large">{getInitials(job.company)}</div>
        <div className="jp-job-card-company"><strong>{job.company}</strong><span>{job.source}</span></div>
        <button className={`jp-save-small ${saved ? "is-saved" : ""}`} onClick={() => onSave(job.id)} title={saved ? "Remove saved job" : "Save job"}><Bookmark size={18} fill={saved ? "currentColor" : "none"} /></button>
      </div>
      <h3>{job.title}</h3>
      <div className="jp-job-meta"><span><MapPin size={14} />{job.location}</span><span><Clock3 size={14} />{timeAgo(job.posted_at)}</span></div>
      <div className="jp-job-tags">
        {job.agent_discovered && <span className="remote-tag">Cloud agent found</span>}
        {(job.tags || []).slice(0, 4).map((tag) => <span key={tag}>{tag}</span>)}
        {job.remote && <span className="remote-tag">Remote</span>}
      </div>
      <p className="jp-job-description">{cleanText(job.description).slice(0, 190)}{job.description.length > 190 ? "..." : ""}</p>
      <div className="jp-job-card-bottom">
        <span className="jp-job-type">{job.job_types?.join(", ") || "Opportunity"}</span>
        <span className="jp-match-label">{job.match_score > 0 ? `${job.match_score}% profile fit` : "Review requirements"}</span>
      </div>
      {job.freshness && <div style={{ color: job.age_days !== null && job.age_days !== undefined && job.age_days > 60 ? "#e9b978" : "#8fd6b1", fontSize: 9, marginTop: 7 }}>Listing freshness: {job.freshness}{job.age_days !== null && job.age_days !== undefined ? " · " + job.age_days + " days old" : ""}</div>}
      {job.experience_fit && <div style={{ color: "#9da7c1", fontSize: 9, marginTop: 5 }}>{job.experience_fit}</div>}
      {job.match_reasons && job.match_reasons.length > 0 && <div style={{ color: "#8f99b5", fontSize: 9, marginTop: 5 }}>{job.match_reasons.slice(0, 2).join(" · ")}</div>}
      <div className="jp-job-actions">
        <a href={job.url} target="_blank" rel="noopener noreferrer" className="jp-apply-button">View job <ExternalLink size={15} /></a>
        <button className={`jp-track-button ${applied ? "tracked" : ""}`} onClick={() => onApply(job.id)} disabled={applied}>
          {applied ? <><Check size={15} /> Tracked</> : <><CircleCheck size={15} /> Track application</>}
        </button>
      </div>
    </article>
  );
}

function SimpleJobPage({ title, subtitle, jobs, saved, applied, onSave, onApply, emptyTitle, emptyText }: {
  title: string; subtitle: string; jobs: Job[]; saved: string[]; applied: string[];
  onSave: (id: string) => void; onApply: (id: string) => void;
  emptyTitle: string; emptyText: string;
}) {
  return (
    <>
      <div className="jp-page-intro"><div><div className="jp-eyebrow"><Briefcase size={14} /> YOUR WORKSPACE</div><h2>{title}</h2><p>{subtitle}</p></div><span className="jp-count-pill">{jobs.length} jobs</span></div>
      {jobs.length === 0 ? <EmptyState icon={<BriefcaseBusiness size={28} />} title={emptyTitle} text={emptyText} /> :
        <div className="jp-job-grid">{jobs.map((job) => <JobCard key={job.id} job={job} saved={saved.includes(job.id)} applied={applied.includes(job.id)} onSave={onSave} onApply={onApply} />)}</div>}
    </>
  );
}

function Loading() {
  return <div className="jp-loading"><div className="jp-spinner" /><strong>Discovering opportunities...</strong><span>Connecting to the live job feed</span></div>;
}

function ErrorState({ message, retry }: { message: string; retry: () => void }) {
  return <div className="jp-empty"><div className="jp-empty-icon"><Globe2 size={25} /></div><h3>Job feed unavailable</h3><p>{message}</p><button className="jp-primary-button" onClick={retry}><RefreshCw size={16} /> Try again</button></div>;
}

function EmptyState({ icon, title, text, action }: { icon: React.ReactNode; title: string; text: string; action?: React.ReactNode }) {
  return <div className="jp-empty"><div className="jp-empty-icon">{icon}</div><h3>{title}</h3><p>{text}</p>{action}</div>;
}

const styles = `
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Space+Grotesk:wght@400;500;600;700&display=swap');
.jp-app{--bg:#090b16;--panel:#111526;--panel2:#151a2e;--line:rgba(155,164,210,.12);--muted:#8991ac;--text:#f1f2fc;--purple:#9274ff;--purple2:#6d52dc;min-height:100vh;background:var(--bg);color:var(--text);font-family:'DM Sans',sans-serif;display:flex;font-size:14px}
.jp-app *{box-sizing:border-box}.jp-app button,.jp-app input{font:inherit}.jp-sidebar{width:258px;position:fixed;inset:0 auto 0 0;background:#0c1020;border-right:1px solid var(--line);padding:25px 17px 16px;display:flex;flex-direction:column;z-index:30}.jp-brand{display:flex;align-items:center;gap:11px;padding:0 5px 25px}.jp-brand-icon{width:40px;height:40px;border-radius:13px;background:linear-gradient(140deg,#9c7aff,#6549d4);display:grid;place-items:center;color:white;box-shadow:0 7px 25px #7755e744}.jp-brand-name{font:700 19px 'Space Grotesk';letter-spacing:-.5px}.jp-brand-sub{font-size:8px;letter-spacing:1.1px;color:#8f91b0;margin-top:3px}.jp-close-menu{display:none;margin-left:auto;background:none;border:0;color:white}.jp-profile-mini{display:flex;align-items:center;gap:10px;padding:13px 10px;background:#151a2c;border:1px solid var(--line);border-radius:12px;margin-bottom:29px}.jp-avatar,.jp-top-avatar{display:grid;place-items:center;background:linear-gradient(145deg,#8e71fa,#5142a9);border-radius:10px;width:36px;height:36px;font-weight:800;color:white}.jp-profile-text{display:flex;flex-direction:column;gap:4px;min-width:0}.jp-profile-text strong{font-size:11px}.jp-profile-text span{font-size:10px;color:var(--muted)}.jp-online-dot{margin-left:auto;width:7px;height:7px;border-radius:50%;background:#44d6a0;box-shadow:0 0 10px #44d6a0}.jp-nav{flex:1;overflow:auto}.jp-nav-group{margin-bottom:27px}.jp-nav-label{font-size:9px;letter-spacing:1.4px;color:#666f8d;font-weight:700;padding:0 11px 10px}.jp-nav-item{display:flex;align-items:center;gap:12px;width:100%;padding:11px 12px;background:none;border:0;border-radius:9px;color:#929ab5;text-align:left;margin:3px 0;cursor:pointer;font-size:12px;transition:.2s}.jp-nav-item:hover{background:#191e34;color:white}.jp-nav-item.active{background:linear-gradient(100deg,#30265b,#211e3d);color:#c5b5ff;box-shadow:inset 2px 0 #9b7aff}.jp-nav-item.active svg{color:#a58cff}.jp-nav-count{margin-left:auto;background:#7055d7;color:white;padding:2px 7px;border-radius:20px;font-size:10px}.jp-sidebar-bottom{margin-top:auto}.jp-upgrade{padding:15px 13px;background:linear-gradient(145deg,#1d1b3c,#17192c);border:1px solid #59479a55;border-radius:12px;margin:10px 0 18px}.jp-upgrade-icon{color:#b39bff;margin-bottom:9px}.jp-upgrade strong{font-size:12px}.jp-upgrade p{font-size:10px;line-height:1.6;color:#a2a3bd;margin:6px 0 12px}.jp-upgrade button{display:flex;align-items:center;gap:7px;background:none;border:0;color:#b9a8ff;font-size:11px;font-weight:700;cursor:pointer}.jp-sidebar-footer{text-align:center;color:#5f6782;font-size:8px;letter-spacing:1.2px}.jp-main{margin-left:258px;width:calc(100% - 258px);min-width:0;min-height:100vh;display:flex;flex-direction:column}.jp-topbar{height:83px;border-bottom:1px solid var(--line);display:flex;align-items:center;justify-content:space-between;padding:0 37px;background:#0b0e1b;position:sticky;top:0;z-index:15}.jp-top-left{display:flex;align-items:center;gap:12px}.jp-breadcrumb{font-size:10px;color:#8189a4;margin-bottom:4px}.jp-breadcrumb span{padding:0 6px;color:#555d76}.jp-topbar h1{font:600 19px 'Space Grotesk';margin:0}.jp-top-actions{display:flex;align-items:center;gap:19px}.jp-status{font-size:10px;color:#a1abc0;display:flex;align-items:center;gap:7px}.jp-status span,.jp-live-label i{width:7px;height:7px;background:#41d7a1;border-radius:50%;box-shadow:0 0 9px #41d7a177}.jp-status.offline span{background:#e7a34f;box-shadow:none}.jp-icon-button{position:relative;width:36px;height:36px;border:1px solid var(--line);border-radius:10px;background:#151a2b;color:#aab1ca;display:grid;place-items:center}.jp-icon-button i{position:absolute;right:7px;top:6px;width:5px;height:5px;border-radius:50%;background:#a88cff}.jp-top-avatar{width:34px;height:34px;border-radius:50%;font-size:11px}.jp-menu-button{display:none;background:none;border:0;color:white}.jp-content{width:100%;max-width:1550px;margin:0 auto;padding:31px 37px 40px;flex:1}.jp-welcome{min-height:258px;border:1px solid #6652a544;border-radius:17px;background:radial-gradient(ellipse at 80% 50%,#483a824d,transparent 38%),linear-gradient(115deg,#1a1b35,#15182c 62%,#242044);padding:32px 37px;display:flex;align-items:center;justify-content:space-between;overflow:hidden;position:relative}.jp-eyebrow{display:flex;align-items:center;gap:7px;color:#b3a0ff;font-size:9px;font-weight:800;letter-spacing:1.5px;margin-bottom:13px}.jp-welcome h2,.jp-page-intro h2,.jp-tool-hero h2{font:700 34px/1.17 'Space Grotesk';letter-spacing:-1.2px;margin:0}.jp-welcome h2 span,.jp-page-intro h2 span{color:#a88dff}.jp-welcome p,.jp-page-intro p{color:#a1a7c0;font-size:12px;line-height:1.7;margin:11px 0 19px;max-width:470px}.jp-welcome-buttons{display:flex;gap:10px;flex-wrap:wrap}.jp-primary-button,.jp-secondary-button{display:inline-flex;align-items:center;justify-content:center;gap:9px;border-radius:9px;padding:11px 15px;font-weight:700;font-size:11px;cursor:pointer;transition:.2s}.jp-primary-button{border:1px solid #9b82ff;background:linear-gradient(120deg,#9878ff,#7254db);color:white;box-shadow:0 5px 18px #8061e933}.jp-primary-button:hover{transform:translateY(-2px);filter:brightness(1.1)}.jp-secondary-button{background:#ffffff08;border:1px solid #ffffff24;color:#d9d8ed}.jp-secondary-button:hover{background:#ffffff13}.jp-secondary-button:disabled{opacity:.5;cursor:wait}.jp-welcome-art{width:290px;height:220px;position:relative;display:grid;place-items:center;flex-shrink:0}.jp-orbit{position:absolute;border:1px solid #aa92ff35;border-radius:50%;transform:rotate(-25deg)}.orbit-one{width:225px;height:130px}.orbit-two{width:180px;height:205px;transform:rotate(40deg)}.jp-art-center{width:105px;height:105px;display:grid;place-items:center;color:#d0c2ff;background:radial-gradient(circle,#8e71ff55,#5743a522 70%);border:1px solid #a48aff66;border-radius:30px;box-shadow:0 0 55px #9a78ff33}.jp-float-card{position:absolute;display:flex;align-items:center;gap:7px;background:#22243d;border:1px solid #9c8ad044;padding:9px 12px;border-radius:9px;color:#d7ceff;font-size:10px;box-shadow:0 8px 25px #0004}.float-top{top:22px;right:0}.float-bottom{bottom:24px;left:0}.jp-section-heading,.jp-panel-heading,.jp-results-heading{display:flex;align-items:center;justify-content:space-between}.jp-section-heading{margin:31px 0 15px}.jp-section-heading h3,.jp-panel-heading h3,.jp-results-heading h3{font:600 15px 'Space Grotesk';margin:0}.jp-section-heading p,.jp-panel-heading p,.jp-results-heading p{color:var(--muted);font-size:10px;margin:5px 0 0}.jp-text-button{display:flex;align-items:center;gap:5px;background:none;border:0;color:#ad97ff;font-size:10px;font-weight:700;cursor:pointer}.jp-stats-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:13px}.jp-metric{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:17px 17px 15px;min-width:0}.jp-metric-icon{width:34px;height:34px;border-radius:9px;display:grid;place-items:center;margin-bottom:13px}.jp-metric-icon svg{width:17px}.jp-metric-icon.purple{background:#8b6aff20;color:#ad96ff}.jp-metric-icon.blue{background:#4b9bff20;color:#71b6ff}.jp-metric-icon.orange{background:#ffad6320;color:#ffb77c}.jp-metric-icon.green{background:#42d6a020;color:#54d7a6}.jp-metric-label{font-size:10px;color:#a0a8c1}.jp-metric-value{font:700 26px 'Space Grotesk';margin:7px 0 3px}.jp-metric-note{font-size:9px;color:#747d9b}.jp-dashboard-grid{display:grid;grid-template-columns:minmax(0,1.55fr) minmax(270px,1fr);gap:14px;margin-top:17px}.jp-panel{background:var(--panel);border:1px solid var(--line);border-radius:13px;padding:19px;min-width:0}.jp-panel-heading{margin-bottom:17px}.jp-panel-heading>svg{color:#a18aff}.jp-job-row{display:flex;align-items:center;gap:11px;padding:12px 0;border-top:1px solid var(--line);min-width:0}.jp-company-logo{width:37px;height:37px;flex-shrink:0;border-radius:10px;background:linear-gradient(145deg,#34395c,#242942);display:grid;place-items:center;color:#c3b4ff;font:700 11px 'Space Grotesk';border:1px solid #8c81c52a}.jp-company-logo.large{width:43px;height:43px;font-size:12px}.jp-job-row-info{display:flex;flex-direction:column;gap:5px;flex:1;min-width:0}.jp-job-row-info strong{font-size:11px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.jp-job-row-info span{font-size:9px;color:var(--muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.jp-save-small,.jp-row-open{width:31px;height:31px;border:1px solid var(--line);border-radius:8px;background:#ffffff05;color:#8f99b5;display:grid;place-items:center;cursor:pointer;flex-shrink:0}.jp-save-small.is-saved{color:#b29aff;background:#8b6aff19;border-color:#9678ff55}.jp-row-open{color:#a997ed;text-decoration:none}.jp-focus-card{display:flex;align-items:center;gap:10px;padding:12px;border:1px solid var(--line);border-radius:10px;margin-bottom:10px}.jp-focus-icon{width:34px;height:34px;display:grid;place-items:center;border-radius:9px;flex-shrink:0}.purple-focus .jp-focus-icon{color:#b49bff;background:#9170ff1e}.blue-focus .jp-focus-icon{color:#79baff;background:#4b9bff1e}.jp-focus-card>div:nth-child(2){display:flex;flex-direction:column;gap:4px;flex:1;min-width:0}.jp-focus-card strong{font-size:10px}.jp-focus-card span{font-size:9px;color:var(--muted)}.jp-focus-card button{display:flex;align-items:center;gap:3px;background:none;border:0;color:#b39aff;font-size:9px;cursor:pointer}.jp-tip{display:flex;gap:10px;padding:12px;background:#9273ff12;border:1px solid #9273ff25;border-radius:9px;margin-top:16px;color:#b5a0ff}.jp-tip strong{font-size:10px}.jp-tip p{font-size:9px;line-height:1.6;color:#9ca3bd;margin:4px 0 0}.jp-provider-note{display:flex;align-items:center;gap:8px;color:#7e87a2;font-size:9px;margin-top:17px}.jp-page-intro{display:flex;align-items:center;justify-content:space-between;margin:2px 0 23px;gap:20px}.jp-page-intro h2{font-size:28px}.jp-page-intro p{margin:8px 0 0}.jp-search-panel{padding:17px;background:var(--panel);border:1px solid var(--line);border-radius:13px}.jp-search-box{height:46px;display:flex;align-items:center;gap:11px;padding:0 13px;background:#0c1020;border:1px solid #303650;border-radius:9px;color:#999fba}.jp-search-box input{background:none;border:0;outline:0;color:white;flex:1;min-width:0;font-size:11px}.jp-search-box input::placeholder{color:#69728d}.jp-search-box kbd{font-size:8px;color:#8189a3;border:1px solid #3b425b;border-radius:4px;padding:4px 6px}.jp-filter-row{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-top:14px;flex-wrap:wrap}.jp-category-tabs{display:flex;gap:5px;flex-wrap:wrap}.jp-category-tabs button,.jp-filter-button{border:1px solid transparent;background:transparent;color:#939bb4;padding:8px 11px;border-radius:7px;font-size:10px;cursor:pointer}.jp-category-tabs button.selected,.jp-filter-button.selected{background:#8f70ff1b;border-color:#8f70ff55;color:#c5b5ff}.jp-filter-button{display:flex;align-items:center;gap:7px;border-color:var(--line)}.jp-results-heading{margin:25px 0 13px}.jp-live-label{display:flex;align-items:center;gap:7px;font-size:9px;color:#62d5a9;letter-spacing:1px;font-weight:800}.jp-job-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:13px}.jp-job-card{padding:17px;background:var(--panel);border:1px solid var(--line);border-radius:12px;min-width:0;transition:.2s}.jp-job-card:hover{border-color:#8d73e75a;transform:translateY(-2px);box-shadow:0 10px 30px #0002}.jp-job-card-top{display:flex;align-items:center;gap:10px}.jp-job-card-company{display:flex;flex-direction:column;gap:4px;flex:1;min-width:0}.jp-job-card-company strong{font-size:10px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.jp-job-card-company span{font-size:9px;color:#818ba7}.jp-job-card h3{font:600 15px 'Space Grotesk';margin:17px 0 10px;line-height:1.4}.jp-job-meta{display:flex;gap:13px;flex-wrap:wrap;color:#929bb5;font-size:9px}.jp-job-meta span{display:flex;align-items:center;gap:5px}.jp-job-tags{display:flex;flex-wrap:wrap;gap:6px;margin:13px 0}.jp-job-tags span{background:#ffffff08;border:1px solid #ffffff0e;padding:5px 8px;border-radius:5px;color:#aab1ca;font-size:9px}.jp-job-tags .remote-tag{color:#6fd8b0;background:#3bd5a010;border-color:#3bd5a025}.jp-job-description{color:#939bb3;font-size:10px;line-height:1.7;min-height:50px;margin:10px 0}.jp-job-card-bottom{display:flex;justify-content:space-between;gap:10px;border-top:1px solid var(--line);padding-top:12px;color:#939bb5;font-size:9px}.jp-match-label{color:#a995fa}.jp-job-actions{display:flex;gap:8px;margin-top:13px}.jp-apply-button,.jp-track-button{height:35px;display:flex;align-items:center;justify-content:center;gap:7px;border-radius:7px;padding:0 12px;font-size:10px;font-weight:700;text-decoration:none;cursor:pointer;flex:1}.jp-apply-button{background:linear-gradient(120deg,#9070f5,#7154d4);color:white;border:1px solid #a18aff}.jp-track-button{background:#ffffff08;border:1px solid var(--line);color:#b5bdd3}.jp-track-button.tracked{color:#69d9ac;border-color:#4bcb9a44;background:#4bcb9a10}.jp-track-button:disabled{cursor:default}.jp-count-pill,.jp-setting-tag{padding:7px 11px;border-radius:20px;background:#9173ff18;color:#c0adff;font-size:10px}.jp-empty,.jp-loading{min-height:220px;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;background:var(--panel);border:1px solid var(--line);border-radius:13px;padding:25px}.jp-empty-icon{width:54px;height:54px;border-radius:16px;background:#9273ff19;color:#b7a2ff;display:grid;place-items:center;margin-bottom:13px}.jp-empty h3{font:600 16px 'Space Grotesk';margin:0 0 7px}.jp-empty p{max-width:410px;color:var(--muted);font-size:11px;line-height:1.7;margin:0 0 16px}.jp-loading{gap:9px;color:#c0b1ff}.jp-loading strong{font-size:12px}.jp-loading span{font-size:10px;color:var(--muted)}.jp-spinner{width:27px;height:27px;border:2px solid #66558b;border-top-color:#b49bff;border-radius:50%;animation:jp-spin .8s linear infinite}@keyframes jp-spin{to{transform:rotate(360deg)}}.jp-tool-hero{max-width:760px;margin:25px auto;text-align:center;padding:36px 30px;background:radial-gradient(ellipse at top,#4c3b7c38,transparent 55%),var(--panel);border:1px solid var(--line);border-radius:16px}.jp-tool-icon{width:60px;height:60px;border-radius:17px;background:#9273ff20;color:#b8a4ff;display:grid;place-items:center;margin:0 auto 20px}.jp-tool-hero .jp-eyebrow{justify-content:center}.jp-tool-hero h2{font-size:29px}.jp-tool-hero>p{color:var(--muted);font-size:12px;line-height:1.7;max-width:500px;margin:12px auto 25px}.jp-feature-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;text-align:left}.jp-feature{display:flex;gap:9px;align-items:center;background:#ffffff06;border:1px solid var(--line);padding:12px;border-radius:9px;font-size:10px;color:#b8bfd4}.jp-feature svg{color:#9c83ff;flex-shrink:0}.jp-tool-notice{display:flex;align-items:center;justify-content:center;gap:8px;margin-top:22px;color:#b4a0ff;font-size:10px}.jp-settings-panel{max-width:850px}.jp-setting-row{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:17px 0;border-top:1px solid var(--line)}.jp-setting-row>div{display:flex;flex-direction:column;gap:5px}.jp-setting-row strong{font-size:11px}.jp-setting-row span{font-size:10px;color:var(--muted)}.jp-setting-tag.good{color:#61d6a9;background:#4bcb9a13}.jp-setting-tag.bad{color:#f1b36b;background:#f1b36b13}.jp-footer{border-top:1px solid var(--line);padding:17px 37px;display:flex;justify-content:space-between;color:#69728d;font-size:9px}.jp-footer-dot{color:#a58aff;font-size:7px;padding:0 5px}.jp-mobile-overlay{display:none}
@media(max-width:1100px){.jp-content{padding:25px 23px}.jp-topbar{padding:0 23px}.jp-stats-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.jp-welcome-art{width:220px}.jp-dashboard-grid{grid-template-columns:minmax(0,1.3fr) minmax(250px,1fr)}}
@media(max-width:800px){.jp-sidebar{transform:translateX(-100%);transition:transform .25s;width:270px}.jp-sidebar.jp-sidebar-open{transform:translateX(0)}.jp-close-menu{display:block}.jp-mobile-overlay{display:block;position:fixed;inset:0;background:#0009;border:0;z-index:25}.jp-main{margin-left:0;width:100%}.jp-menu-button{display:grid;place-items:center}.jp-topbar{height:72px;padding:0 17px}.jp-content{padding:22px 17px}.jp-welcome{padding:25px}.jp-welcome-art{width:170px;transform:scale(.85)}.jp-dashboard-grid{grid-template-columns:1fr}.jp-footer{padding:16px 18px}}
@media(max-width:560px){.jp-status{font-size:0}.jp-status span{width:8px;height:8px}.jp-top-actions{gap:10px}.jp-welcome{min-height:0;padding:23px 20px}.jp-welcome h2{font-size:27px}.jp-welcome-art{display:none}.jp-stats-grid{gap:9px}.jp-metric{padding:13px}.jp-metric-value{font-size:22px}.jp-dashboard-grid{margin-top:12px}.jp-panel{padding:14px}.jp-job-grid{grid-template-columns:1fr}.jp-page-intro{align-items:flex-start;flex-direction:column}.jp-page-intro h2{font-size:24px}.jp-search-panel{padding:12px}.jp-search-box kbd{display:none}.jp-filter-row{align-items:flex-start}.jp-category-tabs{width:100%}.jp-category-tabs button{padding:8px 7px;font-size:9px}.jp-filter-button{font-size:9px}.jp-feature-grid{grid-template-columns:1fr}.jp-footer{gap:8px;flex-wrap:wrap}.jp-welcome-buttons{gap:8px}.jp-primary-button,.jp-secondary-button{padding:10px 11px;font-size:10px}}
`;
export default function App() { return <AuthGate><Dashboard /></AuthGate>; }
