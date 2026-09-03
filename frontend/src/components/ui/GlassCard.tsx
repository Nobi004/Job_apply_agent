import React from "react";

interface GlassCardProps {
  children: React.ReactNode;
  className?: string;
  hover?: boolean;
  padding?: "sm" | "md" | "lg";
}

const paddingMap = {
  sm: "p-4",
  md: "p-6",
  lg: "p-8",
};

export default function GlassCard({
  children,
  className = "",
  hover = false,
  padding = "md",
}: GlassCardProps) {
  return (
    <div
      className={`glass ${paddingMap[padding]} ${
        hover ? "glass-hover cursor-pointer transition-all duration-200" : ""
      } ${className}`}
    >
      {children}
    </div>
  );
}
