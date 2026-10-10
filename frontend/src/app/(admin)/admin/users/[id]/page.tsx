"use client";
import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import {
  adminAccess,
  adminCompensate,
  adminCreateCase,
  adminOverview,
  adminReveal,
  adminRun,
  adminUsage,
  FeatureAccess,
  UsageSummary,
  User360,
} from "@/lib/admin";

type Tab = "summary" | "access" | "usage" | "support";

function Badge({ ok, text }: { ok: boolean; text: string }) {
  return (
    <span className={`px-2 py-0.5 rounded text-xs font-semibold ${ok ? "bg-emerald-400/20 text-emerald-300" : "bg-red-400/20 text-red-300"}`}>
      {text}
    </span>
  );
}

export default function AdminUserDetailPage() {
  const params = useParams<{ id: string }>();
  const id = Number(params.id);
  const [tab, setTab] = useState<Tab>("summary");
  const [overview, setOverview] = useState<User360 | null>(null);
  const [features, setFeatures] = useState<FeatureAccess[]>([]);
  const [usage, setUsage] = useState<UsageSummary | null>(null);
  const [error, setError] = useState("");
  const [revealed, setRevealed] = useState("");
  const [caseMsg, setCaseMsg] = useState("");

  useEffect(() => {
    if (!id) return;
    setError("");
    adminOverview(id).then(setOverview).catch((e: unknown) => setError(e instanceof Error ? e.message : "Failed"));
    adminAccess(id).then((r) => setFeatures(r.features)).catch(() => {});
    adminUsage(id).then(setUsage).catch(() => {});
  }, [id]);

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3 flex-wrap">
        <h1 className="text-xl font-bold text-white">User 360 · {overview?.username ?? id}</h1>
        {overview && <Badge ok={overview.is_active} text={overview.is_active ? "active" : "restricted"} />}
        {overview && <Badge ok={overview.email_verified} text={overview.email_verified ? "verified" : "unverified"} />}
        <span className="text-sm text-white/40">{overview?.email_masked}</span>
        <button
          className="text-xs px-2 py-1 rounded bg-white/10 text-white/70"
          onClick={async () => {
            setRevealed("");
            try {
              const r = await adminReveal(id);
              setRevealed(r.email ?? "(not revealed — step up first)");
            } catch {
              setRevealed("Reveal denied — use Step up in the header, then retry.");
            }
          }}
        >
          Reveal email
        </button>
        {revealed && <span className="text-sm text-amber-200">{revealed}</span>}
      </div>
      {error && <p className="text-sm text-red-400">{error}</p>}

      <div className="flex gap-2">
        {(["summary", "access", "usage", "support"] as Tab[]).map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={`px-3 py-1 rounded text-sm ${tab === t ? "bg-amber-400/80 text-black font-semibold" : "bg-white/5 text-white/60"}`}
          >
            {t}
          </button>
        ))}
      </div>

      {tab === "summary" && overview && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <div className="bg-white/5 p-4 rounded"><div className="text-xs text-white/40">Applications</div><div className="text-2xl text-white">{overview.applications}</div></div>
          <div className="bg-white/5 p-4 rounded col-span-3">
            <div className="text-xs text-white/40 mb-2">Recent runs</div>
            {overview.recent_runs.length === 0 && <p className="text-sm text-white/40">No runs yet.</p>}
            {overview.recent_runs.map((r) => (
              <a key={r.id} href={`/admin/runs/${r.id}`} className="block text-sm text-amber-200 underline">Run {r.id} · {r.status}</a>
            ))}
          </div>
        </div>
      )}

      {tab === "access" && (
        <div className="space-y-2">
          {features.map((f) => (
            <div key={f.feature} className="bg-white/5 p-4 rounded flex items-center gap-3 flex-wrap">
              <span className="text-white font-medium">{f.feature}</span>
              <Badge ok={f.enabled} text={f.enabled ? "enabled" : "blocked"} />
              {f.reasons.map((r) => (
                <span key={r} className="text-xs text-red-300">{r}</span>
              ))}
              {f.allowance !== undefined && (
                <span className="text-xs text-white/40">used {f.consumed}/{f.allowance} · remaining {f.remaining}</span>
              )}
            </div>
          ))}
          {features.length === 0 && <p className="text-sm text-white/40">No feature data.</p>}
        </div>
      )}

      {tab === "usage" && (
        <div className="bg-white/5 p-4 rounded">
          {!usage && <p className="text-sm text-white/40">No usage yet.</p>}
          {usage && Object.entries(usage.balance).map(([meter, bal]) => (
            <div key={meter} className="text-sm text-white/80">{meter}: {bal}</div>
          ))}
          {usage?.entries.map((e, i) => (
            <div key={i} className="text-xs text-white/40">{e.type} {e.meter} {e.delta} · {e.reason}</div>
          ))}
        </div>
      )}

      {tab === "support" && (
        <div className="space-y-3">
          <button
            className="text-sm px-3 py-1 rounded bg-amber-400/80 font-semibold"
            onClick={async () => {
              setCaseMsg("");
              try {
                const c = await adminCreateCase(id, "general", "Opened from User 360");
                setCaseMsg(`Case ${c.id} opened (${c.status})`);
              } catch {
                setCaseMsg("Could not open case.");
              }
            }}
          >
            Open support case
          </button>
          <button
            className="text-sm px-3 py-1 rounded bg-white/10 text-white/70 ml-2"
            onClick={async () => {
              setCaseMsg("");
              try {
                const c = await adminCreateCase(id, "quota_dispute", "Compensation review");
                const comp = await adminCompensate(c.id, "resume.generated", 1);
                setCaseMsg(`Case ${c.id}: compensation command ${comp.id} (${comp.status})`);
              } catch {
                setCaseMsg("Compensation failed — check case permissions.");
              }
            }}
          >
            Compensate 1 unit
          </button>
          {caseMsg && <p className="text-sm text-amber-200">{caseMsg}</p>}
          <RunLookup />
        </div>
      )}
    </div>
  );
}

function RunLookup() {
  const [runId, setRunId] = useState("");
  const [result, setResult] = useState("");
  return (
    <form
      className="flex gap-2 items-center"
      onSubmit={async (e) => {
        e.preventDefault();
        setResult("");
        try {
          const r = await adminRun(Number(runId));
          const rec = r as { status?: string; why?: string; hint?: string };
          setResult(`${rec.status ?? "?"} · ${rec.why ?? ""} ${rec.hint ?? ""}`);
        } catch {
          setResult("Run not found or not permitted.");
        }
      }}
    >
      <input value={runId} onChange={(e) => setRunId(e.target.value)} placeholder="Run ID to diagnose" className="px-3 py-1 rounded bg-white/5 text-white text-sm" />
      <button className="text-sm px-3 py-1 rounded bg-white/10" type="submit">Diagnose</button>
      {result && <span className="text-sm text-white/60">{result}</span>}
    </form>
  );
}
