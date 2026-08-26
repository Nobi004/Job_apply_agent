"""Career Report — formatted career intelligence reports.

Generates human-readable reports for Telegram delivery.
"""
import logging
from datetime import datetime
from typing import Dict

logger = logging.getLogger(__name__)


class CareerReport:
    """Formats career intelligence into readable reports."""

    def __init__(self, strategy_agent):
        self.agent = strategy_agent

    def weekly_report(self) -> str:
        """Generate a weekly career report."""
        strategy = self.agent.get_strategy(days=7)
        return self._format_report(strategy, "Weekly")

    def monthly_report(self) -> str:
        """Generate a monthly career report."""
        strategy = self.agent.get_strategy(days=30)
        return self._format_report(strategy, "Monthly")

    def _format_report(self, strategy: Dict, period: str) -> str:
        """Format strategy data into a readable report."""
        overview = strategy["overview"]
        lines = [
            f"📊 {period} Career Report",
            f"{'=' * 30}",
            "",
            "📈 Overview",
            f"  Applications: {overview['total_applications']}",
            f"  Interviews: {overview['interviews']} ({overview['interview_rate']:.0f}%)",
            f"  Offers: {overview['offers']}",
            f"  Response Rate: {overview['response_rate']:.0f}%",
            "",
        ]

        # Insights
        if strategy["insights"]:
            lines.append("💡 Key Insights")
            for insight in strategy["insights"][:5]:
                lines.append(f"  • {insight}")
            lines.append("")

        # Source breakdown
        if strategy["source_breakdown"]:
            lines.append("📡 By Source")
            for src in strategy["source_breakdown"][:5]:
                lines.append(
                    f"  {src['source']}: {src['total']} apps, "
                    f"{src['interview_rate']:.0f}% interview"
                )
            lines.append("")

        # Action items
        if strategy["action_items"]:
            lines.append("✅ Action Items")
            for i, item in enumerate(strategy["action_items"][:5], 1):
                lines.append(f"  {i}. {item}")
            lines.append("")

        # Timing
        timing = strategy.get("timing_recommendation", {})
        if timing:
            lines.append("⏰ Best Timing")
            lines.append(f"  Days: {', '.join(timing.get('best_days', []))}")
            lines.append(f"  Hours: {', '.join(str(h) for h in timing.get('best_hours', []))}")

        return "\n".join(lines)

    def quick_summary(self) -> str:
        """Get a one-line summary."""
        return self.agent.get_quick_summary()
