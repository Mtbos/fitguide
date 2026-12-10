"use client";

import { FormEvent, useEffect, useState } from "react";
import { Disclaimer } from "@/components/Disclaimer";
import { ErrorNote } from "@/components/Shell";
import { api } from "@/lib/api";

interface Entry {
  id: number;
  entry_date: string;
  weight_kg: number | null;
  energy: number | null;
  notes: string;
}

export default function ProgressPage() {
  const [entries, setEntries] = useState<Entry[]>([]);
  const [weight, setWeight] = useState("");
  const [energy, setEnergy] = useState("4");
  const [notes, setNotes] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  async function load() {
    try {
      setEntries(await api<Entry[]>("/api/member/progress"));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load progress");
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setSaved(false);
    try {
      await api("/api/member/progress", {
        method: "POST",
        json: { weight_kg: weight ? Number(weight) : null, energy: Number(energy), notes },
      });
      setWeight("");
      setNotes("");
      setSaved(true);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save this entry");
    }
  }

  return (
    <div className="space-y-5">
      <ErrorNote message={error} />
      <form onSubmit={submit} className="card grid gap-4 sm:grid-cols-3" aria-label="Log progress">
        <div>
          <label className="label" htmlFor="weight">Weight (kg)</label>
          <input id="weight" type="number" step="0.1" min={20} max={400} className="input" value={weight} onChange={(e) => setWeight(e.target.value)} />
        </div>
        <div>
          <label className="label" htmlFor="energy">How did you feel (1 to 5)</label>
          <select id="energy" className="input" value={energy} onChange={(e) => setEnergy(e.target.value)}>
            {[1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>{n}</option>)}
          </select>
        </div>
        <div className="sm:col-span-3">
          <label className="label" htmlFor="notes">Notes</label>
          <input id="notes" maxLength={500} className="input" value={notes} onChange={(e) => setNotes(e.target.value)} />
        </div>
        <div className="sm:col-span-3 flex items-center gap-3">
          <button type="submit" className="btn">Save entry</button>
          {saved && <span className="text-sm text-accent-soft">Saved.</span>}
        </div>
      </form>

      <section className="card space-y-2">
        <h2 className="font-semibold">History</h2>
        {entries.length === 0 && <p className="text-sm text-slate-400">No entries yet. Log your first one above.</p>}
        <ul className="divide-y divide-line text-sm">
          {entries.map((e) => (
            <li key={e.id} className="flex flex-wrap items-center justify-between gap-2 py-3">
              <span className="font-medium">{e.entry_date}</span>
              <span className="text-slate-300">{e.weight_kg ? `${e.weight_kg} kg` : "No weight"} · energy {e.energy ?? "-"}/5</span>
              {e.notes && <span className="w-full text-slate-400">{e.notes}</span>}
            </li>
          ))}
        </ul>
      </section>
      <Disclaimer />
    </div>
  );
}
