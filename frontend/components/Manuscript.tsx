import type { Turn } from "@/lib/postsContext";
import { DiffView } from "./DiffView";
import { CopyButton } from "./CopyButton";

export function Manuscript({
  originalText,
  currentText,
  turns,
}: {
  originalText: string;
  currentText: string;
  turns: Turn[];
}) {
  const hasSavedEdit = currentText.trim() !== originalText.trim();

  return (
    <div className="flex-1 overflow-y-auto px-4 py-4 space-y-6 sm:px-6 md:px-8 md:py-6">
      <div>
        <p className="text-sm text-paper-100/50 mb-2">Original</p>
        <div className="rounded-md bg-paper-100 text-ink-950 px-4 py-4 sm:px-5">
          <p className="font-serif leading-relaxed whitespace-pre-wrap">
            {originalText}
          </p>
        </div>
      </div>

      {turns.length === 0 && hasSavedEdit && (
        <div>
          <div className="flex items-center justify-between mb-2">
            <p className="text-sm text-paper-100/50">Current</p>
            <CopyButton text={currentText} />
          </div>
          <div className="rounded-md bg-ink-800 px-4 py-4 sm:px-5">
            <p className="font-serif leading-relaxed whitespace-pre-wrap">
              {currentText}
            </p>
          </div>
        </div>
      )}

      {turns.length > 0 && (
        <div>
          <p className="text-sm text-paper-100/50 mb-2">Tweaks</p>
          <p className="text-xs text-paper-100/40 mb-4">
            This thread resets when you refresh — only the latest version is
            saved.
          </p>
        </div>
      )}

      {turns.map((turn, i) => (
        <div
          key={i}
          className={i === turns.length - 1 ? "animate-fade-in" : undefined}
        >
          <div className="flex items-center justify-between mb-1">
            <p className="text-sm text-pen-600">
              &ldquo;{turn.instruction}&rdquo;
            </p>
            <CopyButton text={turn.resultText} />
          </div>
          <div className="rounded-md bg-ink-800 px-4 py-4 sm:px-5">
            <DiffView oldText={turn.previousText} newText={turn.resultText} />
          </div>
        </div>
      ))}
    </div>
  );
}
