import React from "react";

interface GlassInputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  error?: string;
  icon?: React.ReactNode;
}

export default function GlassInput({
  label,
  error,
  icon,
  className = "",
  ...props
}: GlassInputProps) {
  return (
    <div className="w-full">
      {label && (
        <label className="block text-sm font-medium text-muted mb-1.5">
          {label}
        </label>
      )}
      <div className="relative">
        {icon && (
          <div className="absolute left-3 top-1/2 -translate-y-1/2 text-muted">
            {icon}
          </div>
        )}
        <input
          className={`
            w-full glass-sm px-4 py-2.5 text-sm text-ink
            placeholder:text-muted
            focus:outline-none focus:ring-2 focus:ring-accent-blue/50 focus:border-accent-blue/50
            transition-all duration-200
            ${icon ? "pl-10" : ""}
            ${error ? "border-accent-red/50 focus:ring-accent-red/50" : ""}
            ${className}
          `}
          {...props}
        />
      </div>
      {error && <p className="mt-1 text-xs text-accent-red">{error}</p>}
    </div>
  );
}
