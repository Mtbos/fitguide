"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Disclaimer } from "@/components/Disclaimer";
import { ErrorNote } from "@/components/Shell";
import { ProgressRing } from "@/components/ProgressRing";
import { api, type Plan } from "@/lib/api";

interface Summary {
  completed_workouts: number;
  streak_days: number;
  completion_rate_last_28_days: number;
  progress_entries: number;
  planned_days_per_week: number;
}

const STATUS_TEXT: Record<string, string> = {
  pending: "Pending trainer approval",
  approved: "Approved by your trainer",
  rejected: "Not approved, ask for a new plan",
  none: "No plan yet",
};

export default function MemberHome() {
  const [plan, setPlan] = useState<Plan | null>(null);
  const [summary, setSummary] = useState<Summary | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function load() {
    try {
      const [current, stats] = await Promise.all([api<Plan>("/api/member/plans/current"), api<Summary>("/api/member/summary")]);
      setPlan(current);
      setSummary(stats);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load your dashboard");
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function requestPlan() {
    setBusy(true);
    setError(null);
    try {
      await api<Plan>("/api/member/plans/generate", { method: "POST" });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create a plan");
    } finally {
      setBusy(false);
    }
  }

  const status = plan?.status ?? "none";
  const days = plan ? new Set(plan.items.map((i) => i.day)).size : 0;

  return (
    <div className="space-y-5">
      <section className="card relative overflow-hidden">
        <div className="absolute -right-10 -top-10 h-40 w-40 rounded-full bg-accent/10 blur-2xl" aria-hidden="true" />
        <p className="text-sm text-accent-soft/80">Your training</p>
        <h2 className="mt-1 text-xl font-semibold">{plan?.title ?? "Start with a plan"}</h2>
        <span className={`pill mt-3 ${status === "approved" ? "border-accent/50 text-accent-soft" : "border-warn/50 text-warn"}`}>
          {STATUS_TEXT[status] ?? status}
        </span>
        {plan?.message && <p className="mt-3 text-sm text-slate-300">{plan.message}</p>}
        <div className="mt-4 flex flex-wrap gap-3">
          <button type="button" className="btn" onClick={requestPlan} disabled={busy}>
            {busy ? "Building your plan..." : "Ask FitGuide for a plan"}
          </button>
          {status === "approved" && (
            <Link href="/member/plan" className="btn-ghost">Open today's workouts</Link>
          )}
        </div>
      </section>

      <ErrorNote message={error} />

      <section className="grid gap-4 sm:grid-cols-3" aria-label="Progress summary">
        <div className="card">
          <p className="text-xs uppercase tracking-wide text-accent-soft/70">Completed</p>
          <p className="mt-1 text-3xl font-bold">{summary?.completed_workouts ?? "-"}</p>
          <p className="text-xs text-slate-400">workouts</p>
        </div>
        <div className="card">
          <p className="text-xs uppercase tracking-wide text-accent-soft/70">Streak</p>
          <p className="mt-1 text-3xl font-bold">{summary?.streak_days ?? "-"}</p>
          <p className="text-xs text-slate-400">days in a row</p>
        </div>
        <div className="card flex items-center">
          <ProgressRing value={summary?.completion_rate_last_28_days ?? 0} label="Completion, last 4 weeks" />
        </div>
      </section>

      {status === "approved" && (
        <section className="card">
          <p className="text-sm text-slate-300">
            {days} training day{days === 1 ? "" : "s"} in this plan. Your trainer approved it, so you can follow it.
          </p>
        </section>
      )}

      <Disclaimer />
    </div>
  );
}
