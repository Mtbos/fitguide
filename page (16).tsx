"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ErrorNote } from "@/components/Shell";
import { api } from "@/lib/api";

interface MemberRow {
  id: number;
  full_name: string;
  consent_trainer_view: boolean;
  pending_plan: boolean | null;
}

interface PendingPlan {
  id: number;
  member_name: string;
  title: string;
}

export default function TrainerDashboard() {
  const [members, setMembers] = useState<MemberRow[]>([]);
  const [pending, setPending] = useState<PendingPlan[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api<MemberRow[]>("/api/trainer/members"), api<PendingPlan[]>("/api/trainer/plans/pending")])
      .then(([m, p]) => {
        setMembers(m);
        setPending(p);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Could not load the dashboard"));
  }, []);

  const withConsent = members.filter((m) => m.consent_trainer_view).length;

  return (
    <div className="space-y-5">
      <ErrorNote message={error} />
      <section className="grid gap-4 sm:grid-cols-3">
        <div className="card">
          <p className="text-xs uppercase tracking-wide text-accent-soft/70">Members</p>
          <p className="mt-1 text-3xl font-bold">{members.length}</p>
        </div>
        <div className="card">
          <p className="text-xs uppercase tracking-wide text-accent-soft/70">Visible to you</p>
          <p className="mt-1 text-3xl font-bold">{withConsent}</p>
          <p className="text-xs text-slate-400">members who gave consent</p>
        </div>
        <div className="card">
          <p className="text-xs uppercase tracking-wide text-accent-soft/70">Awaiting approval</p>
          <p className="mt-1 text-3xl font-bold text-warn">{pending.length}</p>
        </div>
      </section>

      <section className="card space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="font-semibold">Plans to review</h2>
          <Link href="/trainer/plans" className="text-sm text-accent-soft hover:underline">Open queue</Link>
        </div>
        {pending.length === 0 && <p className="text-sm text-slate-400">Nothing waiting. New AI plans appear here for approval.</p>}
        <ul className="divide-y divide-line">
          {pending.map((p) => (
            <li key={p.id} className="flex items-center justify-between py-2 text-sm">
              <span>{p.member_name}: {p.title}</span>
              <Link href={`/trainer/plans?focus=${p.id}`} className="text-accent-soft hover:underline">Review</Link>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
