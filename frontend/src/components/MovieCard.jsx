import React from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import { Bookmark, BookmarkCheck, Sparkles, Star } from "lucide-react";
import MoviePoster from "./MoviePoster";

export default function MovieCard({
  movie,
  badgeText,
  reasonText,
  predictedRating,
  onToggleWatchlist,
  compact = false,
}) {
  if (!movie) return null;
  const movieId = movie.id || movie.movie_id;
  const inWatchlist = Boolean(movie.in_watchlist);

  return (
    <motion.div
      whileHover={{ y: -4 }}
      transition={{ duration: 0.2 }}
      className={`group relative flex flex-col overflow-hidden rounded-2xl bg-[#13141b] ring-1 ring-white/[0.06] transition-all duration-300 hover:ring-rose-500/40 hover:shadow-xl hover:shadow-rose-950/20 ${
        compact ? "w-[175px] sm:w-[195px] shrink-0" : "w-full"
      }`}
    >
      <Link to={`/movie/${movieId}`} className="relative block overflow-hidden">
        <MoviePoster movie={movie} />

        {/* Top badges */}
        <div className="absolute top-2.5 left-2.5 right-2.5 flex items-start justify-between gap-2">
          {predictedRating ? (
            <span className="inline-flex items-center gap-1 rounded-full bg-gradient-to-r from-rose-600/95 to-violet-600/95 px-2.5 py-0.5 text-[11px] font-semibold text-white shadow-lg backdrop-blur-sm">
              <Sparkles className="h-3 w-3" />
              {Number(predictedRating).toFixed(1)}★ Match
            </span>
          ) : badgeText ? (
            <span className="rounded-full bg-black/70 px-2.5 py-0.5 text-[11px] font-medium text-zinc-200 backdrop-blur-md">
              {badgeText}
            </span>
          ) : (
            <span />
          )}

          {onToggleWatchlist && (
            <button
              type="button"
              onClick={(e) => {
                e.preventDefault();
                e.stopPropagation();
                onToggleWatchlist(movie);
              }}
              aria-label={inWatchlist ? "Remove from watchlist" : "Add to watchlist"}
              className={`rounded-full p-1.5 backdrop-blur-md transition-colors ${
                inWatchlist
                  ? "bg-rose-600 text-white"
                  : "bg-black/60 text-zinc-300 hover:bg-rose-600 hover:text-white"
              }`}
            >
              {inWatchlist ? (
                <BookmarkCheck className="h-3.5 w-3.5" />
              ) : (
                <Bookmark className="h-3.5 w-3.5" />
              )}
            </button>
          )}
        </div>

        {/* Bottom rating pill */}
        <div className="absolute bottom-2.5 left-2.5 flex items-center gap-1.5 rounded-lg bg-black/70 px-2 py-0.5 text-xs font-medium text-white backdrop-blur-md">
          <Star className="h-3 w-3 fill-amber-400 text-amber-400" />
          <span className="font-mono">{Number(movie.avg_rating || 0).toFixed(1)}</span>
          {movie.release_year && (
            <span className="text-zinc-400">· {movie.release_year}</span>
          )}
        </div>
      </Link>

      <div className="flex flex-1 flex-col justify-between p-3.5">
        <div>
          <Link
            to={`/movie/${movieId}`}
            className="font-display text-sm font-semibold leading-snug text-zinc-100 transition-colors group-hover:text-rose-400 line-clamp-1"
            title={movie.clean_title || movie.title}
          >
            {movie.clean_title || movie.title}
          </Link>

          <p className="mt-1 text-xs text-zinc-400 line-clamp-1">
            {(movie.genres || []).slice(0, 3).join(" · ") || "Cinema"}
          </p>
        </div>

        {reasonText && (
          <p className="mt-2.5 rounded-lg bg-white/[0.04] px-2.5 py-1.5 text-[11px] leading-relaxed text-zinc-300 line-clamp-2">
            {reasonText}
          </p>
        )}
      </div>
    </motion.div>
  );
}
