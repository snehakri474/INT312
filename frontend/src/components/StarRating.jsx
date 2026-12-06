import React from "react";
import { Star } from "lucide-react";

export default function StarRating({
  value = 0,
  onChange,
  size = "md",
  readonly = false,
  showValue = false,
}) {
  const [hover, setHover] = React.useState(0);
  const stars = [1, 2, 3, 4, 5];
  const iconSize =
    size === "sm" ? "w-3.5 h-3.5" : size === "lg" ? "w-6 h-6" : "w-4 h-4";
  const activeVal = hover || value || 0;

  return (
    <div className="inline-flex items-center gap-1">
      <div
        className="inline-flex items-center gap-0.5"
        onMouseLeave={() => !readonly && setHover(0)}
      >
        {stars.map((star) => {
          const filled = activeVal >= star - 0.25;
          return (
            <button
              key={star}
              type="button"
              disabled={readonly}
              onClick={(e) => {
                if (readonly || !onChange) return;
                e.preventDefault();
                e.stopPropagation();
                onChange(star);
              }}
              onMouseEnter={() => !readonly && setHover(star)}
              aria-label={`Rate ${star} stars`}
              className={`transition-transform duration-150 ${
                readonly
                  ? "cursor-default"
                  : "cursor-pointer hover:scale-115 active:scale-95"
              }`}
            >
              <Star
                className={`${iconSize} transition-colors ${
                  filled
                    ? "fill-amber-400 text-amber-400"
                    : "fill-transparent text-zinc-600 hover:text-zinc-400"
                }`}
              />
            </button>
          );
        })}
      </div>
      {showValue && value > 0 && (
        <span className="ml-1.5 font-mono text-xs font-medium text-amber-300">
          {Number(value).toFixed(1)}
        </span>
      )}
    </div>
  );
}
