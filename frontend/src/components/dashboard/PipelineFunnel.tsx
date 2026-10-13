"use client";

import GlassCard from "@/components/ui/GlassCard";
import { PipelineStage } from "@/lib/api";

interface PipelineFunnelProps {
  stages: PipelineStage[];
}

const stageColors: Record<string, string> = {
  discovered: "from-white/20 to-white/10",
  qualified: "from-accent-blue/30 to-accent-blue/15",
  prepared: "from-accent-purple/30 to-accent-purple/15",
  applied: "from-accent-blue/40 to-accent-blue/20",
  screening: "from-accent-amber/30 to-accent-amber/15",
  interview: "from-accent-green/40 to-accent-green/20",
  offer: "from-accent-amber/50 to-accent-amber/25",
};

const stageTextColors: Record<string, string> = {
  discovered: "text-white/70",
  qualified: "text-accent-blue",
  prepared: "text-accent-purple",
  applied: "text-accent-blue",
  screening: "text-accent-amber",
  interview: "text-accent-green",
  offer: "text-accent-amber",
};

export default function PipelineFunnel({ stages }: PipelineFunnelProps) {
  const maxCount = Math.max(...stages.map((s) => s.count), 1);
  const isEmpty = stages.length === 0 || stages.every((s) => s.count === 0);

  return (
    <GlassCard>
      <h3 className="text-sm font-semibold text-white/80 mb-4">
        Application Pipeline
      </h3>
      {isEmpty ? (
        <p className="text-sm text-white/30">
          No pipeline activity yet — track an application from a job to see your funnel here.
        </p>
      ) : (
      <div className="space-y-3">
        {stages.map((stage) => {
          const width = Math.max((stage.count / maxCount) * 100, 8);
          return (
            <div key={stage.stage}>
              <div className="flex items-center justify-between mb-1">
                <span className="text-xs text-white/50 capitalize">
                  {stage.stage}
                </span>
                <span
                  className={`text-xs font-bold ${stageTextColors[stage.stage] || "text-white/70"}`}
                >
                  {stage.count}
                </span>
              </div>
              <div className="h-3 rounded-full bg-white/5 overflow-hidden">
                <div
                  className={`h-full rounded-full bg-gradient-to-r ${stageColors[stage.stage] || "from-white/20 to-white/10"} transition-all duration-700 ease-out`}
                  style={{ width: `${width}%` }}
                />
              </div>
            </div>
          );
        })}
      </div>
      )}
    </GlassCard>
  );
}
