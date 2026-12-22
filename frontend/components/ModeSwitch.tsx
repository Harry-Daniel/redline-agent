import type { EditMode } from "@/lib/postsContext";

const OPTIONS: { value: EditMode; label: string }[] = [
  { value: "manual", label: "Manual" },
  { value: "assistant", label: "Assistant" },
  { value: "goal", label: "Goal-driven" },
];

export function ModeSwitch({
  mode,
  onChange,
}: {
  mode: EditMode;
  onChange: (mode: EditMode) => void;
}) {
  return (
    <div
      role="radiogroup"
      aria-label="Editing mode"
      className="inline-flex flex-wrap items-center gap-1 rounded-md bg-ink-950 p-1"
    >
      {OPTIONS.map((option) => {
        const isSelected = option.value === mode;
        return (
          <button
            key={option.value}
            type="button"
            role="radio"
            aria-checked={isSelected}
            onClick={() => onChange(option.value)}
            className={`rounded px-3 py-1 text-xs transition-colors ${
              isSelected
                ? "bg-pen-600 text-paper-100"
                : "text-paper-100/60 hover:text-paper-100"
            }`}
          >
            {option.label}
          </button>
        );
      })}
    </div>
  );
}
