import type { Post } from "@/lib/types";
import { relativeTime } from "@/lib/relativeTime";
import { StatusBadge } from "./StatusBadge";

export function PostListItem({
  post,
  active,
  onSelect,
}: {
  post: Post;
  active: boolean;
  onSelect: () => void;
}) {
  const preview = post.original_text.trim().slice(0, 64) || "Untitled draft";

  return (
    <button
      onClick={onSelect}
      className={`w-full text-left rounded-md px-3 py-2 transition-colors ${
        active
          ? "bg-pen-600/20 text-paper-100"
          : "text-paper-100/70 hover:bg-ink-950/40 hover:text-paper-100"
      }`}
    >
      <p className="text-sm truncate">{preview}</p>
      <div className="mt-1 flex items-center justify-between">
        <StatusBadge status={post.status} />
        <span className="text-xs text-paper-100/40">
          {relativeTime(post.updated_at)}
        </span>
      </div>
    </button>
  );
}
