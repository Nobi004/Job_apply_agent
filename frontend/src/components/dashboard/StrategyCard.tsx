"use client";

import GlassCard from "@/components/ui/GlassCard";
import GlassBadge from "@/components/ui/GlassBadge";
import { Lightbulb, Clock, Target, ArrowRight } from "lucide-react";
import { CareerStrategy } from "@/lib/api";

interface StrategyCardProps {
  strategy: CareerStrategy | null;
}

export default function StrategyCard({ strategy }: StrategyCardProps) {
  if (!strategy) {
    return (
      <GlassCard>
        <p className="text-white/40 text-sm">Loading strategy...</p>
      </GlassCard>
    );
  }

  return (
    <div className="space-y-4">
      {/* Insights */}
      <GlassCard>
        <div className="flex items-center gap-2 mb-4">
          <Lightbulb size={16} className="text-accent-amber" />
          <h3 className="text-sm font-semibold text-white/80">
            AI Insights
          </h3>
        </div>
        <div className="space-y-2">
          {strategy.insights.length > 0 ? (
            strategy.insights.map((insight, i) => (
              <div
                key={i}
                className="flex items-start gap-2 text-xs text-white/60"
              >
                <ArrowRight
                  size={12}
                  className="text-accent-blue mt-0.5 shrink-0"
                />
                <span>{insight}</span>
              </div>
            ))
          ) : (
            <p className="text-xs text-white/40">
              Apply to more jobs to unlock AI insights
            </p>
          )}
        </div>
      </GlassCard>

      {/* Timing */}
      <GlassCard>
        <div className="flex items-center gap-2 mb-4">
          <Clock size={16} className="text-accent-green" />
          <h3 className="text-sm font-semibold text-white/80">
            Best Time to Apply
          </h3>
        </div>
        <div className="space-y-3">
          <div>
            <p className="text-[10px] text-white/40 uppercase tracking-wider mb-1">
              Best Days
            </p>
            <div className="flex gap-1.5">
              {strategy.timing_recommendation.best_days.map((day) => (
                <GlassBadge key={day} variant="success">
                  {day}
                </GlassBadge>
              ))}
            </div>
          </div>
          <div>
            <p className="text-[10px] text-white/40 uppercase tracking-wider mb-1">
              Best Hours
            </p>
            <div className="flex gap-1.5">
              {strategy.timing_recommendation.best_hours.map((h) => (
                <GlassBadge key={h} variant="info">
                  {h}:00
                </GlassBadge>
              ))}
            </div>
          </div>
          <p className="text-[10px] text-white/30 italic">
            {strategy.timing_recommendation.note}
          </p>
        </div>
      </GlassCard>

      {/* Action Items */}
      {strategy.action_items.length > 0 && (
        <GlassCard>
          <div className="flex items-center gap-2 mb-4">
            <Target size={16} className="text-accent-purple" />
            <h3 className="text-sm font-semibold text-white/80">
              Action Items
            </h3>
          </div>
          <div className="space-y-2">
            {strategy.action_items.map((item, i) => (
              <div
                key={i}
                className="flex items-start gap-2 text-xs text-white/60"
              >
                <span className="text-accent-purple font-bold">{i + 1}.</span>
                <span>{item}</span>
              </div>
            ))}
          </div>
        </GlassCard>
      )}
    </div>
  );
}
