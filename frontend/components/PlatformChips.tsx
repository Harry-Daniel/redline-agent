const PLATFORMS = ["X", "LinkedIn", "Instagram", "Facebook"];

export function PlatformChips({
  selected,
  onToggle,
}: {
  selected: string[];
  onToggle: (platform: string) => void;
}) {
  return (
    <div className="flex flex-wrap gap-2">
      {PLATFORMS.map((platform) => {
        const isSelected = selected.includes(platform);
        return (
          <button
            key={platform}
            type="button"
            onClick={() => onToggle(platform)}
            className={`rounded-full px-3 py-1 text-xs transition-colors ${
              isSelected
                ? "bg-pen-600 text-paper-100"
                : "bg-ink-950 text-paper-100/60 hover:text-paper-100"
            }`}
          >
            {platform}
          </button>
        );
      })}
    </div>
  );
}
