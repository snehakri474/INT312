import React from "react";

export default function SkeletonCard({ compact = false }) {
  return (
    <div
      className={`animate-pulse overflow-hidden rounded-2xl bg-[#13141b] ring-1 ring-white/[0.05] ${
        compact ? "w-[175px] sm:w-[195px] shrink-0" : "w-full"
      }`}
    >
      <div className="aspect-[2/3] bg-zinc-800/70" />
      <div className="space-y-2 p-3.5">
        <div className="h-4 w-3/4 rounded bg-zinc-800" />
        <div className="h-3 w-1/2 rounded bg-zinc-800/70" />
      </div>
    </div>
  );
}
