import React, { useEffect, useState } from "react";
import { Film } from "lucide-react";

const GENRE_PALETTES = {
  "Sci-Fi": "from-violet-950 via-indigo-900 to-slate-950",
  Action: "from-rose-950 via-red-900 to-zinc-950",
  Thriller: "from-slate-900 via-zinc-900 to-rose-950",
  Drama: "from-amber-950 via-stone-900 to-zinc-950",
  Comedy: "from-fuchsia-950 via-purple-900 to-zinc-950",
  Romance: "from-pink-950 via-rose-900 to-zinc-950",
  Horror: "from-red-950 via-neutral-950 to-black",
  Animation: "from-cyan-950 via-indigo-900 to-zinc-950",
  Adventure: "from-emerald-950 via-teal-900 to-zinc-950",
  Fantasy: "from-purple-950 via-violet-900 to-slate-950",
  Crime: "from-zinc-900 via-stone-950 to-red-950",
  Mystery: "from-indigo-950 via-slate-900 to-zinc-950",
  Documentary: "from-teal-950 via-slate-900 to-zinc-950",
};

const FALLBACK_GRADIENTS = [
  "from-rose-950 via-zinc-900 to-slate-950",
  "from-violet-950 via-zinc-900 to-neutral-950",
  "from-indigo-950 via-slate-900 to-zinc-950",
  "from-fuchsia-950 via-stone-900 to-zinc-950",
];

export function getGenreGradient(genres = [], movieId = 1) {
  for (const g of genres) {
    if (GENRE_PALETTES[g]) return GENRE_PALETTES[g];
  }
  return FALLBACK_GRADIENTS[Math.abs(movieId) % FALLBACK_GRADIENTS.length];
}

export default function MoviePoster({
  movie,
  className = "",
  aspect = "aspect-[2/3]",
  showTitleOverlay = false,
}) {
  const [imgError, setImgError] = useState(false);
  const posterUrl = !imgError ? movie?.poster_url : null;

  useEffect(() => {
    setImgError(false);
  }, [movie?.poster_url]);
  const title = movie?.clean_title || movie?.title || "Untitled";
  const genres = movie?.genres || [];
  const gradient = getGenreGradient(genres, movie?.id || 1);

  if (posterUrl) {
    return (
      <div className={`relative overflow-hidden bg-zinc-900 ${aspect} ${className}`}>
        <img
          src={posterUrl}
          alt={title}
          loading="lazy"
          onError={() => setImgError(true)}
          className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-105"
        />
        <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-black/75 via-transparent to-black/20" />
      </div>
    );
  }

  // Deterministic, editorial cinema poster artwork when TMDB image is unavailable
  return (
    <div
      className={`relative overflow-hidden bg-gradient-to-br ${gradient} ${aspect} ${className}`}
    >
      {/* Subtle light beam & film grain accents */}
      <div className="pointer-events-none absolute -top-12 -right-12 h-40 w-40 rounded-full bg-white/[0.06] blur-2xl" />
      <div className="pointer-events-none absolute -bottom-10 -left-10 h-36 w-36 rounded-full bg-rose-500/15 blur-2xl" />
      <div
        className="pointer-events-none absolute inset-0 opacity-20"
        style={{
          backgroundImage:
            "radial-gradient(rgba(255,255,255,0.16) 1px, transparent 1px)",
          backgroundSize: "18px 18px",
        }}
      />

      <div className="relative flex h-full w-full flex-col justify-between p-4">
        <div className="flex items-center justify-between text-[11px] font-medium uppercase tracking-widest text-white/60">
          <span className="flex items-center gap-1.5">
            <Film className="h-3.5 w-3.5 text-rose-400/90" />
            {genres[0] || "Cinema"}
          </span>
          {movie?.release_year && (
            <span className="font-mono text-white/70">{movie.release_year}</span>
          )}
        </div>

        <div className="my-auto py-2">
          <p className="font-display text-lg font-bold leading-snug tracking-tight text-white drop-shadow-sm line-clamp-3">
            {title}
          </p>
          {movie?.top_tags?.length > 0 && (
            <p className="mt-2 text-[11px] font-medium text-white/55 line-clamp-1">
              {movie.top_tags.slice(0, 2).join(" · ")}
            </p>
          )}
        </div>

        {showTitleOverlay ? (
          <div className="h-2" />
        ) : (
          <div className="flex items-center justify-between border-t border-white/10 pt-2.5 text-[11px] text-white/65">
            <span className="truncate">{genres.slice(0, 2).join(" • ") || "Feature"}</span>
            {movie?.avg_rating > 0 && (
              <span className="font-mono font-semibold text-amber-300">
                ★ {Number(movie.avg_rating).toFixed(1)}
              </span>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
