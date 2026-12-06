import React, { useRef } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";

export default function MovieRow({
  title,
  subtitle,
  action,
  children,
}) {
  const scrollerRef = useRef(null);

  const scrollByAmount = (direction) => {
    if (!scrollerRef.current) return;
    const width = scrollerRef.current.clientWidth;
    scrollerRef.current.scrollBy({
      left: direction * Math.max(300, width * 0.75),
      behavior: "smooth",
    });
  };

  return (
    <section className="space-y-4">
      <div className="flex items-end justify-between gap-4">
        <div>
          <h2 className="font-display text-xl sm:text-2xl font-bold tracking-tight text-white">
            {title}
          </h2>
          {subtitle && (
            <p className="mt-0.5 text-sm text-zinc-400">{subtitle}</p>
          )}
        </div>
        <div className="flex items-center gap-2">
          {action}
          <div className="hidden sm:flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => scrollByAmount(-1)}
              aria-label="Scroll left"
              className="rounded-full bg-white/[0.06] p-2 text-zinc-300 hover:bg-white/15 hover:text-white transition-colors"
            >
              <ChevronLeft className="h-4 w-4" />
            </button>
            <button
              type="button"
              onClick={() => scrollByAmount(1)}
              aria-label="Scroll right"
              className="rounded-full bg-white/[0.06] p-2 text-zinc-300 hover:bg-white/15 hover:text-white transition-colors"
            >
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>
        </div>
      </div>

      <div
        ref={scrollerRef}
        className="no-scrollbar flex gap-4 overflow-x-auto pb-2 pt-1 scroll-smooth"
      >
        {children}
      </div>
    </section>
  );
}
