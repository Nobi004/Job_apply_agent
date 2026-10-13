"use client";

import { useEffect, useState } from "react";
import GlassButton from "@/components/ui/GlassButton";
import GlassInput from "@/components/ui/GlassInput";
import GlassBadge from "@/components/ui/GlassBadge";
import {
  scanResume,
  analyzeSkillGap,
  listResumes,
  getResumeText,
  uploadResume,
  ATSScanResult,
  SkillGapReport,
  ResumeItem,
  ResumeText,
} from "@/lib/api";
import {
  FileText,
  Search,
  BarChart3,
  CheckCircle,
  XCircle,
  AlertTriangle,
  Library,
  Upload,
  PencilLine,
} from "lucide-react";

function ScoreRing({ score }: { score: number }) {
  const radius = 36;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (score / 100) * circumference;
  const color =
    score >= 70
      ? "stroke-accent-green"
      : score >= 40
        ? "stroke-accent-amber"
        : "stroke-accent-red";
  return (
    <div className="relative inline-flex items-center justify-center">
      <svg width="88" height="88">
        <circle
          cx="44"
          cy="44"
          r={radius}
          fill="none"
          stroke="rgba(255,255,255,0.08)"
          strokeWidth="6"
        />
        <circle
          cx="44"
          cy="44"
          r={radius}
          fill="none"
          className={color}
          strokeWidth="6"
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={offset}
          transform="rotate(-90 44 44)"
        />
      </svg>
      <span className="absolute text-xl font-bold text-white">{score}</span>
    </div>
  );
}

export default function ResumePage() {
  const [activeTab, setActiveTab] = useState<"scan" | "gap">("scan");

  // Scan state
  const [resumeText, setResumeText] = useState("");
  const [jobDesc, setJobDesc] = useState("");
  const [scanResult, setScanResult] = useState<ATSScanResult | null>(null);
  const [scanLoading, setScanLoading] = useState(false);
  const [scanError, setScanError] = useState("");

  // CV source tabs: paste | library | upload
  const [sourceTab, setSourceTab] = useState<"paste" | "library" | "upload">("paste");
  const [library, setLibrary] = useState<ResumeItem[]>([]);
  const [libraryLoading, setLibraryLoading] = useState(false);
  const [pullLoading, setPullLoading] = useState(false);
  const [libraryError, setLibraryError] = useState("");
  const [selectedResumeId, setSelectedResumeId] = useState<number | "">("");
  const [pullNotice, setPullNotice] = useState("");
  const [uploadBusy, setUploadBusy] = useState(false);
  const [uploadLabel, setUploadLabel] = useState("");
  const [uploadRole, setUploadRole] = useState("");

  const refreshLibrary = async () => {
    setLibraryLoading(true);
    setLibraryError("");
    try {
      setLibrary(await listResumes());
    } catch (err: any) {
      setLibraryError(err.message || "Failed to load library");
    } finally {
      setLibraryLoading(false);
    }
  };

  useEffect(() => {
    if (sourceTab === "library" && library.length === 0 && !libraryLoading) {
      refreshLibrary();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sourceTab]);

  const handlePullFromLibrary = async (id: number): Promise<ResumeText | null> => {
    if (!id) return null;
    setSelectedResumeId(id);
    setPullNotice("");
    setLibraryError("");
    setPullLoading(true);
    try {
      const pulled = await getResumeText(id);
      setResumeText(pulled.text);
      setScanResult(null);
      setScanError("");
      setPullNotice(
        pulled.truncated
          ? `Pulled ${pulled.filename || `Resume ${id}`} (${pulled.char_count.toLocaleString()} chars, truncated to 20k). You can still edit below.`
          : `Pulled ${pulled.filename || `Resume ${id}`} (${pulled.char_count.toLocaleString()} chars). You can still edit below.`
      );
      return pulled;
    } catch (err: any) {
      setLibraryError(err.message || "Could not pull resume text");
      return null;
    } finally {
      setPullLoading(false);
    }
  };

  const handleUploadAndPull = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const input = e.currentTarget;
    const file = input.files?.[0];
    if (!file) return;
    setLibraryError("");
    setPullNotice("");
    setUploadBusy(true);
    try {
      const created = await uploadResume(file, uploadLabel || file.name, uploadRole || "general");
      setUploadLabel("");
      setUploadRole("");
      await refreshLibrary();
      setSelectedResumeId(created.id);
      setSourceTab("library");
      const pulled = await handlePullFromLibrary(created.id);
      if (!pulled?.truncated) {
        setPullNotice(`Saved “${created.label || created.original_filename || file.name}” to Library and loaded it for scanning.`);
      }
    } catch (err: any) {
      setLibraryError(err.message || "Upload failed (PDF, DOCX, TXT — max 10 MB)");
    } finally {
      input.value = "";
      setUploadBusy(false);
    }
  };

  // Skill gap state
  const [skills, setSkills] = useState("");
  const [gapJobDesc, setGapJobDesc] = useState("");
  const [gapResult, setGapResult] = useState<SkillGapReport | null>(null);
  const [gapLoading, setGapLoading] = useState(false);
  const [gapError, setGapError] = useState("");

  const handleScan = async () => {
    if (!resumeText.trim()) return;
    setScanLoading(true);
    setScanError("");
    setScanResult(null);
    try {
      const result = await scanResume({
        resume_text: resumeText,
        job_description: jobDesc || undefined,
      });
      setScanResult(result);
    } catch (err: any) {
      setScanError(err.message || "Scan failed");
    } finally {
      setScanLoading(false);
    }
  };

  const handleGap = async () => {
    if (!skills.trim() || !gapJobDesc.trim()) return;
    setGapLoading(true);
    setGapError("");
    setGapResult(null);
    try {
      const result = await analyzeSkillGap({
        candidate_skills: skills.split(",").map((s) => s.trim()),
        job_description: gapJobDesc,
      });
      setGapResult(result);
    } catch (err: any) {
      setGapError(err.message || "Analysis failed");
    } finally {
      setGapLoading(false);
    }
  };

  return (
    <div className="space-y-6 animate-fade-in">
      <div>
        <h1 className="text-2xl font-bold text-white">Resume Tools</h1>
        <p className="text-white/40 text-sm">
          ATS scanning, optimization, and skill gap analysis
        </p>
      </div>

      {/* Tabs */}
      <div className="flex gap-2">
        <button
          onClick={() => setActiveTab("scan")}
          className={`px-4 py-2 rounded-lg text-sm font-medium transition-all duration-200 flex items-center gap-2 ${
            activeTab === "scan"
              ? "bg-white/15 text-white"
              : "bg-white/5 text-white/40 hover:bg-white/10"
          }`}
        >
          <Search size={16} />
          ATS Scan
        </button>
        <button
          onClick={() => setActiveTab("gap")}
          className={`px-4 py-2 rounded-lg text-sm font-medium transition-all duration-200 flex items-center gap-2 ${
            activeTab === "gap"
              ? "bg-white/15 text-white"
              : "bg-white/5 text-white/40 hover:bg-white/10"
          }`}
        >
          <BarChart3 size={16} />
          Skill Gap
        </button>
      </div>

      {/* ATS Scan Tab */}
      {activeTab === "scan" && (
        <div className="space-y-6">
          <div className="glass p-6 space-y-4">
            <h2 className="text-lg font-semibold text-white">
              ATS Compatibility Scan
            </h2>
            {/* CV source tabs: paste | library | upload */}
            <div className="flex gap-2 flex-wrap">
              {(
                [
                  { key: "paste", label: "Paste text", icon: <PencilLine size={14} /> },
                  { key: "library", label: "Pull from Library", icon: <Library size={14} /> },
                  { key: "upload", label: "Upload CV", icon: <Upload size={14} /> },
                ] as const
              ).map((t) => (
                <button
                  key={t.key}
                  onClick={() => setSourceTab(t.key)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-all flex items-center gap-1.5 ${
                    sourceTab === t.key
                      ? "bg-white/15 text-white"
                      : "bg-white/5 text-white/40 hover:bg-white/10"
                  }`}
                >
                  {t.icon}
                  {t.label}
                </button>
              ))}
            </div>

            {sourceTab === "library" && (
              <div className="p-4 bg-white/5 rounded-lg border border-white/10 space-y-3">
                <div className="flex gap-2 flex-wrap items-center">
                  <select
                    value={selectedResumeId}
                    onChange={(e) => {
                      if (e.target.value === "") {
                        setSelectedResumeId("");
                        setPullNotice("");
                        return;
                      }
                      handlePullFromLibrary(Number(e.target.value));
                    }}
                    disabled={libraryLoading || pullLoading}
                    className="flex-1 min-w-[220px] px-3 py-2.5 bg-white/5 border border-white/10 rounded-lg text-white text-sm focus:outline-none focus:border-accent-blue/50 [&>option]:bg-zinc-900"
                  >
                    <option value="">
                      {pullLoading ? "Pulling resume text..." : libraryLoading ? "Loading library..." : "Select a resume from Library..."}
                    </option>
                    {library.map((r) => (
                      <option key={r.id} value={r.id}>
                        {r.label || r.original_filename || `Resume ${r.id}`}
                        {r.is_primary ? " ★ Primary" : ""}
                        {r.role_tag ? ` · ${r.role_tag}` : ""}
                        {r.ats_last_score != null ? ` · ATS ${Math.round(r.ats_last_score)}` : ""}
                      </option>
                    ))}
                  </select>
                  <button
                    onClick={refreshLibrary}
                    disabled={libraryLoading}
                    className="text-xs px-3 py-2 rounded-lg bg-white/5 text-white/60 hover:bg-white/10 transition-colors disabled:opacity-50"
                  >
                    Refresh
                  </button>
                </div>
                {libraryError && <p role="alert" className="text-accent-red text-xs">{libraryError}</p>}
                {pullNotice && <p role="status" className="text-accent-green text-xs">{pullNotice}</p>}
                {!libraryLoading && library.length === 0 && !libraryError && (
                  <p className="text-white/30 text-xs">
                    No resumes in Library yet — switch to Upload CV to add one.
                  </p>
                )}
              </div>
            )}

            {sourceTab === "upload" && (
              <div className="p-4 bg-white/5 rounded-lg border border-white/10 space-y-3">
                <p className="text-xs text-white/50">
                  Upload a CV (PDF, DOCX, TXT — max 10 MB). It will be saved to your Library and loaded below for scanning.
                </p>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                  <input
                    type="text"
                    aria-label="CV label"
                    placeholder="Label (e.g. Backend 2026)"
                    value={uploadLabel}
                    disabled={uploadBusy}
                    onChange={(e) => setUploadLabel(e.target.value)}
                    className="px-3 py-2.5 bg-white/5 border border-white/10 rounded-lg text-white placeholder-white/20 focus:outline-none focus:border-accent-blue/50 text-sm disabled:opacity-50"
                  />
                  <input
                    type="text"
                    aria-label="CV target role"
                    placeholder="Target role (e.g. backend)"
                    value={uploadRole}
                    disabled={uploadBusy}
                    onChange={(e) => setUploadRole(e.target.value)}
                    className="px-3 py-2.5 bg-white/5 border border-white/10 rounded-lg text-white placeholder-white/20 focus:outline-none focus:border-accent-blue/50 text-sm disabled:opacity-50"
                  />
                </div>
                <input
                  type="file"
                  aria-label="CV file (PDF, DOCX, or TXT)"
                  accept=".pdf,.docx,.txt"
                  disabled={uploadBusy}
                  onChange={handleUploadAndPull}
                  className="block w-full text-xs text-white/60 file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:bg-white/10 file:text-white hover:file:bg-white/15 transition-colors disabled:opacity-50"
                />
                {uploadBusy && <p role="status" className="text-white/40 text-xs">Uploading and extracting text...</p>}
                {libraryError && <p role="alert" className="text-accent-red text-xs">{libraryError}</p>}
                {pullNotice && <p role="status" className="text-accent-green text-xs">{pullNotice}</p>}
              </div>
            )}

            <div>
              <label className="flex items-center justify-between text-xs text-white/50 mb-1.5">
                <span>Resume Text *{resumeText ? ` (${resumeText.length.toLocaleString()} chars)` : ""}</span>
                {resumeText && (
                  <button
                    onClick={() => {
                      setResumeText("");
                      setSelectedResumeId("");
                      setPullNotice("");
                      setScanResult(null);
                      setScanError("");
                    }}
                    className="text-white/40 hover:text-white transition-colors"
                  >
                    Clear
                  </button>
                )}
              </label>
              <textarea
                value={resumeText}
                onChange={(e) => {
                  setResumeText(e.target.value);
                  setScanResult(null);
                  setScanError("");
                }}
                placeholder="Paste your resume text here..."
                className="w-full h-40 px-4 py-3 bg-white/5 border border-white/10 rounded-lg text-white placeholder-white/20 focus:outline-none focus:border-accent-blue/50 transition-colors resize-none text-sm"
              />
            </div>
            <div>
              <label className="block text-xs text-white/50 mb-1.5">
                Job Description (optional)
              </label>
              <textarea
                value={jobDesc}
                onChange={(e) => {
                  setJobDesc(e.target.value);
                  setScanResult(null);
                  setScanError("");
                }}
                placeholder="Paste the job description for targeted analysis..."
                className="w-full h-28 px-4 py-3 bg-white/5 border border-white/10 rounded-lg text-white placeholder-white/20 focus:outline-none focus:border-accent-blue/50 transition-colors resize-none text-sm"
              />
            </div>
            {scanError && <p role="alert" className="text-accent-red text-sm">{scanError}</p>}
            <GlassButton
              onClick={handleScan}
              disabled={scanLoading || !resumeText.trim()}
              className="bg-gradient-to-r from-accent-blue to-accent-purple text-white"
            >
              <Search size={16} />
              {scanLoading ? "Scanning..." : "Scan Resume"}
            </GlassButton>
          </div>

          {/* Scan Results */}
          {scanResult && (
            <div className="glass p-6 space-y-6">
              <div className="flex items-center gap-6">
                <ScoreRing score={scanResult.overall_score} />
                <div>
                  <h3 className="text-lg font-semibold text-white">
                    Overall Score
                  </h3>
                  <p className="text-sm text-white/40">
                    {scanResult.overall_score >= 70
                      ? "Good — your resume should pass most ATS filters"
                      : scanResult.overall_score >= 40
                        ? "Needs work — some improvements recommended"
                        : "Poor — significant improvements needed"}
                  </p>
                </div>
              </div>

              {scanResult.sections.length > 0 && (
                <div>
                  <h4 className="text-sm font-medium text-white/60 mb-3">Detected Sections</h4>
                  <div className="flex flex-wrap gap-2">
                    {scanResult.sections.map((sec, i) => <GlassBadge key={i} variant="success">{sec.name}</GlassBadge>)}
                  </div>
                </div>
              )}
              {/* Keywords */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <h4 className="text-sm font-medium text-white/60 mb-2 flex items-center gap-1">
                    <CheckCircle size={14} className="text-accent-green" />
                    Matched Keywords ({scanResult.keywords.found_count})
                  </h4>
                  <div className="flex flex-wrap gap-1.5">
                    {scanResult.keywords.found.map((keyword) => <GlassBadge key={keyword} variant="success">{keyword}</GlassBadge>)}
                  </div>
                </div>
                <div>
                  <h4 className="text-sm font-medium text-white/60 mb-2 flex items-center gap-1">
                    <XCircle size={14} className="text-accent-red" />
                    Missing Keywords ({scanResult.keywords.missing.length})
                  </h4>
                  <div className="flex flex-wrap gap-1.5">
                    {scanResult.keywords.missing.map((kw, i) => (
                      <GlassBadge key={i} variant="danger">
                        {kw}
                      </GlassBadge>
                    ))}
                  </div>
                </div>
              </div>

              {/* Formatting Issues */}
              {scanResult.formatting_issues.length > 0 && (
                <div>
                  <h4 className="text-sm font-medium text-white/60 mb-2 flex items-center gap-1">
                    <AlertTriangle size={14} className="text-accent-amber" />
                    Formatting Issues
                  </h4>
                  <ul className="space-y-1">
                    {scanResult.formatting_issues.map((issue, i) => (
                      <li key={i} className="text-sm text-white/40 flex items-start gap-2">
                        <span className="text-accent-amber mt-0.5">•</span>
                        {issue}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Recommendations */}
              {scanResult.recommendations.length > 0 && (
                <div>
                  <h4 className="text-sm font-medium text-white/60 mb-2">
                    Recommendations
                  </h4>
                  <ul className="space-y-1">
                    {scanResult.recommendations.map((rec, i) => (
                      <li key={i} className="text-sm text-white/40 flex items-start gap-2">
                        <span className="text-accent-blue mt-0.5">→</span>
                        {rec}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* Skill Gap Tab */}
      {activeTab === "gap" && (
        <div className="space-y-6">
          <div className="glass p-6 space-y-4">
            <h2 className="text-lg font-semibold text-white">
              Skill Gap Analysis
            </h2>
            <div>
              <label className="block text-xs text-white/50 mb-1.5">
                Your Skills (comma-separated) *
              </label>
              <GlassInput
                value={skills}
                onChange={(e) => {
                  setSkills(e.target.value);
                  setGapResult(null);
                  setGapError("");
                }}
                placeholder="Python, SQL, Docker, React, AWS..."
              />
            </div>
            <div>
              <label className="block text-xs text-white/50 mb-1.5">
                Job Description *
              </label>
              <textarea
                value={gapJobDesc}
                onChange={(e) => {
                  setGapJobDesc(e.target.value);
                  setGapResult(null);
                  setGapError("");
                }}
                placeholder="Paste the job description to analyze your skill coverage..."
                className="w-full h-32 px-4 py-3 bg-white/5 border border-white/10 rounded-lg text-white placeholder-white/20 focus:outline-none focus:border-accent-blue/50 transition-colors resize-none text-sm"
              />
            </div>
            {gapError && <p role="alert" className="text-accent-red text-sm">{gapError}</p>}
            <GlassButton
              onClick={handleGap}
              disabled={gapLoading || !skills.trim() || !gapJobDesc.trim()}
              className="bg-gradient-to-r from-accent-blue to-accent-purple text-white"
            >
              <BarChart3 size={16} />
              {gapLoading ? "Analyzing..." : "Analyze Gap"}
            </GlassButton>
          </div>

          {/* Gap Results */}
          {gapResult && (
            <div className="glass p-6 space-y-6">
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div className="p-4 bg-accent-green/10 rounded-lg border border-accent-green/20">
                  <h4 className="text-sm font-medium text-accent-green mb-2">
                    Matched ({gapResult.matched.length})
                  </h4>
                  <div className="flex flex-wrap gap-1.5">
                    {gapResult.matched.map((s, i) => (
                      <GlassBadge key={i} variant="success">
                        {s}
                      </GlassBadge>
                    ))}
                  </div>
                </div>
                <div className="p-4 bg-accent-red/10 rounded-lg border border-accent-red/20">
                  <h4 className="text-sm font-medium text-accent-red mb-2">
                    Missing ({gapResult.missing.length})
                  </h4>
                  <div className="flex flex-wrap gap-1.5">
                    {gapResult.missing.map((s, i) => (
                      <GlassBadge key={i} variant="danger">
                        {s}
                      </GlassBadge>
                    ))}
                  </div>
                </div>
                <div className="p-4 bg-accent-amber/10 rounded-lg border border-accent-amber/20">
                  <h4 className="text-sm font-medium text-accent-amber mb-2">
                    Partial ({gapResult.partial.length})
                  </h4>
                  <div className="flex flex-wrap gap-1.5">
                    {gapResult.partial.map((s, i) => (
                      <GlassBadge key={i} variant="warning">
                        {s}
                      </GlassBadge>
                    ))}
                  </div>
                </div>
              </div>

              {/* Learning Suggestions */}
              {gapResult.learning_suggestions.length > 0 && (
                <div>
                  <h4 className="text-sm font-medium text-white/60 mb-3">
                    Learning Suggestions
                  </h4>
                  <div className="space-y-3">
                    {gapResult.learning_suggestions.map((s, i) => (
                      <div
                        key={i}
                        className="p-3 bg-white/5 rounded-lg border border-white/5"
                      >
                        <div className="flex items-center gap-2 mb-1">
                          <span className="text-sm font-medium text-white">
                            {s.skill}
                          </span>
                          <span className="text-xs text-white/30">—</span>
                          <span className="text-xs text-white/40">{s.reason}</span>
                        </div>
                        {s.resources.length > 0 && (
                          <div className="flex flex-wrap gap-1 mt-2">
                            {s.resources.map((r, j) => (
                              <GlassBadge key={j} variant="default">
                                {r}
                              </GlassBadge>
                            ))}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
