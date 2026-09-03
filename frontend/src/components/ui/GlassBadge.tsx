import React from "react";

interface GlassBadgeProps {
  children: React.ReactNode;
  variant?: "default" | "success" | "warning" | "danger" | "info";
  size?: "sm" | "md";
}

const variantStyles = {
  default: "bg-white/10 text-white/70 border-white/15",
  success: "bg-accent-green/15 text-accent-green border-accent-green/25",
  warning: "bg-accent-amber/15 text-accent-amber border-accent-amber/25",
  danger: "bg-accent-red/15 text-accent-red border-accent-red/25",
  info: "bg-accent-blue/15 text-accent-blue border-accent-blue/25",
};

const sizeStyles = {
  sm: "px-2 py-0.5 text-[10px]",
  md: "px-2.5 py-1 text-xs",
};

export default function GlassBadge({
  children,
  variant = "default",
  size = "sm",
}: GlassBadgeProps) {
  return (
    <span
      className={`
        inline-flex items-center gap-1 rounded-full border font-medium
        backdrop-blur-sm
        ${variantStyles[variant]}
        ${sizeStyles[size]}
      `}
    >
      {children}
    </span>
  );
}
