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

export default function MembersPage() {
  const [members, setMembers] = useState<MemberRow[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<MemberRow[]>("/api/trainer/members").then(setMembers).catch((err) => setError(err instanceof Error ? err.message : "Could not load members"));
  }, []);

  return (
    <div className="space-y-4">
      <ErrorNote message={error} />
      <ul className="grid gap-3 sm:grid-cols-2">
        {members.map((m) => (
          <li key={m.id} className="card flex items-center justify-between gap-3">
            <div>
              <p className="font-semibold">{m.full_name}</p>
              <p className={`text-xs ${m.consent_trainer_view ? "text-accent-soft/80" : "text-warn"}`}>
                {m.consent_trainer_view ? (m.pending_plan ? "Plan awaiting your approval" : "Profile visible") : "No consent to view profile"}
              </p>
            </div>
            {m.consent_trainer_view ? (
              <Link href={`/trainer/members/${m.id}`} className="btn-ghost">Open</Link>
            ) : (
              <span className="pill border-line text-slate-400">Restricted</span>
            )}
          </li>
        ))}
      </ul>
      {members.length === 0 && !error && <p className="text-sm text-slate-400">No members yet.</p>}
    </div>
  );
}
