import type { PostStatus } from "@/lib/types";

const LABEL: Record<PostStatus, string> = {
  draft: "Draft",
  scheduled: "Scheduled",
  publishing: "Publishing",
  unconfirmed: "Unconfirmed",
  posted: "Posted",
  failed: "Failed",
};

const DOT: Record<PostStatus, string> = {
  draft: "bg-paper-100/40",
  scheduled: "bg-pen-600",
  publishing: "bg-amber-500/50",
  unconfirmed: "bg-amber-500",
  posted: "bg-moss-500",
  failed: "bg-redline-500",
};

export function StatusBadge({ status }: { status: PostStatus }) {
  return (
    <span className="inline-flex items-center gap-1.5 text-xs text-paper-100/70">
      <span className={`h-1.5 w-1.5 rounded-full ${DOT[status]}`} />
      {LABEL[status]}
    </span>
  );
}
