"use client";

import { useEffect, useState } from "react";
import { Disclaimer } from "@/components/Disclaimer";
import { ErrorNote } from "@/components/Shell";
import { api, DAY_LABELS, DAY_KEYS, EQUIPMENT_LABELS, type Exercise, type Plan, type PlanItem } from "@/lib/api";

interface HistoryRow {
  id: number;
  revision: number;
  status: string;
  title: string;
  created_at: string;
}

function dayName(day: number): string {
  return DAY_LABELS[DAY_KEYS[day - 1]] ?? `Day ${day}`;
}

function prescription(item: PlanItem): string | null {
  // Shown only when the approved plan carries sets, reps or rest for this exercise.
  const parts: string[] = [];
  if (item.sets) parts.push(`${item.sets} sets`);
  if (item.reps) parts.push(`${item.reps}`);
  if (item.rest_seconds) parts.push(`${item.rest_seconds}s rest`);
  return parts.length ? parts.join(" · ") : null;
}

export default function PlanPage() {
  const [plan, setPlan] = useState<Plan | null>(null);
  const [library, setLibrary] = useState<Record<string, Exercise>>({});
  const [history, setHistory] = useState<HistoryRow[]>([]);
  const [done, setDone] = useState<Set<number>>(new Set());
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    (async () => {
      try {
        const [current, exercises, past] = await Promise.all([
          api<Plan>("/api/member/plans/current"),
          api<Exercise[]>("/api/member/exercises"),
          api<HistoryRow[]>("/api/member/plans/history"),
        ]);
        setPlan(current);
        setLibrary(Object.fromEntries(exercises.map((e) => [e.slug, e])));
        setHistory(past);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Could not load your plan");
      }
    })();
  }, []);

  async function markDone(day: number) {
    if (!plan) return;
    setError(null);
    try {
      await api(`/api/member/plans/${plan.id}/complete`, { method: "POST", json: { plan_day: day } });
      setDone((prev) => new Set(prev).add(day));
      setNotice(`${dayName(day)} marked complete. Nice work.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not record that workout");
    }
  }

  const days = plan ? Array.from(new Set(plan.items.map((i) => i.day))).sort((a, b) => a - b) : [];

  return (
    <div className="space-y-5">
      <ErrorNote message={error} />
      {notice && <p className="rounded-xl border border-accent/40 bg-accent/10 px-3 py-2 text-sm text-accent-soft">{notice}</p>}

      {plan?.status !== "approved" ? (
        <section className="card space-y-2">
          <p className="font-semibold">{plan?.title ?? "No approved plan yet"}</p>
          <p className="text-sm text-slate-300">
            {plan?.message ?? "Ask FitGuide for a plan. Your trainer reviews it, and you can follow it once it is approved."}
          </p>
        </section>
      ) : (
        <>
          <section className="card">
            <p className="text-xs uppercase tracking-wide text-accent-soft/70">Approved plan</p>
            <h2 className="mt-1 text-xl font-semibold">{plan.title}</h2>
            <p className="mt-2 text-sm text-slate-300">{plan.summary}</p>
          </section>

          {days.map((day) => (
            <section key={day} className="card space-y-3" aria-label={dayName(day)}>
              <div className="flex items-center justify-between gap-3">
                <h3 className="text-lg font-semibold">{dayName(day)}</h3>
                <button type="button" className={done.has(day) ? "btn-ghost" : "btn"} onClick={() => markDone(day)} disabled={done.has(day)}>
                  {done.has(day) ? "Completed" : "Mark complete"}
                </button>
              </div>
              <ul className="grid gap-3 sm:grid-cols-2">
                {plan.items.filter((i) => i.day === day).map((item, index) => {
                  const ex = library[item.exercise_slug];
                  const rx = prescription(item);
                  return (
                    <li key={`${day}-${index}`} className="rounded-xl border border-line bg-ink p-4">
                      <p className="font-semibold">{ex?.name ?? item.exercise_slug}</p>
                      {ex && (
                        <p className="mt-0.5 text-xs text-accent-soft/70">
                          {ex.muscle_group.replace("_", " ")} · {EQUIPMENT_LABELS[ex.equipment] ?? ex.equipment} · {ex.level}
                        </p>
                      )}
                      {rx && <p className="mt-2 text-sm font-medium text-accent-soft">{rx}</p>}
                      {ex && <p className="mt-2 text-sm leading-relaxed text-slate-300">{ex.explanation}</p>}
                    </li>
                  );
                })}
              </ul>
            </section>
          ))}
        </>
      )}

      <section className="card space-y-2">
        <h3 className="font-semibold">Previous plans</h3>
        {history.length === 0 && <p className="text-sm text-slate-400">No plans yet.</p>}
        <ul className="divide-y divide-line text-sm">
          {history.map((row) => (
            <li key={row.id} className="flex items-center justify-between py-2">
              <span>{row.title} <span className="text-slate-500">v{row.revision}</span></span>
              <span className="text-xs text-accent-soft/80 capitalize">{row.status}</span>
            </li>
          ))}
        </ul>
      </section>

      <Disclaimer />
    </div>
  );
}
