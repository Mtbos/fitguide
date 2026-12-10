"use client";

import { useEffect, useState, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { Loading, Shell } from "@/components/Shell";
import { getUser, type SessionUser } from "@/lib/api";

const LINKS = [
  { href: "/member", label: "Home" },
  { href: "/member/plan", label: "My plan" },
  { href: "/member/chat", label: "Ask FitGuide" },
  { href: "/member/progress", label: "Progress" },
  { href: "/member/profile", label: "Profile" },
];

export default function MemberLayout({ children }: { children: ReactNode }) {
  const router = useRouter();
  const [user, setUser] = useState<SessionUser | null>(null);
  useEffect(() => {
    const current = getUser();
    if (!current) router.replace("/login");
    else if (current.role !== "member") router.replace("/trainer");
    else setUser(current);
  }, [router]);
  if (!user) return <Loading />;
  return <Shell user={user} title="" links={LINKS}>{children}</Shell>;
}
