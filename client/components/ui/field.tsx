import type { InputHTMLAttributes, ReactNode } from "react";
import { cn } from "@/lib/utils";

export type TextFieldProps = {
  id: string;
  label: string;
  error?: string;
  hint?: string;
  trailing?: ReactNode;
  labelRight?: ReactNode;
} & Omit<InputHTMLAttributes<HTMLInputElement>, "className">;

export function TextField({
  id,
  label,
  error,
  hint,
  trailing,
  labelRight,
  ...props
}: TextFieldProps) {
  const describedBy =
    [error ? `${id}-error` : null, hint ? `${id}-hint` : null]
      .filter(Boolean)
      .join(" ") || undefined;

  return (
    <div className="space-y-1.5">
      <div className="flex items-center justify-between gap-3">
        <label htmlFor={id} className="text-xs font-medium text-slate-300">
          {label}
        </label>
        {labelRight}
      </div>
      <div className="relative">
        <input
          id={id}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy}
          className={cn(
            "h-11 w-full rounded-lg border bg-app/60 px-3 text-sm text-ink placeholder:text-slate-500 transition-colors focus:outline-none focus:ring-2 focus:ring-accent/40",
            error
              ? "border-red-500/70 focus:border-red-500"
              : "border-line focus:border-accent/70",
            trailing ? "pr-11" : undefined,
          )}
          {...props}
        />
        {trailing && (
          <div className="absolute inset-y-0 right-0 flex items-center pr-1.5">
            {trailing}
          </div>
        )}
      </div>
      {error ? (
        <p id={`${id}-error`} className="text-xs text-red-400">
          {error}
        </p>
      ) : hint ? (
        <p id={`${id}-hint`} className="text-xs text-slate-500">
          {hint}
        </p>
      ) : null}
    </div>
  );
}
