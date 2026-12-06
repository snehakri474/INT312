import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { BarChart3, Bookmark, Film, Star, Trash2, User } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import MoviePoster from "../components/MoviePoster";
import StarRating from "../components/StarRating";

export default function ProfilePage() {
  const { user, refreshUser } = useAuth();
  const { showToast } = useToast();

  const [overview, setOverview] = useState(null);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);

  const loadProfile = useCallback(async () => {
    setLoading(true);
    try {
      const [ovRes, histRes] = await Promise.all([
        api.get("/api/analytics/overview"),
        api.get("/api/ratings/history?per_page=30"),
      ]);
      setOverview(ovRes);
      setHistory(histRes.ratings || []);
    } catch (err) {
      showToast(err.message || "Failed to load profile.", "error");
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    loadProfile();
  }, [loadProfile]);

  const handleUpdateRating = async (movieId, score) => {
    try {
      await api.post("/api/ratings", { movie_id: movieId, rating: score });
      showToast(`Updated rating to ${score}★`);
      await Promise.all([loadProfile(), refreshUser()]);
    } catch (err) {
      showToast(err.message || "Could not update rating.", "error");
    }
  };

  const handleDeleteRating = async (movieId, title) => {
    try {
      await api.del(`/api/ratings/${movieId}`);
      showToast(`Removed rating for "${title}"`, "info");
      await Promise.all([loadProfile(), refreshUser()]);
    } catch (err) {
      showToast(err.message || "Failed to delete rating.", "error");
    }
  };

  const uStats = overview?.user_stats || {};

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8 space-y-8">
      {/* User Header Card */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-6 rounded-3xl border border-white/[0.08] bg-gradient-to-br from-[#14151e] to-[#0e0f15] p-7">
        <div className="flex items-center gap-5">
          <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-gradient-to-br from-rose-600 to-violet-600 font-display text-2xl font-bold text-white uppercase shadow-xl">
            {user?.username?.slice(0, 2) || <User />}
          </div>
          <div>
            <h1 className="font-display text-2xl sm:text-3xl font-bold text-white">
              {user?.display_name || user?.username}
            </h1>
            <p className="text-sm text-zinc-400">
              @{user?.username} · {user?.email}
            </p>
            {user?.created_at && (
              <p className="mt-1 text-xs text-zinc-500">
                Member since {new Date(user.created_at).toLocaleDateString()}
              </p>
            )}
          </div>
        </div>

        <Link
          to="/analytics"
          className="inline-flex items-center gap-2 self-start rounded-xl bg-white/[0.07] px-4 py-2.5 text-xs font-semibold text-white hover:bg-white/15 transition-colors"
        >
          <BarChart3 className="h-4 w-4 text-rose-400" />
          Open Full Analytics
        </Link>
      </div>

      {/* Stat Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[
          {
            label: "Total Movies Rated",
            value: uStats.total_rated ?? 0,
            icon: Film,
            accent: "text-rose-400",
          },
          {
            label: "Average Rating Given",
            value: uStats.avg_rating_given ? `${uStats.avg_rating_given}★` : "—",
            icon: Star,
            accent: "text-amber-400",
          },
          {
            label: "Watchlist Saved",
            value: uStats.watchlist_total ?? 0,
            icon: Bookmark,
            accent: "text-violet-400",
          },
          {
            label: "Watchlist Watched",
            value: uStats.watchlist_watched ?? 0,
            icon: User,
            accent: "text-emerald-400",
          },
        ].map(({ label, value, icon: Icon, accent }) => (
          <div
            key={label}
            className="rounded-2xl border border-white/[0.07] bg-[#12131a] p-5"
          >
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-zinc-400">{label}</span>
              <Icon className={`h-4 w-4 ${accent}`} />
            </div>
            <p className="mt-2 font-display text-2xl font-bold text-white">{value}</p>
          </div>
        ))}
      </div>

      {/* Favorite Genres */}
      <section className="rounded-2xl border border-white/[0.07] bg-[#12131a] p-6">
        <h2 className="font-display text-lg font-bold text-white">Favorite Genres</h2>
        {uStats.favorite_genres?.length > 0 ? (
          <div className="mt-4 flex flex-wrap gap-2.5">
            {uStats.favorite_genres.map((g) => (
              <Link
                key={g.genre}
                to={`/explore?genre=${encodeURIComponent(g.genre)}`}
                className="flex items-center gap-2 rounded-xl border border-white/10 bg-white/[0.04] px-4 py-2 text-xs hover:border-rose-500/40 transition-colors"
              >
                <span className="font-semibold text-white">{g.genre}</span>
                <span className="text-zinc-400">{g.count} rated</span>
                <span className="font-mono text-amber-300">{g.avg_rating}★</span>
              </Link>
            ))}
          </div>
        ) : (
          <p className="mt-2 text-sm text-zinc-400">
            Rate a few movies to reveal your top genre affinities.
          </p>
        )}
      </section>

      {/* Rating History */}
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="font-display text-xl font-bold text-white">Rating History</h2>
          <span className="text-xs text-zinc-400">{history.length} entries</span>
        </div>

        {loading ? (
          <div className="space-y-3">
            {Array.from({ length: 4 }).map((_, i) => (
              <div key={i} className="h-20 animate-pulse rounded-2xl bg-zinc-900/70" />
            ))}
          </div>
        ) : history.length === 0 ? (
          <div className="rounded-2xl border border-white/[0.07] bg-[#12131a] p-10 text-center">
            <p className="text-sm text-zinc-400">
              You have not rated any movies yet.
            </p>
            <Link
              to="/explore"
              className="mt-4 inline-flex items-center gap-2 rounded-xl bg-rose-600 px-4 py-2 text-xs font-semibold text-white"
            >
              Browse Movies to Rate
            </Link>
          </div>
        ) : (
          <div className="space-y-3">
            {history.map((item) => {
              const m = item.movie;
              if (!m) return null;
              return (
                <div
                  key={item.id}
                  className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 rounded-2xl border border-white/[0.07] bg-[#12131a] p-4"
                >
                  <div className="flex items-center gap-4">
                    <Link
                      to={`/movie/${m.id}`}
                      className="w-12 shrink-0 overflow-hidden rounded-lg ring-1 ring-white/10"
                    >
                      <MoviePoster movie={m} showTitleOverlay />
                    </Link>
                    <div>
                      <Link
                        to={`/movie/${m.id}`}
                        className="font-display text-base font-semibold text-white hover:text-rose-400"
                      >
                        {m.clean_title}
                      </Link>
                      <p className="text-xs text-zinc-400">
                        {m.release_year || "—"} · {(m.genres || []).slice(0, 3).join(", ")} ·{" "}
                        <span className="text-zinc-500">
                          Rated {new Date(item.updated_at).toLocaleDateString()}
                        </span>
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center justify-between sm:justify-end gap-4">
                    <StarRating
                      value={item.rating}
                      onChange={(score) => handleUpdateRating(m.id, score)}
                      showValue
                    />
                    <button
                      onClick={() => handleDeleteRating(m.id, m.clean_title)}
                      aria-label="Delete rating"
                      className="rounded-lg p-1.5 text-zinc-500 hover:bg-rose-500/15 hover:text-rose-400 transition-colors"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
