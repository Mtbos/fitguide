"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { Disclaimer } from "@/components/Disclaimer";
import { ErrorNote } from "@/components/Shell";
import { api, DAY_LABELS, EQUIPMENT_LABELS, GOAL_LABELS } from "@/lib/api";

interface MemberDetail {
  id: number;
  full_name: string;
  profile: {
    age: number | null;
    fitness_goal: string;
    experience_level: string;
    available_days: string[];
    workout_minutes: number;
    equipment: string[];
    limitations: string;
  } | null;
  plans: { id: number; title: string; status: string; revision: number }[];
  summary: { completed_workouts: number; streak_days: number; completion_rate_last_28_days: number };
}

interface ProgressRow {
  entry_date: string;
  weight_kg: number | null;
  energy: number | null;
  notes: string;
}

export default function MemberDetailPage() {
  const params = useParams<{ id: string }>();
  const id = params.id;
  const [detail, setDetail] = useState<MemberDetail | null>(null);
  const [progress, setProgress] = useState<ProgressRow[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<MemberDetail>(`/api/trainer/members/${id}`).then(setDetail).catch((err) => setError(err instanceof Error ? err.message : "Could not load this member"));
    api<ProgressRow[]>(`/api/trainer/members/${id}/progress`).then(setProgress).catch(() => undefined);
  }, [id]);

  return (
    <div className="space-y-5">
      <Link href="/trainer/members" className="text-sm text-accent-soft hover:underline">Back to members</Link>
      <ErrorNote message={error} />
      {detail && (
        <>
          <section className="card space-y-3">
            <h2 className="text-lg font-semibold">{detail.full_name}</h2>
            {detail.profile ? (
              <dl className="grid gap-3 text-sm sm:grid-cols-2">
                <div><dt className="text-xs uppercase text-accent-soft/70">Goal</dt><dd>{GOAL_LABELS[detail.profile.fitness_goal] ?? detail.profile.fitness_goal}</dd></div>
                <div><dt className="text-xs uppercase text-accent-soft/70">Experience</dt><dd className="capitalize">{detail.profile.experience_level}</dd></div>
                <div><dt className="text-xs uppercase text-accent-soft/70">Days</dt><dd>{detail.profile.available_days.map((d) => DAY_LABELS[d] ?? d).join(", ") || "Not set"}</dd></div>
                <div><dt className="text-xs uppercase text-accent-soft/70">Length</dt><dd>{detail.profile.workout_minutes} minutes</dd></div>
                <div className="sm:col-span-2"><dt className="text-xs uppercase text-accent-soft/70">Equipment</dt><dd>{detail.profile.equipment.map((e) => EQUIPMENT_LABELS[e] ?? e).join(", ")}</dd></div>
                <div className="sm:col-span-2"><dt className="text-xs uppercase text-accent-soft/70">Limitations</dt><dd>{detail.profile.limitations || "None listed"}</dd></div>
              </dl>
            ) : (
              <p className="text-sm text-slate-400">No profile yet.</p>
            )}
          </section>

          <section className="grid gap-4 sm:grid-cols-3">
            <div className="card"><p className="text-xs uppercase text-accent-soft/70">Completed</p><p className="text-2xl font-bold">{detail.summary.completed_workouts}</p></div>
            <div className="card"><p className="text-xs uppercase text-accent-soft/70">Streak</p><p className="text-2xl font-bold">{detail.summary.streak_days}</p></div>
            <div className="card"><p className="text-xs uppercase text-accent-soft/70">Completion, 4 weeks</p><p className="text-2xl font-bold">{detail.summary.completion_rate_last_28_days}%</p></div>
          </section>

          <section className="card space-y-2">
            <h3 className="font-semibold">Plans</h3>
            <ul className="divide-y divide-line text-sm">
              {detail.plans.map((p) => (
                <li key={p.id} className="flex items-center justify-between py-2">
                  <span>{p.title} <span className="text-slate-500">v{p.revision}</span></span>
                  <Link href={`/trainer/plans?focus=${p.id}`} className="capitalize text-accent-soft hover:underline">{p.status}</Link>
                </li>
              ))}
              {detail.plans.length === 0 && <li className="py-2 text-slate-400">No plans yet.</li>}
            </ul>
          </section>

          <section className="card space-y-2">
            <h3 className="font-semibold">Progress entries</h3>
            {progress.length === 0 && <p className="text-sm text-slate-400">No entries yet.</p>}
            <ul className="divide-y divide-line text-sm">
              {progress.map((r, i) => (
                <li key={i} className="flex flex-wrap justify-between gap-2 py-2">
                  <span>{r.entry_date}</span>
                  <span className="text-slate-300">{r.weight_kg ? `${r.weight_kg} kg` : "No weight"} · energy {r.energy ?? "-"}/5</span>
                  {r.notes && <span className="w-full text-slate-400">{r.notes}</span>}
                </li>
              ))}
            </ul>
          </section>
        </>
      )}
      <Disclaimer />
    </div>
  );
}
