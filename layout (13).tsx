"use client";

import { useEffect, useState, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { Loading, Shell } from "@/components/Shell";
import { getUser, type SessionUser } from "@/lib/api";

const LINKS = [
  { href: "/trainer", label: "Dashboard" },
  { href: "/trainer/members", label: "Members" },
  { href: "/trainer/plans", label: "Plan approvals" },
];

export default function TrainerLayout({ children }: { children: ReactNode }) {
  const router = useRouter();
  const [user, setUser] = useState<SessionUser | null>(null);
  useEffect(() => {
    const current = getUser();
    if (!current) router.replace("/login");
    else if (current.role === "member") router.replace("/member");
    else setUser(current);
  }, [router]);
  if (!user) return <Loading />;
  return <Shell user={user} title="" links={LINKS}>{children}</Shell>;
}
