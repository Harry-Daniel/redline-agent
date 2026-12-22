import { diffWords } from "diff";

export function DiffView({
  oldText,
  newText,
}: {
  oldText: string;
  newText: string;
}) {
  const parts = diffWords(oldText, newText);

  return (
    <p className="font-serif leading-relaxed whitespace-pre-wrap">
      {parts.map((part, i) => {
        if (part.added) {
          return (
            <span
              key={i}
              className="text-moss-500 underline decoration-moss-500 underline-offset-2"
            >
              {part.value}
            </span>
          );
        }
        if (part.removed) {
          return (
            <span key={i} className="text-redline-500 line-through">
              {part.value}
            </span>
          );
        }
        return <span key={i}>{part.value}</span>;
      })}
    </p>
  );
}
