"use client";

import { FormEvent, useEffect, useRef, useState } from "react";
import { Disclaimer } from "@/components/Disclaimer";
import { ErrorNote } from "@/components/Shell";
import { api, type Exercise } from "@/lib/api";

interface Message {
  role: "member" | "assistant";
  text: string;
  category?: string | null;
  slugs?: string[];
}

interface ChatResponse {
  answer: string;
  safety_category: string | null;
  exercise_slugs: string[];
}

const SUGGESTIONS = ["How do I do a plank?", "What is a good leg exercise with dumbbells?", "Which exercises build the back?"];

export default function ChatPage() {
  const [messages, setMessages] = useState<Message[]>([
    { role: "assistant", text: "Ask me about exercises, muscle groups or equipment. I answer from your gym's approved library, and your trainer supervises everything." },
  ]);
  const [library, setLibrary] = useState<Record<string, Exercise>>({});
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const bottom = useRef<HTMLDivElement>(null);

  useEffect(() => {
    api<Exercise[]>("/api/member/exercises").then((rows) => setLibrary(Object.fromEntries(rows.map((r) => [r.slug, r])))).catch(() => undefined);
  }, []);

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function send(text: string) {
    const question = text.trim();
    if (!question || busy) return;
    setError(null);
    setInput("");
    setMessages((prev) => [...prev, { role: "member", text: question }]);
    setBusy(true);
    try {
      const reply = await api<ChatResponse>("/api/member/chat", { method: "POST", json: { question } });
      setMessages((prev) => [...prev, { role: "assistant", text: reply.answer, category: reply.safety_category, slugs: reply.exercise_slugs }]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "FitGuide could not answer just now");
    } finally {
      setBusy(false);
    }
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    send(input);
  }

  return (
    <div className="flex flex-col gap-4">
      <div className="card flex h-[60vh] flex-col gap-3 overflow-y-auto" role="log" aria-live="polite">
        {messages.map((m, i) => (
          <div key={i} className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed whitespace-pre-line ${m.role === "member" ? "ml-auto bg-accent text-ink" : "bg-panelHi text-slate-100"}`}>
            {m.text}
            {m.slugs && m.slugs.length > 0 && (
              <span className="mt-2 block text-xs text-accent-soft/80">
                Library: {m.slugs.map((s) => library[s]?.name ?? s).join(", ")}
              </span>
            )}
            {m.category && <span className="mt-2 block text-xs text-warn">Safety note: this topic goes to a qualified professional.</span>}
          </div>
        ))}
        {busy && <p className="text-xs text-accent-soft/70">FitGuide is checking the library...</p>}
        <div ref={bottom} />
      </div>

      <div className="flex flex-wrap gap-2">
        {SUGGESTIONS.map((s) => (
          <button key={s} type="button" className="btn-ghost !text-xs" onClick={() => send(s)} disabled={busy}>{s}</button>
        ))}
      </div>

      <ErrorNote message={error} />
      <form onSubmit={onSubmit} className="flex gap-2">
        <label htmlFor="question" className="sr-only">Your question</label>
        <input id="question" className="input" maxLength={500} placeholder="Ask a fitness question" value={input} onChange={(e) => setInput(e.target.value)} />
        <button type="submit" className="btn" disabled={busy || !input.trim()}>Send</button>
      </form>
      <Disclaimer />
    </div>
  );
}
