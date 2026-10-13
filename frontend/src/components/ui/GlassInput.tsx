import React, { useId } from "react";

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
  id: idProp,
  ...props
}: GlassInputProps) {
  const generatedId = useId();
  const inputId = idProp ?? generatedId;
  const errorId = `${inputId}-error`;
  return (
    <div className="w-full">
      {label && (
        <label htmlFor={inputId} className="block text-sm font-medium text-white/70 mb-1.5">
          {label}
        </label>
      )}
      <div className="relative">
        {icon && (
          <div aria-hidden="true" className="absolute left-3 top-1/2 -translate-y-1/2 text-white/40">
            {icon}
          </div>
        )}
        <input
          id={inputId}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? errorId : undefined}
          className={`
            w-full glass-sm px-4 py-2.5 text-sm text-white
            placeholder:text-white/30
            focus:outline-none focus:ring-2 focus:ring-accent-blue/50 focus:border-accent-blue/50
            transition-all duration-200
            ${icon ? "pl-10" : ""}
            ${error ? "border-accent-red/50 focus:ring-accent-red/50" : ""}
            ${className}
          `}
          {...props}
        />
      </div>
      {error && <p id={errorId} className="mt-1 text-xs text-accent-red">{error}</p>}
    </div>
  );
}
