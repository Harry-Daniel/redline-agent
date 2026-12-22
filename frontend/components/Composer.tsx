import type { ReactNode } from "react";
import { PenLine } from "lucide-react";
import { PlatformChips } from "./PlatformChips";

export function Composer({
  instruction,
  onInstructionChange,
  platforms,
  onTogglePlatform,
  onSubmit,
  canSubmit,
  loading,
  header,
}: {
  instruction: string;
  onInstructionChange: (value: string) => void;
  platforms: string[];
  onTogglePlatform: (platform: string) => void;
  onSubmit: () => void;
  canSubmit: boolean;
  loading: boolean;
  header?: ReactNode;
}) {
  return (
    <div className="border-t border-paper-100/10 bg-ink-800 px-4 py-3 space-y-3 sm:px-6 md:px-8 md:py-4">
      {header}
      <PlatformChips selected={platforms} onToggle={onTogglePlatform} />
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
        <textarea
          value={instruction}
          onChange={(e) => onInstructionChange(e.target.value)}
          placeholder="Tell me what to change..."
          rows={2}
          className="flex-1 resize-none rounded-md bg-ink-950 px-3 py-2 text-sm text-paper-100 placeholder:text-paper-100/40 focus:outline-none focus:ring-1 focus:ring-pen-600"
        />
        <button
          onClick={onSubmit}
          disabled={!canSubmit || loading}
          className="flex items-center justify-center gap-2 rounded-md bg-pen-600 px-4 py-2 text-sm text-paper-100 disabled:opacity-40 sm:justify-start"
        >
          <PenLine size={16} />
          {loading ? "Tweaking..." : "Tweak"}
        </button>
      </div>
    </div>
  );
}
