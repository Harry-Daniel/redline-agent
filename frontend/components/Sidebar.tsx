import { Plus, X } from "lucide-react";
import type { Post, PostStatus } from "@/lib/types";
import { PostListItem } from "./PostListItem";

const GROUPS: { status: PostStatus; label: string }[] = [
  { status: "unconfirmed", label: "Unconfirmed" },
  { status: "publishing", label: "Publishing" },
  { status: "draft", label: "Draft" },
  { status: "scheduled", label: "Scheduled" },
  { status: "posted", label: "Posted" },
  { status: "failed", label: "Failed" },
];

export function Sidebar({
  posts,
  activePostId,
  open,
  onClose,
  onSelectPost,
  onNewDraft,
}: {
  posts: Post[];
  activePostId: number | null;
  open: boolean;
  onClose: () => void;
  onSelectPost: (id: number) => void;
  onNewDraft: () => void;
}) {
  return (
    <aside
      className={`fixed inset-y-0 left-0 z-40 w-72 max-w-[85vw] shrink-0 bg-ink-800 flex flex-col h-full transform transition-transform duration-200 ease-out md:static md:z-auto md:translate-x-0 ${
        open ? "translate-x-0" : "-translate-x-full"
      }`}
    >
      <div className="p-4">
        <div className="flex items-center justify-between mb-4">
          <h1 className="font-serif text-lg text-paper-100">Redline</h1>
          <button
            onClick={onClose}
            aria-label="Close menu"
            className="md:hidden text-paper-100/60 hover:text-paper-100"
          >
            <X size={18} />
          </button>
        </div>
        <button
          onClick={onNewDraft}
          className="w-full flex items-center gap-2 rounded-md border border-paper-100/20 px-3 py-2 text-sm text-paper-100/80 hover:border-pen-600 hover:text-paper-100 transition-colors"
        >
          <Plus size={16} />
          New draft
        </button>
      </div>

      <nav className="flex-1 overflow-y-auto px-2 pb-4 space-y-4">
        {GROUPS.map(({ status, label }) => {
          const group = posts.filter((p) => p.status === status);
          return (
            <div key={status}>
              <p className="px-3 pb-1 text-xs text-paper-100/40">
                {label} ({group.length})
              </p>
              <div className="space-y-0.5">
                {group.map((post) => (
                  <PostListItem
                    key={post.id}
                    post={post}
                    active={post.id === activePostId}
                    onSelect={() => onSelectPost(post.id)}
                  />
                ))}
              </div>
            </div>
          );
        })}
      </nav>
    </aside>
  );
}
