const MAX_RESULT_LENGTH = 400;

export function truncate(text: string): string {
  return text.length > MAX_RESULT_LENGTH
    ? `${text.slice(0, MAX_RESULT_LENGTH)}… (${text.length - MAX_RESULT_LENGTH} more characters)`
    : text;
}

// One tool call in a step list: its name, arguments and (truncated) result.
// Shared by Assistant and Goal-driven mode; the caller supplies the <li>.
export function StepDetail({
  label,
  args,
  result,
}: {
  label: string;
  args: Record<string, unknown>;
  result: string;
}) {
  return (
    <>
      <p className="text-paper-100">{label}</p>
      <pre className="font-mono whitespace-pre-wrap break-words text-paper-100/60">
        {JSON.stringify(args, null, 2)}
      </pre>
      <p className="whitespace-pre-wrap break-words">→ {truncate(result)}</p>
    </>
  );
}
