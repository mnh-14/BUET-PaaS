"use client";

import { useEffect, useState } from "react";
import { getSecurityEvents, SecurityEvent } from "@/lib/api";

const ACTION_LABELS: Record<string, string> = {
  scaled_to_zero: "Application stopped (scaled to zero)",
  job_deleted: "Build stopped (job deleted)",
  scale_failed: "Stop attempted but failed — contact the operators",
  job_delete_failed: "Stop attempted but failed — contact the operators",
  skipped_self_protect: "Recorded only",
  none: "Recorded only",
};

function formatTime(value?: string): string {
  if (!value) return "";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

/**
 * Shows runtime security events (Falco alerts handled by the platform) that
 * affected this project's application or its build jobs. The backend only
 * returns events from the signed-in student's own namespace.
 */
export default function RuntimeSecurityPanel({ appName }: { appName?: string }) {
  const [events, setEvents] = useState<SecurityEvent[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    const load = () =>
      getSecurityEvents()
        .then((all) => {
          if (cancelled) return;
          const mine = appName
            ? all.filter((e) => !e.target_name || e.target_name.startsWith(appName))
            : all;
          setEvents(mine);
          setError(null);
        })
        .catch((err: unknown) => {
          if (!cancelled) setError(err instanceof Error ? err.message : String(err));
        });
    load();
    const timer = setInterval(load, 30000);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [appName]);

  if (error) {
    return <p className="text-sm text-[#888]">Security events could not be loaded: {error}</p>;
  }
  if (events === null) {
    return <p className="text-sm text-[#888]">Loading security events…</p>;
  }
  if (events.length === 0) {
    return (
      <p className="text-sm text-[#888]">
        No runtime security events for this project. The platform watches your running
        application and stops it automatically if it behaves suspiciously.
      </p>
    );
  }

  return (
    <ul className="space-y-3">
      {events.map((event, index) => (
        <li
          key={event.alert_uuid ?? index}
          className="border border-[#3a2a2a] bg-[#1d1515] rounded-xl p-4"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-mono text-sm text-red-300">{event.rule ?? "Security alert"}</span>
            <span className="text-xs text-[#888]">{formatTime(event.event_time ?? event.received_at)}</span>
          </div>
          <p className="mt-1 text-xs text-[#aaa]">
            Priority: {event.priority ?? "unknown"} ·{" "}
            {ACTION_LABELS[event.action_taken ?? "none"] ?? event.action_taken}
          </p>
          {event.output && (
            <p className="mt-2 font-mono text-xs text-[#ccc] break-words">{event.output}</p>
          )}
        </li>
      ))}
    </ul>
  );
}
