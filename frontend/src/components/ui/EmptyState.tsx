import { Inbox } from "lucide-react";

interface EmptyStateProps {
  icon?: React.ReactNode;
  title: string;
  description: string;
}

export default function EmptyState({
  icon,
  title,
  description,
}: EmptyStateProps) {
  return (
    <div className="glass p-8 text-center">
      <div className="text-white/20 mb-3">
        {icon || <Inbox size={40} className="mx-auto" />}
      </div>
      <h3 className="text-sm font-semibold text-white/60 mb-1">{title}</h3>
      <p className="text-xs text-white/30">{description}</p>
    </div>
  );
}
