import { getPasswordStrength } from "@/lib/validation";
import { cn } from "@/lib/utils";

const tones = [
  "bg-slate-700",
  "bg-red-500",
  "bg-amber-500",
  "bg-lime-500",
  "bg-accent",
];

const textTones = [
  "text-slate-400",
  "text-red-400",
  "text-amber-400",
  "text-lime-400",
  "text-accent",
];

export function PasswordStrength({ password }: { password: string }) {
  const { score, label } = getPasswordStrength(password);
  const active = password.length > 0;

  return (
    <div className="space-y-1.5" aria-live="polite">
      <div className="flex items-center justify-between text-[11px]">
        <span className="text-slate-500">Password strength</span>
        <span
          className={cn(
            "font-medium",
            active ? textTones[score] : "text-slate-500",
          )}
        >
          {active ? label : "—"}
        </span>
      </div>
      <div
        className="flex gap-1.5"
        role="progressbar"
        aria-label="Password strength"
        aria-valuemin={0}
        aria-valuemax={4}
        aria-valuenow={active ? score : 0}
      >
        {[0, 1, 2, 3].map((index) => (
          <span
            key={index}
            className={cn(
              "h-1 flex-1 rounded-full transition-colors",
              active && index < score ? tones[score] : "bg-line",
            )}
          />
        ))}
      </div>
    </div>
  );
}
