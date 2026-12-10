"use client";

import { FormEvent, useEffect, useState } from "react";
import { Disclaimer } from "@/components/Disclaimer";
import { ErrorNote } from "@/components/Shell";
import { api, DAY_KEYS, DAY_LABELS, EQUIPMENT_LABELS, GOAL_LABELS } from "@/lib/api";

interface ProfileForm {
  age: number | null;
  fitness_goal: string;
  experience_level: string;
  available_days: string[];
  workout_minutes: number;
  equipment: string[];
  limitations: string;
  consent_trainer_view: boolean;
}

const EMPTY: ProfileForm = {
  age: null,
  fitness_goal: "general_fitness",
  experience_level: "beginner",
  available_days: [],
  workout_minutes: 45,
  equipment: ["bodyweight"],
  limitations: "",
  consent_trainer_view: false,
};

function toggle<T>(list: T[], value: T): T[] {
  return list.includes(value) ? list.filter((v) => v !== value) : [...list, value];
}

export default function ProfilePage() {
  const [form, setForm] = useState<ProfileForm>(EMPTY);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    api<ProfileForm>("/api/member/profile")
      .then((data) => setForm({ ...EMPTY, ...data }))
      .catch((err) => setError(err instanceof Error ? err.message : "Could not load your profile"));
  }, []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setSaved(false);
    try {
      const data = await api<ProfileForm>("/api/member/profile", { method: "PUT", json: form });
      setForm({ ...EMPTY, ...data });
      setSaved(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save your profile");
    }
  }

  return (
    <form onSubmit={submit} className="space-y-5" aria-label="Member profile">
      <ErrorNote message={error} />
      {saved && <p className="rounded-xl border border-accent/40 bg-accent/10 px-3 py-2 text-sm text-accent-soft">Profile saved.</p>}

      <section className="card grid gap-4 sm:grid-cols-2">
        <div>
          <label className="label" htmlFor="age">Age</label>
          <input id="age" type="number" min={13} max={99} className="input" value={form.age ?? ""} onChange={(e) => setForm({ ...form, age: e.target.value ? Number(e.target.value) : null })} />
        </div>
        <div>
          <label className="label" htmlFor="goal">Fitness goal</label>
          <select id="goal" className="input" value={form.fitness_goal} onChange={(e) => setForm({ ...form, fitness_goal: e.target.value })}>
            {Object.entries(GOAL_LABELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </div>
        <div>
          <label className="label" htmlFor="level">Experience level</label>
          <select id="level" className="input" value={form.experience_level} onChange={(e) => setForm({ ...form, experience_level: e.target.value })}>
            <option value="beginner">Beginner</option>
            <option value="intermediate">Intermediate</option>
            <option value="advanced">Advanced</option>
          </select>
        </div>
        <div>
          <label className="label" htmlFor="minutes">Workout length (minutes)</label>
          <input id="minutes" type="number" min={10} max={120} className="input" value={form.workout_minutes} onChange={(e) => setForm({ ...form, workout_minutes: Number(e.target.value) })} />
        </div>
      </section>

      <section className="card space-y-3">
        <p className="label">Available workout days</p>
        <div className="flex flex-wrap gap-2" role="group" aria-label="Available days">
          {DAY_KEYS.map((day) => {
            const on = form.available_days.includes(day);
            return (
              <button key={day} type="button" aria-pressed={on} onClick={() => setForm({ ...form, available_days: toggle(form.available_days, day) })}
                className={`rounded-xl border px-3 py-2 text-sm ${on ? "border-accent bg-accent/15 text-accent-soft" : "border-line bg-ink text-slate-300"}`}>
                {DAY_LABELS[day]}
              </button>
            );
          })}
        </div>
      </section>

      <section className="card space-y-3">
        <p className="label">Equipment you can use</p>
        <div className="flex flex-wrap gap-2" role="group" aria-label="Equipment">
          {Object.entries(EQUIPMENT_LABELS).map(([value, label]) => {
            const on = form.equipment.includes(value) || value === "bodyweight";
            return (
              <button key={value} type="button" aria-pressed={on} disabled={value === "bodyweight"} onClick={() => setForm({ ...form, equipment: toggle(form.equipment, value) })}
                className={`rounded-xl border px-3 py-2 text-sm ${on ? "border-accent bg-accent/15 text-accent-soft" : "border-line bg-ink text-slate-300"}`}>
                {label}
              </button>
            );
          })}
        </div>
      </section>

      <section className="card space-y-3">
        <label className="label" htmlFor="limits">Injuries, pain, pregnancy or medical restrictions</label>
        <textarea id="limits" rows={3} className="input" placeholder="Leave blank if none. Describe anything your trainer should know." value={form.limitations} onChange={(e) => setForm({ ...form, limitations: e.target.value })} />
        <p className="text-xs text-warn">If you list an injury, pain, pregnancy or a medical restriction, FitGuide will not generate exercises. Please speak with a qualified healthcare professional and your trainer.</p>
      </section>

      <section className="card">
        <label className="flex items-start gap-3 text-sm">
          <input type="checkbox" className="mt-1 h-4 w-4 accent-accent" checked={form.consent_trainer_view} onChange={(e) => setForm({ ...form, consent_trainer_view: e.target.checked })} />
          <span>I allow my gym trainer to view my profile, my plans and my progress. I can change this at any time.</span>
        </label>
      </section>

      <button type="submit" className="btn w-full sm:w-auto">Save profile</button>
      <Disclaimer />
    </form>
  );
}
