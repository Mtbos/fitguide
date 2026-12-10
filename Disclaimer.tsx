export const DISCLAIMER =
  "FitGuide is an AI assistant that supports your qualified human trainer. It does not replace a physical trainer, it cannot diagnose conditions, and it does not prescribe exercises for injuries, pain, pregnancy or medical restrictions.";

export function Disclaimer() {
  return (
    <p role="note" className="rounded-xl border border-warn/30 bg-warn/5 px-3 py-2 text-xs leading-relaxed text-warn">
      {DISCLAIMER}
    </p>
  );
}
