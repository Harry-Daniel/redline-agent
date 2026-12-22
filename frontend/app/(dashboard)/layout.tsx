"use client";

import { useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { Menu } from "lucide-react";
import { PostsProvider, usePostsContext } from "@/lib/postsContext";
import { Sidebar } from "@/components/Sidebar";

function DashboardShell({ children }: { children: React.ReactNode }) {
  const { posts } = usePostsContext();
  const pathname = usePathname();
  const router = useRouter();
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  const match = pathname.match(/^\/posts\/(\d+)/);
  const activePostId = match ? Number(match[1]) : null;

  return (
    <main className="flex h-screen bg-ink-950">
      {mobileNavOpen && (
        <div
          onClick={() => setMobileNavOpen(false)}
          className="fixed inset-0 z-30 bg-ink-950/70 md:hidden"
        />
      )}
      <Sidebar
        posts={posts}
        activePostId={activePostId}
        open={mobileNavOpen}
        onClose={() => setMobileNavOpen(false)}
        onSelectPost={(id) => {
          router.push(`/posts/${id}`);
          setMobileNavOpen(false);
        }}
        onNewDraft={() => {
          router.push("/");
          setMobileNavOpen(false);
        }}
      />
      <div className="flex-1 flex flex-col min-w-0 h-full">
        <div className="md:hidden flex items-center gap-3 border-b border-paper-100/10 px-4 py-3 shrink-0">
          <button
            onClick={() => setMobileNavOpen(true)}
            aria-label="Open menu"
            className="text-paper-100/70 hover:text-paper-100"
          >
            <Menu size={20} />
          </button>
          <span className="font-serif text-base text-paper-100">Redline</span>
        </div>
        <div className="flex-1 min-h-0 flex">{children}</div>
      </div>
    </main>
  );
}

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <PostsProvider>
      <DashboardShell>{children}</DashboardShell>
    </PostsProvider>
  );
}
