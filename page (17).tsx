"use client";

import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { Disclaimer } from "@/components/Disclaimer";
import { ErrorNote } from "@/components/Shell";
import { api, DAY_KEYS, DAY_LABELS, type Exercise, type PlanItem } from "@/lib/api";

interface PendingPlan {
  id: number;
  member_id: number;
  member_name: string;
  title: string;
  summary: string;
  status: string;
  source: string;
  revision: number;
  items: PlanItem[];
  trainer_note: string;
}

function PlansInner() {
  const focus = useSearchParams().get("focus");
  const [plans, setPlans] = useState<(PendingPlan & { member_name?: string })[]>([]);
  const [library, setLibrary] = useState<Exercise[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [note, setNote] = useState<Record<number, string>>({});
  const [draft, setDraft] = useState<Record<number, PlanItem[]>>({});

  async function load() {
    try {
      const [pending, exercises] = await Promise.all([api<PendingPlan[]>("/api/trainer/plans/pending"), api<Exercise[]>("/api/trainer/exercises").catch(() => [])]);
      setPlans(pending);
      setLibrary(exercises);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load plans");
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function act(plan: PendingPlan, action: "approve" | "reject") {
    setError(null);
    try {
      await api(`/api/trainer/plans/${plan.id}/${action}`, { method: "POST", json: { note: note[plan.id] ?? "" } });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update the plan");
    }
  }

  async function saveEdit(plan: PendingPlan) {
    setError(null);
    const items = (draft[plan.id] ?? plan.items).map((i) => ({ day: i.day, exercise_slug: i.exercise_slug, sets: i.sets, reps: i.reps, rest_seconds: i.rest_seconds }));
    try {
      await api(`/api/trainer/plans/${plan.id}`, { method: "PUT", json: { items, note: note[plan.id] ?? "Edited by trainer" } });
      setDraft((d) => {
        const next = { ...d };
        delete next[plan.id];
        return next;
      });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save the edit");
    }
  }

  function updateItem(plan: PendingPlan, index: number, patch: Partial<PlanItem>) {
    const current = (draft[plan.id] ?? plan.items).map((item, i) => (i === index ? { ...item, ...patch } : item));
    setDraft((d) => ({ ...d, [plan.id]: current }));
  }

  return (
    <div className="space-y-5">
      <ErrorNote message={error} />
      {plans.length === 0 && <p className="card text-sm text-slate-400">No plans waiting for approval. Members can ask FitGuide for a plan from their dashboard.</p>}
      {plans.map((plan) => {
        const items = draft[plan.id] ?? plan.items;
        const editing = Boolean(draft[plan.id]);
        const focused = focus && Number(focus) === plan.id;
        return (
          <section key={plan.id} className={`card space-y-4 ${focused ? "border-accent" : ""}`} aria-label={`Plan for ${plan.member_name}`}>
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <p className="text-xs uppercase tracking-wide text-accent-soft/70">{plan.member_name} · {plan.source === "ai" ? "AI suggested" : plan.source === "fallback" ? "Template based" : plan.source} · v{plan.revision}</p>
                <h2 className="mt-1 font-semibold">{plan.title}</h2>
                <p className="mt-1 text-sm text-slate-300">{plan.summary}</p>
              </div>
              <span className="pill border-warn/50 text-warn">Pending trainer approval</span>
            </div>

            <div className="space-y-2">
              {items.map((item, index) => (
                <div key={index} className="grid gap-2 rounded-xl border border-line bg-ink p-3 sm:grid-cols-[90px_1fr_auto]">
                  <label className="sr-only" htmlFor={`day-${plan.id}-${index}`}>Day</label>
                  <select id={`day-${plan.id}-${index}`} className="input" value={item.day} onChange={(e) => updateItem(plan, index, { day: Number(e.target.value) })}>
                    {[1, 2, 3, 4, 5, 6, 7].map((d) => <option key={d} value={d}>{DAY_LABELS[DAY_KEYS[d - 1]]}</option>)}
                  </select>
                  <label className="sr-only" htmlFor={`ex-${plan.id}-${index}`}>Exercise</label>
                  <select id={`ex-${plan.id}-${index}`} className="input" value={item.exercise_slug} onChange={(e) => updateItem(plan, index, { exercise_slug: e.target.value })}>
                    {library.map((ex) => <option key={ex.slug} value={ex.slug}>{ex.name}</option>)}
                    {!library.some((ex) => ex.slug === item.exercise_slug) && <option value={item.exercise_slug}>{item.exercise_slug}</option>}
                  </select>
                  <button type="button" className="btn-ghost !text-xs" onClick={() => setDraft((d) => ({ ...d, [plan.id]: (d[plan.id] ?? plan.items).filter((_, i) => i !== index) }))}>Remove</button>
                  <div className="grid grid-cols-3 gap-2 sm:col-span-3">
                    <input aria-label="Sets" type="number" min={1} max={10} placeholder="Sets" className="input" value={item.sets ?? ""} onChange={(e) => updateItem(plan, index, { sets: e.target.value ? Number(e.target.value) : null })} />
                    <input aria-label="Reps" placeholder="Reps" className="input" value={item.reps ?? ""} onChange={(e) => updateItem(plan, index, { reps: e.target.value || null })} />
                    <input aria-label="Rest seconds" type="number" min={0} max={600} placeholder="Rest (s)" className="input" value={item.rest_seconds ?? ""} onChange={(e) => updateItem(plan, index, { rest_seconds: e.target.value ? Number(e.target.value) : null })} />
                  </div>
                </div>
              ))}
              <button type="button" className="btn-ghost !text-xs" onClick={() => setDraft((d) => ({ ...d, [plan.id]: [...items, { day: 1, exercise_slug: library[0]?.slug ?? "", sets: null, reps: null, rest_seconds: null }] }))}>
                Add exercise
              </button>
            </div>

            <label className="block">
              <span className="label">Trainer note</span>
              <input className="input" maxLength={500} value={note[plan.id] ?? ""} onChange={(e) => setNote({ ...note, [plan.id]: e.target.value })} placeholder="Shown with your decision" />
            </label>

            <div className="flex flex-wrap gap-2">
              {editing && <button type="button" className="btn-ghost" onClick={() => saveEdit(plan)}>Save edits (needs approval again)</button>}
              <button type="button" className="btn" onClick={() => act(plan, "approve")} disabled={editing}>Approve plan</button>
              <button type="button" className="btn-ghost" onClick={() => act(plan, "reject")}>Reject</button>
            </div>
            <p className="text-xs text-slate-400">The member cannot follow this plan until you approve it.</p>
          </section>
        );
      })}
      <Disclaimer />
    </div>
  );
}

export default function PlansPage() {
  return (
    <Suspense fallback={<p className="text-sm text-slate-400">Loading plans...</p>}>
      <PlansInner />
    </Suspense>
  );
}
