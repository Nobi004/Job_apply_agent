"use client";

import { useState } from "react";
import { Application, updateApplicationStatus } from "@/lib/api";

const transitions: Record<string, string[]> = {
  discovered: ["qualified", "rejected"],
  qualified: ["shortlisted", "prepared", "rejected"],
  shortlisted: ["prepared", "rejected"],
  prepared: ["ready_to_apply", "waiting_for_review", "rejected"],
  ready_to_apply: ["applied", "rejected", "withdrawn"],
  waiting_for_review: ["approved", "rejected", "withdrawn"],
  approved: ["submitted", "withdrawn"],
  applied: ["submitted", "screening", "rejected", "withdrawn"],
  submitted: ["verified", "screening", "rejected"],
  verified: ["screening", "interview", "rejected"],
  screening: ["interview", "rejected"],
  interview: ["technical", "final", "rejected"],
  technical: ["final", "rejected"],
  final: ["offer", "rejected"],
  offer: ["accepted", "rejected", "withdrawn"],
};

export default function ManualStatus({ application, onChange }: {
  application: Application; onChange: (application: Application) => void;
}) {
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const options = transitions[application.status] ?? [];
  async function update(status: string) {
    if (!status) return;
    setSaving(true); setError("");
    try {
      onChange(await updateApplicationStatus(application.id, { status, trigger: "user_action", details: "Manually updated tracking record; no employer contacted" }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to save status");
    } finally { setSaving(false); }
  }
  return <div className="space-y-2 pt-3">
    <p className="text-xs text-white/50">Track progress manually. Apply directly with the employer; this control never sends an application.</p>
    {options.length > 0 && <select aria-label="Update tracking status" value="" disabled={saving} onChange={(e) => update(e.target.value)} className="bg-white/5 text-white text-sm border border-white/10 rounded-lg p-2 focus:outline-none focus:border-accent-blue/50 disabled:opacity-50 [&>option]:bg-zinc-900">
      <option value="">{saving ? "Saving..." : "Update tracking status"}</option>
      {options.map((status) => <option key={status} value={status}>{status.replaceAll("_", " ")}</option>)}
    </select>}
    {error && <p role="alert" className="text-sm text-accent-red">{error}</p>}
  </div>;
}
