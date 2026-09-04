"use client";

import { useState } from "react";
import GlassButton from "@/components/ui/GlassButton";
import GlassInput from "@/components/ui/GlassInput";
import GlassBadge from "@/components/ui/GlassBadge";
import {
  scanResume,
  analyzeSkillGap,
  ATSScanResult,
  SkillGapReport,
} from "@/lib/api";
import {
  FileText,
  Search,
  BarChart3,
  CheckCircle,
  XCircle,
  AlertTriangle,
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
        : "stroke-red-400";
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

  // Skill gap state
  const [skills, setSkills] = useState("");
  const [gapJobDesc, setGapJobDesc] = useState("");
  const [gapResult, setGapResult] = useState<SkillGapReport | null>(null);
  const [gapLoading, setGapLoading] = useState(false);

  const handleScan = async () => {
    if (!resumeText.trim()) return;
    setScanLoading(true);
    try {
      const result = await scanResume({
        resume_text: resumeText,
        job_description: jobDesc || undefined,
      });
      setScanResult(result);
    } catch (err: any) {
      alert(err.message || "Scan failed");
    } finally {
      setScanLoading(false);
    }
  };

  const handleGap = async () => {
    if (!skills.trim() || !gapJobDesc.trim()) return;
    setGapLoading(true);
    try {
      const result = await analyzeSkillGap({
        candidate_skills: skills.split(",").map((s) => s.trim()),
        job_description: gapJobDesc,
      });
      setGapResult(result);
    } catch (err: any) {
      alert(err.message || "Analysis failed");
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
            <div>
              <label className="block text-xs text-white/50 mb-1.5">
                Resume Text *
              </label>
              <textarea
                value={resumeText}
                onChange={(e) => setResumeText(e.target.value)}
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
                onChange={(e) => setJobDesc(e.target.value)}
                placeholder="Paste the job description for targeted analysis..."
                className="w-full h-28 px-4 py-3 bg-white/5 border border-white/10 rounded-lg text-white placeholder-white/20 focus:outline-none focus:border-accent-blue/50 transition-colors resize-none text-sm"
              />
            </div>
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

              {/* Section scores */}
              {scanResult.sections.length > 0 && (
                <div>
                  <h4 className="text-sm font-medium text-white/60 mb-3">
                    Section Scores
                  </h4>
                  <div className="space-y-2">
                    {scanResult.sections.map((sec, i) => (
                      <div key={i} className="flex items-center gap-3">
                        <span className="text-sm text-white/50 w-32 shrink-0">
                          {sec.name}
                        </span>
                        <div className="flex-1 h-2 rounded-full bg-white/5 overflow-hidden">
                          <div
                            className={`h-full rounded-full transition-all duration-500 ${
                              sec.score >= 70
                                ? "bg-accent-green"
                                : sec.score >= 40
                                  ? "bg-accent-amber"
                                  : "bg-red-400"
                            }`}
                            style={{ width: `${Math.min(sec.score, 100)}%` }}
                          />
                        </div>
                        <span className="text-sm text-white/40 w-8 text-right">
                          {sec.score}
                        </span>
                        {sec.issues.length > 0 && (
                          <span className="text-xs text-accent-amber">
                            {sec.issues.length} issues
                          </span>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Keywords */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <h4 className="text-sm font-medium text-white/60 mb-2 flex items-center gap-1">
                    <CheckCircle size={14} className="text-accent-green" />
                    Found Keywords ({scanResult.keywords.found.length})
                  </h4>
                  <div className="flex flex-wrap gap-1.5">
                    {scanResult.keywords.found.map((kw, i) => (
                      <GlassBadge key={i} variant="success">
                        {kw}
                      </GlassBadge>
                    ))}
                  </div>
                </div>
                <div>
                  <h4 className="text-sm font-medium text-white/60 mb-2 flex items-center gap-1">
                    <XCircle size={14} className="text-red-400" />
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
                onChange={(e) => setSkills(e.target.value)}
                placeholder="Python, SQL, Docker, React, AWS..."
              />
            </div>
            <div>
              <label className="block text-xs text-white/50 mb-1.5">
                Job Description *
              </label>
              <textarea
                value={gapJobDesc}
                onChange={(e) => setGapJobDesc(e.target.value)}
                placeholder="Paste the job description to analyze your skill coverage..."
                className="w-full h-32 px-4 py-3 bg-white/5 border border-white/10 rounded-lg text-white placeholder-white/20 focus:outline-none focus:border-accent-blue/50 transition-colors resize-none text-sm"
              />
            </div>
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
                <div className="p-4 bg-red-400/10 rounded-lg border border-red-400/20">
                  <h4 className="text-sm font-medium text-red-400 mb-2">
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
