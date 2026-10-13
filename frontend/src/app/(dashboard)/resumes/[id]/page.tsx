"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import {
  getResume,
  confirmResumeImport,
  checkAts,
  ResumeItem,
} from "@/lib/api";

export default function ResumeDetailPage() {
  const params = useParams();
  const id = Number(params.id);
  const [resume, setResume] = useState<ResumeItem | null>(null);
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");
  const [busyConfirm, setBusyConfirm] = useState(false);
  const [busyAts, setBusyAts] = useState(false);
  const [jdText, setJdText] = useState("");
  const [ats, setAts] = useState<{ score: number; gaps: string[]; suggestions: string[] } | null>(null);

  const invalidId = Number.isNaN(id);

  const load = async () => {
    try {
      setResume(await getResume(id));
    } catch (err: any) {
      setError(err.message || "Failed to load resume");
    }
  };

  useEffect(() => {
    if (!invalidId) {
      load();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  const handleConfirm = async () => {
    if (!resume?.parsed) return;
    setError("");
    setInfo("");
    setBusyConfirm(true);
    try {
      const parsed = resume.parsed as Record<string, any>;
      const fields: Record<string, any> = {};
      if (Array.isArray(parsed.skills)) fields.skills = parsed.skills;
      if (Array.isArray(parsed.experience)) fields.experience = parsed.experience;
      if (Array.isArray(parsed.education)) fields.education = parsed.education;
      if (Array.isArray(parsed.projects)) fields.projects = parsed.projects;
      const res = await confirmResumeImport(id, fields, false);
      const total = Object.values(res.merged).reduce((a: number, b: any) => a + Number(b), 0);
      setInfo(`Imported ${total} items into your profile.`);
    } catch (err: any) {
      setError(err.message || "Import failed");
    } finally {
      setBusyConfirm(false);
    }
    try {
      setResume(await getResume(id));
    } catch (err: any) {
      setError("Imported, but the preview refresh failed — please reload the page.");
    }
  };

  const handleAts = async () => {
    if (!jdText.trim()) return;
    setError("");
    setBusyAts(true);
    try {
      const res = await checkAts({ resume_id: id, jd_text: jdText });
      setAts({ score: res.score, gaps: res.gaps, suggestions: res.suggestions });
    } catch (err: any) {
      setError(err.message || "ATS check failed");
    } finally {
      setBusyAts(false);
    }
    try {
      setResume(await getResume(id));
    } catch (err: any) {
      setError("Score computed, but the preview refresh failed — please reload the page.");
    }
  };

  if (invalidId) {
    return <p className="text-accent-red text-sm">Invalid resume id.</p>;
  }

  if (!resume && !error) {
    return <p className="text-white/40 text-sm">Loading resume...</p>;
  }

  const parsed = (resume?.parsed as Record<string, any>) || {};

  return (
    <>
      <h2 className="text-xl font-semibold text-white mb-6">
        {resume?.label || resume?.original_filename || `Resume ${id}`}
      </h2>

      {error && <p role="alert" className="text-accent-red text-sm mb-4">{error}</p>}
      {info && <p className="text-accent-green text-sm mb-4">{info}</p>}

      <div className="glass p-6 mb-6">
        <h3 className="text-sm font-semibold text-white/70 mb-3">Parsed preview ({resume?.parse_source})</h3>
        <pre className="text-xs text-white/60 whitespace-pre-wrap max-h-64 overflow-y-auto">
          {JSON.stringify(
            {
              contact: parsed.contact,
              skills: (parsed.skills || []).slice(0, 20),
              experience: (parsed.experience || []).length,
              education: (parsed.education || []).length,
            },
            null,
            2
          )}
        </pre>
        <button
          onClick={handleConfirm}
          disabled={busyConfirm || busyAts}
          className="mt-4 px-4 py-2 bg-gradient-to-r from-accent-blue to-accent-purple text-white rounded-lg text-sm font-medium disabled:opacity-50"
        >
          {busyConfirm ? "Working..." : "Confirm import to profile"}
        </button>
      </div>

      <div className="glass p-6">
        <h3 className="text-sm font-semibold text-white/70 mb-3">
          ATS check{resume?.ats_last_score != null ? ` (last: ${Math.round(resume.ats_last_score)})` : ""}
        </h3>
        <textarea
          placeholder="Paste a job description here..."
          value={jdText}
          onChange={(e) => {
            setJdText(e.target.value);
            setAts(null);
          }}
          rows={5}
          className="w-full px-4 py-3 bg-white/5 border border-white/10 rounded-lg text-white placeholder-white/20 focus:outline-none focus:border-accent-blue/50 transition-colors text-sm"
        />
        <button
          onClick={handleAts}
          disabled={busyAts || busyConfirm || !jdText.trim()}
          className="mt-3 px-4 py-2 bg-white/10 text-white rounded-lg text-sm font-medium hover:bg-white/15 disabled:opacity-50"
        >
          {busyAts ? "Scoring..." : "Check score"}
        </button>
        {ats && (
          <div className="mt-4 space-y-2 text-sm">
            <p className="text-white text-lg font-semibold">Score: {Math.round(ats.score)}</p>
            {ats.gaps.length > 0 && (
              <div>
                <p className="text-white/60">Gaps:</p>
                <ul className="list-disc list-inside text-white/80">
                  {ats.gaps.slice(0, 10).map((g, i) => (
                    <li key={i}>{g}</li>
                  ))}
                </ul>
              </div>
            )}
            {ats.suggestions.length > 0 && (
              <div>
                <p className="text-white/60">Suggestions:</p>
                <ul className="list-disc list-inside text-white/80">
                  {ats.suggestions.slice(0, 10).map((s, i) => (
                    <li key={i}>{s}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </div>
    </>
  );
}
