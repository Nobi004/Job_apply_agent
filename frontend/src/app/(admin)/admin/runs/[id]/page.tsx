"use client";
import { use, useEffect, useState } from "react";
import { adminRun } from "@/lib/admin";

interface RunDetail {
  id: number;
  user_id?: number;
  status?: string;
  discovered?: number;
  matched?: number;
  why?: string;
  hint?: string;
}

export default function AdminRunPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [run, setRun] = useState<RunDetail | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    adminRun(Number(id))
      .then((r) => setRun(r as RunDetail))
      .catch(() => setError("Run not found or not permitted."));
  }, [id]);
  return (
    <div className="space-y-4">
      <h1 className="text-xl font-bold text-white">Search run {id}</h1>
      {error && <p className="text-sm text-red-400">{error}</p>}
      {run && (
        <dl className="text-sm text-white/80 space-y-1">
          <div className="flex gap-2"><dt className="text-white/40">Status</dt><dd>{run.status}</dd></div>
          <div className="flex gap-2"><dt className="text-white/40">User</dt><dd><a className="underline text-amber-200" href={`/admin/users/${run.user_id}`}>{run.user_id}</a></dd></div>
          <div className="flex gap-2"><dt className="text-white/40">Discovered</dt><dd>{run.discovered}</dd></div>
          <div className="flex gap-2"><dt className="text-white/40">Matched</dt><dd>{run.matched}</dd></div>
          <div className="flex gap-2"><dt className="text-white/40">Diagnosis</dt><dd>{run.why}</dd></div>
          {run.hint && <div className="flex gap-2"><dt className="text-white/40">Hint</dt><dd>{run.hint}</dd></div>}
        </dl>
      )}
    </div>
  );
}
