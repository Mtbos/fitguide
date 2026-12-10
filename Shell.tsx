"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import type { ReactNode } from "react";
import { clearSession, type SessionUser } from "@/lib/api";

export function Logo() {
  return (
    <div className="flex items-center gap-2">
      <svg width="28" height="28" viewBox="0 0 32 32" aria-hidden="true">
        <rect width="32" height="32" rx="8" fill="#14532d" />
        <path d="M8 21 L13 14 L17 18 L24 9" stroke="#22c55e" strokeWidth="3" fill="none" strokeLinecap="round" strokeLinejoin="round" />
        <circle cx="24" cy="9" r="2.5" fill="#86efac" />
      </svg>
      <span className="text-base font-bold tracking-tight">
        Fit<span className="text-accent">Guide</span>
      </span>
    </div>
  );
}

interface ShellProps {
  user: SessionUser;
  title: string;
  links?: { href: string; label: string }[];
  children: ReactNode;
}

export function Shell({ user, title, links = [], children }: ShellProps) {
  const router = useRouter();
  function signOut() {
    clearSession();
    router.replace("/login");
  }
  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-20 border-b border-line bg-ink/90 backdrop-blur">
        <div className="mx-auto flex max-w-5xl items-center justify-between gap-3 px-4 py-3">
          <Link href={user.role === "member" ? "/member" : "/trainer"} aria-label="FitGuide home">
            <Logo />
          </Link>
          <div className="flex items-center gap-3">
            <div className="hidden text-right sm:block">
              <p className="text-sm font-medium leading-tight">{user.full_name}</p>
              <p className="text-xs text-accent-soft/70">{user.gym_name}</p>
            </div>
            <button type="button" onClick={signOut} className="btn-ghost !py-1.5 text-xs">
              Sign out
            </button>
          </div>
        </div>
        {links.length > 0 && (
          <nav className="mx-auto flex max-w-5xl gap-1 overflow-x-auto px-4 pb-2" aria-label="Main">
            {links.map((link) => (
              <Link
                key={link.href}
                href={link.href}
                className="whitespace-nowrap rounded-lg px-3 py-1.5 text-sm text-accent-soft/80 hover:bg-panelHi hover:text-accent-soft"
              >
                {link.label}
              </Link>
            ))}
          </nav>
        )}
      </header>
      <main className="mx-auto max-w-5xl space-y-5 px-4 py-6">
        <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">{title}</h1>
        {children}
      </main>
    </div>
  );
}

export function Loading({ label = "Loading" }: { label?: string }) {
  return (
    <div className="flex min-h-screen items-center justify-center">
      <div className="flex items-center gap-3 text-sm text-accent-soft/80">
        <span className="h-2 w-2 animate-pulse rounded-full bg-accent" />
        {label}
      </div>
    </div>
  );
}

export function ErrorNote({ message }: { message: string | null }) {
  if (!message) return null;
  return (
    <p role="alert" className="rounded-xl border border-danger/40 bg-danger/10 px-3 py-2 text-sm text-danger">
      {message}
    </p>
  );
}
