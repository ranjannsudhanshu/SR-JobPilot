import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

const API = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8001";
type User = { id: number; full_name: string; email: string };
type AuthValue = { token: string; user: User; signOut: () => void };
const AuthContext = createContext<AuthValue | null>(null);

export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used inside AuthGate.");
  return value;
}

export default function AuthGate({ children }: { children: ReactNode }) {
  const [token, setToken] = useState(() => localStorage.getItem("srjp_access_token") || "");
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [mode, setMode] = useState<"login" | "register">("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function loadUser() {
      if (!token) { if (active) { setUser(null); setLoading(false); } return; }
      try {
        const response = await fetch(API + "/api/auth/me", { headers: { Authorization: "Bearer " + token } });
        if (!response.ok) throw new Error("Session expired.");
        const data = await response.json();
        if (active) setUser(data);
      } catch {
        localStorage.removeItem("srjp_access_token");
        if (active) { setToken(""); setUser(null); }
      } finally { if (active) setLoading(false); }
    }
    void loadUser();
    return () => { active = false; };
  }, [token]);

  async function submit(event: React.FormEvent) {
    event.preventDefault(); setBusy(true); setError("");
    try {
      const endpoint = mode === "login" ? "login" : "register";
      const body = mode === "login" ? { email, password } : { full_name: name, email, password };
      const response = await fetch(API + "/api/auth/" + endpoint, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not authenticate.");
      localStorage.setItem("srjp_access_token", data.access_token);
      setToken(data.access_token); setUser(data.user);
    } catch (e) { setError(e instanceof Error ? e.message : "Authentication failed."); }
    finally { setBusy(false); }
  }

  function signOut() { localStorage.removeItem("srjp_access_token"); setToken(""); setUser(null); }

  if (loading) return <div className="auth-shell"><div className="auth-card">Loading secure workspace…</div><style>{css}</style></div>;
  if (!token || !user) return <div className="auth-shell"><form className="auth-card" onSubmit={submit}>
    <div className="auth-mark">✦</div><small>SR CYBERLAB PRESENTS</small><h1>SR JobPilot</h1><p>Find relevant jobs. Build your next opportunity.</p>
    {mode === "register" && <label>Full name<input required minLength={2} value={name} onChange={e => setName(e.target.value)} placeholder="Your full name"/></label>}
    <label>Email address<input required type="email" value={email} onChange={e => setEmail(e.target.value)} placeholder="you@example.com"/></label>
    <label>Password<input required minLength={8} type="password" value={password} onChange={e => setPassword(e.target.value)} placeholder="At least 8 characters"/></label>
    {error && <div className="auth-error">{error}</div>}<button disabled={busy}>{busy ? "Please wait…" : mode === "login" ? "Sign in" : "Create free account"}</button>
    <a href="#" onClick={e => { e.preventDefault(); setMode(mode === "login" ? "register" : "login"); setError(""); }}>{mode === "login" ? "New here? Create a free account" : "Already registered? Sign in"}</a>
    <footer>Free to use · Your account and career data are private.</footer>
  </form><style>{css}</style></div>;

  return <AuthContext.Provider value={{ token, user, signOut }}>{children}</AuthContext.Provider>;
}

const css = `.auth-shell{min-height:100vh;display:grid;place-items:center;padding:22px;background:radial-gradient(ellipse at 50% 0%,#49377c66,transparent 55%),#090b16;color:#f1f2fc;font-family:Arial,sans-serif}.auth-card{width:min(100%,430px);display:grid;gap:15px;padding:34px;background:#111526;border:1px solid #ffffff1c;border-radius:18px;box-shadow:0 25px 90px #0007}.auth-mark{width:48px;height:48px;border-radius:14px;display:grid;place-items:center;background:linear-gradient(140deg,#9c7aff,#6549d4);font-size:25px}.auth-card small{font-size:9px;letter-spacing:1.5px;color:#b3a0ff;font-weight:800}.auth-card h1{font-size:29px;margin:0}.auth-card p{color:#9da5c0;font-size:12px;margin:-8px 0 5px}.auth-card label{display:grid;gap:7px;color:#aeb6cf;font-size:11px}.auth-card input{height:43px;border:1px solid #303650;border-radius:8px;padding:0 12px;background:#0c1020;color:white;outline:none}.auth-card button{height:43px;border:1px solid #9b82ff;border-radius:9px;background:linear-gradient(120deg,#9878ff,#7254db);color:white;font-weight:700;cursor:pointer}.auth-card a{color:#b9a8ff;text-align:center;font-size:11px;text-decoration:none}.auth-card footer{color:#79829e;text-align:center;font-size:9px;line-height:1.6}.auth-error{padding:10px;border-radius:8px;background:#e27b7b18;color:#f0a2a2;font-size:11px}`;