import React, { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  ArrowLeft,
  Bookmark,
  BookmarkCheck,
  Check,
  Clock,
  Film,
  Sparkles,
  Star,
  Users,
} from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import MovieCard from "../components/MovieCard";
import MoviePoster, { getGenreGradient } from "../components/MoviePoster";
import SkeletonCard from "../components/SkeletonCard";
import StarRating from "../components/StarRating";

export default function MovieDetailsPage() {
  const { id } = useParams();
  const { isAuthenticated, refreshUser } = useAuth();
  const { showToast } = useToast();

  const [movie, setMovie] = useState(null);
  const [similar, setSimilar] = useState([]);
  const [loading, setLoading] = useState(true);
  const [savingRating, setSavingRating] = useState(false);
  const [backdropErr, setBackdropErr] = useState(false);

  const loadMovie = useCallback(async () => {
    setLoading(true);
    setBackdropErr(false);
    try {
      const [detailRes, simRes] = await Promise.all([
        api.get(`/api/movies/${id}`),
        api.get(`/api/recommendations/similar/${id}?limit=12`),
      ]);
      setMovie(detailRes.movie);
      setSimilar(simRes.similar_movies || []);
    } catch (err) {
      showToast(err.message || "Failed to load movie details.", "error");
    } finally {
      setLoading(false);
    }
  }, [id, showToast]);

  useEffect(() => {
    loadMovie();
  }, [loadMovie]);

  const handleRate = async (score) => {
    if (!isAuthenticated) {
      showToast("Sign in to rate movies and get personalized recommendations.", "info");
      return;
    }
    setSavingRating(true);
    try {
      await api.post("/api/ratings", { movie_id: Number(id), rating: score });
      setMovie((prev) => ({ ...prev, user_rating: score }));
      showToast(`Saved ${score}★ rating for ${movie?.clean_title}!`);
      refreshUser();
    } catch (err) {
      showToast(err.message || "Failed to save rating.", "error");
    } finally {
      setSavingRating(false);
    }
  };

  const handleToggleWatchlist = async () => {
    if (!isAuthenticated) {
      showToast("Sign in to manage your watchlist.", "info");
      return;
    }
    try {
      if (movie.in_watchlist) {
        await api.del(`/api/watchlist/${movie.id}`);
        setMovie((prev) => ({ ...prev, in_watchlist: false, watched: false }));
        showToast("Removed from your watchlist.", "info");
      } else {
        await api.post("/api/watchlist", { movie_id: movie.id });
        setMovie((prev) => ({ ...prev, in_watchlist: true }));
        showToast("Added to your watchlist!");
      }
    } catch (err) {
      showToast(err.message || "Could not update watchlist.", "error");
    }
  };

  const handleToggleWatched = async () => {
    if (!isAuthenticated) return;
    try {
      if (!movie.in_watchlist) {
        await api.post("/api/watchlist", { movie_id: movie.id, watched: true });
        setMovie((prev) => ({ ...prev, in_watchlist: true, watched: true }));
      } else {
        const res = await api.patch(`/api/watchlist/${movie.id}`, {
          watched: !movie.watched,
        });
        setMovie((prev) => ({ ...prev, watched: res.item.watched }));
      }
      showToast(movie.watched ? "Marked as unwatched" : "Marked as watched!");
    } catch (err) {
      showToast(err.message || "Failed to update watched status.", "error");
    }
  };

  if (loading) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
        <div className="h-96 animate-pulse rounded-3xl bg-zinc-900/70" />
      </div>
    );
  }

  if (!movie) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-24 text-center">
        <Film className="mx-auto h-12 w-12 text-zinc-600" />
        <h1 className="mt-4 font-display text-2xl font-bold text-white">Movie Not Found</h1>
        <Link
          to="/explore"
          className="mt-6 inline-flex items-center gap-2 rounded-xl bg-rose-600 px-5 py-2.5 text-sm font-semibold text-white"
        >
          Back to Explore
        </Link>
      </div>
    );
  }

  const backdropGrad = getGenreGradient(movie.genres, movie.id);

  return (
    <div className="min-h-screen bg-[#09090b] pb-20">
      {/* Backdrop Hero */}
      <section className="relative overflow-hidden border-b border-white/[0.06]">
        {movie.backdrop_url && !backdropErr ? (
          <img
            src={movie.backdrop_url}
            alt={movie.clean_title}
            onError={() => setBackdropErr(true)}
            className="absolute inset-0 h-full w-full object-cover opacity-35"
          />
        ) : (
          <div className={`absolute inset-0 bg-gradient-to-br ${backdropGrad} opacity-70`} />
        )}
        <div className="absolute inset-0 bg-gradient-to-t from-[#09090b] via-[#09090b]/80 to-[#09090b]/45" />

        <div className="relative mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8 lg:py-14">
          <Link
            to={isAuthenticated ? "/dashboard" : "/explore"}
            className="inline-flex items-center gap-1.5 text-xs font-medium text-zinc-300 hover:text-white transition-colors"
          >
            <ArrowLeft className="h-4 w-4" />
            Back
          </Link>

          <div className="mt-6 grid gap-8 md:grid-cols-12 md:items-start">
            <div className="md:col-span-4 lg:col-span-3">
              <div className="overflow-hidden rounded-3xl shadow-2xl ring-1 ring-white/15">
                <MoviePoster movie={movie} />
              </div>
            </div>

            <div className="md:col-span-8 lg:col-span-9 space-y-5">
              <div>
                <div className="flex flex-wrap items-center gap-2.5 text-xs text-zinc-300">
                  {movie.release_year && (
                    <span className="rounded-md bg-white/10 px-2.5 py-0.5 font-mono font-semibold">
                      {movie.release_year}
                    </span>
                  )}
                  {movie.runtime && (
                    <span className="inline-flex items-center gap-1 text-zinc-300">
                      <Clock className="h-3.5 w-3.5" />
                      {movie.runtime} min
                    </span>
                  )}
                  <span className="inline-flex items-center gap-1 text-amber-300 font-mono font-semibold">
                    <Star className="h-4 w-4 fill-amber-400 text-amber-400" />
                    {Number(movie.avg_rating).toFixed(2)}
                  </span>
                  <span className="inline-flex items-center gap-1 text-zinc-400">
                    <Users className="h-3.5 w-3.5" />
                    {movie.rating_count.toLocaleString()} ratings
                  </span>
                </div>

                <h1 className="mt-3 font-display text-3xl sm:text-5xl font-extrabold tracking-tight text-white">
                  {movie.clean_title}
                </h1>
                {movie.tagline && (
                  <p className="mt-2 text-base italic text-rose-300/90">“{movie.tagline}”</p>
                )}
              </div>

              {/* Genres & Tags */}
              <div className="flex flex-wrap gap-2">
                {(movie.genres || []).map((g) => (
                  <Link
                    key={g}
                    to={`/explore?genre=${encodeURIComponent(g)}`}
                    className="rounded-full border border-white/15 bg-white/[0.06] px-3.5 py-1 text-xs font-medium text-zinc-200 hover:border-rose-500/50 hover:text-white transition-colors"
                  >
                    {g}
                  </Link>
                ))}
                {(movie.top_tags || []).map((tag) => (
                  <span
                    key={tag}
                    className="rounded-full bg-violet-500/15 px-3 py-1 text-xs text-violet-200 ring-1 ring-violet-500/25"
                  >
                    #{tag}
                  </span>
                ))}
              </div>

              {/* Overview */}
              <p className="max-w-3xl text-sm sm:text-base leading-relaxed text-zinc-300">
                {movie.overview}
              </p>

              {/* Rating & Watchlist Controls */}
              <div className="flex flex-wrap items-center gap-4 pt-2">
                <div className="flex items-center gap-3 rounded-2xl border border-white/10 bg-white/[0.05] px-4 py-3 backdrop-blur-md">
                  <span className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                    {movie.user_rating ? "Your Rating" : "Rate Film"}
                  </span>
                  <StarRating
                    value={movie.user_rating || 0}
                    onChange={handleRate}
                    size="lg"
                    showValue
                  />
                  {savingRating && (
                    <span className="text-xs text-rose-400">Saving...</span>
                  )}
                </div>

                <button
                  onClick={handleToggleWatchlist}
                  className={`inline-flex items-center gap-2 rounded-2xl px-5 py-3.5 text-sm font-semibold transition-all ${
                    movie.in_watchlist
                      ? "bg-rose-600 text-white shadow-lg shadow-rose-950/40"
                      : "border border-white/15 bg-white/[0.07] text-white hover:bg-white/15"
                  }`}
                >
                  {movie.in_watchlist ? (
                    <>
                      <BookmarkCheck className="h-4 w-4" />
                      Saved in Watchlist
                    </>
                  ) : (
                    <>
                      <Bookmark className="h-4 w-4" />
                      Add to Watchlist
                    </>
                  )}
                </button>

                {isAuthenticated && (
                  <button
                    onClick={handleToggleWatched}
                    className={`inline-flex items-center gap-2 rounded-2xl px-4 py-3.5 text-sm font-semibold border transition-colors ${
                      movie.watched
                        ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
                        : "border-white/10 bg-white/[0.04] text-zinc-300 hover:bg-white/[0.08]"
                    }`}
                  >
                    <Check className="h-4 w-4" />
                    {movie.watched ? "Watched" : "Mark Watched"}
                  </button>
                )}
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Similar Movies from MapReduce */}
      <main className="mx-auto max-w-7xl px-4 pt-12 sm:px-6 lg:px-8 space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <div className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-widest text-violet-400">
              <Sparkles className="h-3.5 w-3.5" />
              MapReduce Item-Item Cosine Similarity
            </div>
            <h2 className="mt-1 font-display text-2xl font-bold text-white">
              Similar to {movie.clean_title}
            </h2>
          </div>
        </div>

        {loading ? (
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6">
            {Array.from({ length: 6 }).map((_, i) => (
              <SkeletonCard key={i} />
            ))}
          </div>
        ) : similar.length === 0 ? (
          <div className="rounded-2xl border border-white/[0.06] bg-[#12131a] p-8 text-center text-sm text-zinc-400">
            No collaborative neighbors found yet for this title.
          </div>
        ) : (
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6">
            {similar.map((sim) => (
              <MovieCard
                key={sim.id}
                movie={sim}
                badgeText={
                  sim.similarity_score > 0
                    ? `${Math.round(sim.similarity_score * 100)}% Match`
                    : "Similar Genre"
                }
                reasonText={sim.reason}
              />
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
