"use client";

import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";
import { Disclaimer } from "@/components/Disclaimer";
import { ErrorNote, Logo } from "@/components/Shell";
import { api, getUser, saveSession, type SessionUser } from "@/lib/api";

interface LoginResponse {
  access_token: string;
  user: SessionUser;
}

const DEMO_ACCOUNTS = [
  { label: "Member", email: "member@demo.fitguide.app" },
  { label: "Trainer", email: "trainer@demo.fitguide.app" },
];

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const user = getUser();
    if (user) router.replace(user.role === "member" ? "/member" : "/trainer");
  }, [router]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const data = await api<LoginResponse>("/api/auth/login", { method: "POST", json: { email, password } });
      saveSession(data.access_token, data.user);
      router.replace(data.user.role === "member" ? "/member" : "/trainer");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign in failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center px-4 py-10">
      <div className="w-full max-w-md space-y-6">
        <div className="flex flex-col items-center gap-3 text-center">
          <Logo />
          <p className="text-sm text-accent-soft/80">Train smarter with plans your trainer approves.</p>
        </div>

        <form onSubmit={submit} className="card space-y-4" aria-label="Sign in">
          <div>
            <label className="label" htmlFor="email">Email</label>
            <input id="email" type="email" autoComplete="email" required className="input" value={email} onChange={(e) => setEmail(e.target.value)} />
          </div>
          <div>
            <label className="label" htmlFor="password">Password</label>
            <input id="password" type="password" autoComplete="current-password" required className="input" value={password} onChange={(e) => setPassword(e.target.value)} />
          </div>
          <ErrorNote message={error} />
          <button type="submit" className="btn w-full" disabled={busy}>
            {busy ? "Signing in..." : "Sign in"}
          </button>
        </form>

        <div className="card space-y-3">
          <p className="text-xs font-semibold uppercase tracking-wide text-accent-soft/80">Demo accounts</p>
          <ul className="space-y-2 text-sm">
            {DEMO_ACCOUNTS.map((account) => (
              <li key={account.email}>
                <button type="button" className="w-full rounded-xl border border-line bg-ink px-3 py-2 text-left hover:border-accent/60" onClick={() => { setEmail(account.email); setPassword(""); }}>
                  <span className="font-medium">{account.label}</span>
                  <span className="block text-xs text-slate-400">{account.email}</span>
                </button>
              </li>
            ))}
          </ul>
          <p className="text-xs text-slate-400">The demo password is set by DEMO_PASSWORD in the backend environment. See the README.</p>
        </div>

        <Disclaimer />
      </div>
    </div>
  );
}
