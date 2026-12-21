import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

const API = (import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8001").replace(/\/$/, "");
const REQUEST_TIMEOUT_MS = 15000;

type User = { id: number; full_name: string; email: string };
type AuthValue = { token: string; user: User; signOut: () => void };
const AuthContext = createContext<AuthValue | null>(null);

async function requestWithTimeout(url: string, options: RequestInit = {}) {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
  try {
    return await fetch(url, { ...options, signal: controller.signal });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new Error("The server did not respond within 15 seconds. Check that the backend is running on http://127.0.0.1:8001 and try again.");
    }
    throw new Error("Cannot reach the SR JobPilot API. Check the backend server and API URL.");
  } finally {
    window.clearTimeout(timeout);
  }
}

async function readResponse(response: Response) {
  const raw = await response.text();
  let data: any = {};
  try { data = raw ? JSON.parse(raw) : {}; } catch { data = {}; }
  if (!response.ok) {
    const detail = typeof data.detail === "string" ? data.detail : `Request failed (HTTP ${response.status}).`;
    throw new Error(detail);
  }
  return data;
}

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
      if (!token) {
        if (active) { setUser(null); setLoading(false); }
        return;
      }
      try {
        const response = await requestWithTimeout(API + "/api/auth/me", {
          headers: { Authorization: "Bearer " + token },
        });
        const data = await readResponse(response);
        if (active) setUser(data);
      } catch (err) {
        localStorage.removeItem("srjp_access_token");
        if (active) {
          setToken("");
          setUser(null);
          setError(err instanceof Error ? err.message : "Your session could not be verified. Please sign in again.");
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    void loadUser();
    return () => { active = false; };
  }, [token]);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      const endpoint = mode === "login" ? "login" : "register";
      const body = mode === "login" ? { email: email.trim(), password } : { full_name: name.trim(), email: email.trim(), password };
      const response = await requestWithTimeout(API + "/api/auth/" + endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const data = await readResponse(response);
      if (!data.access_token || !data.user) {
        throw new Error("The server returned an incomplete login response. Please check the backend logs.");
      }
      localStorage.setItem("srjp_access_token", data.access_token);
      setUser(data.user);
      setToken(data.access_token);
      setPassword("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  function signOut() {
    localStorage.removeItem("srjp_access_token");
    setToken("");
    setUser(null);
    setError("");
  }

  if (loading) return <div className="auth-shell"><div className="auth-card">Loading secure workspace…</div><style>{css}</style></div>;
  if (!token || !user) return <div className="auth-shell"><form className="auth-card" onSubmit={submit}>
    <div className="auth-mark">✦</div><small>SR CYBERLAB PRESENTS</small><h1>SR JobPilot</h1><p>Find relevant jobs. Build your next opportunity.</p>
    {mode === "register" && <label>Full name<input required minLength={2} value={name} onChange={e => setName(e.target.value)} placeholder="Your full name"/></label>}
    <label>Email address<input required type="email" value={email} onChange={e => setEmail(e.target.value)} placeholder="you@example.com"/></label>
    <label>Password<input required minLength={8} type="password" value={password} onChange={e => setPassword(e.target.value)} placeholder="At least 8 characters"/></label>
    {error && <div className="auth-error" role="alert">{error}</div>}<button disabled={busy}>{busy ? "Please wait…" : mode === "login" ? "Sign in" : "Create free account"}</button>
    <a href="#" onClick={e => { e.preventDefault(); setMode(mode === "login" ? "register" : "login"); setError(""); }}>{mode === "login" ? "New here? Create a free account" : "Already registered? Sign in"}</a>
    <footer>Free to use · Your account and career data are private.</footer>
  </form><style>{css}</style></div>;

  return <AuthContext.Provider value={{ token, user, signOut }}>{children}</AuthContext.Provider>;
}

const css = `.auth-shell{min-height:100vh;display:grid;place-items:center;padding:22px;background:radial-gradient(ellipse at 50% 0%,#49377c66,transparent 55%),#090b16;color:#f1f2fc;font-family:Arial,sans-serif}.auth-card{width:min(100%,430px);display:grid;gap:15px;padding:34px;background:#111526;border:1px solid #ffffff1c;border-radius:18px;box-shadow:0 25px 90px #0007}.auth-mark{width:48px;height:48px;border-radius:14px;display:grid;place-items:center;background:linear-gradient(140deg,#9c7aff,#6549d4);font-size:25px}.auth-card small{font-size:9px;letter-spacing:1.5px;color:#b3a0ff;font-weight:800}.auth-card h1{font-size:29px;margin:0}.auth-card p{color:#9da5c0;font-size:12px;margin:-8px 0 5px}.auth-card label{display:grid;gap:7px;color:#aeb6cf;font-size:11px}.auth-card input{height:43px;border:1px solid #303650;border-radius:8px;padding:0 12px;background:#0c1020;color:white;outline:none}.auth-card button{height:43px;border:1px solid #9b82ff;border-radius:9px;background:linear-gradient(120deg,#9878ff,#7254db);color:white;font-weight:700;cursor:pointer}.auth-card button:disabled{opacity:.65;cursor:wait}.auth-card a{color:#b9a8ff;text-align:center;font-size:11px;text-decoration:none}.auth-card footer{color:#79829e;text-align:center;font-size:9px;line-height:1.6}.auth-error{padding:10px;border-radius:8px;background:#e27b7b18;color:#f0a2a2;font-size:11px;line-height:1.5}`;
