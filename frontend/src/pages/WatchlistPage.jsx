import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Bookmark, Check, Compass, Eye, Trash2 } from "lucide-react";
import { api } from "../api/client";
import { useToast } from "../context/ToastContext";
import MoviePoster from "../components/MoviePoster";
import SkeletonCard from "../components/SkeletonCard";

export default function WatchlistPage() {
  const { showToast } = useToast();
  const [items, setItems] = useState([]);
  const [stats, setStats] = useState({ total: 0, watched: 0, unwatched: 0 });
  const [filter, setFilter] = useState("all");
  const [loading, setLoading] = useState(true);

  const loadWatchlist = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.get("/api/watchlist");
      setItems(data.watchlist || []);
      setStats(data.stats || { total: 0, watched: 0, unwatched: 0 });
    } catch (err) {
      showToast(err.message || "Failed to load watchlist.", "error");
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    loadWatchlist();
  }, [loadWatchlist]);

  const handleToggleWatched = async (movieId, currentWatched) => {
    try {
      await api.patch(`/api/watchlist/${movieId}`, { watched: !currentWatched });
      showToast(!currentWatched ? "Marked as watched!" : "Moved back to To Watch");
      await loadWatchlist();
    } catch (err) {
      showToast(err.message || "Failed to update item.", "error");
    }
  };

  const handleRemove = async (movieId, title) => {
    try {
      await api.del(`/api/watchlist/${movieId}`);
      showToast(`Removed "${title}" from watchlist`, "info");
      await loadWatchlist();
    } catch (err) {
      showToast(err.message || "Failed to remove item.", "error");
    }
  };

  const filtered = items.filter((item) => {
    if (filter === "watched") return item.watched;
    if (filter === "unwatched") return !item.watched;
    return true;
  });

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8 space-y-8">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="font-display text-3xl font-bold text-white">My Watchlist</h1>
          <p className="mt-1 text-sm text-zinc-400">
            Track movies you plan to watch and check them off once screened.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {[
            { key: "all", label: `All (${stats.total})` },
            { key: "unwatched", label: `To Watch (${stats.unwatched})` },
            { key: "watched", label: `Watched (${stats.watched})` },
          ].map((tab) => (
            <button
              key={tab.key}
              onClick={() => setFilter(tab.key)}
              className={`rounded-xl px-4 py-2 text-xs font-semibold transition-colors ${
                filter === tab.key
                  ? "bg-rose-600 text-white"
                  : "bg-white/[0.05] text-zinc-300 hover:bg-white/10"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      {loading ? (
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
          {Array.from({ length: 5 }).map((_, i) => (
            <SkeletonCard key={i} />
          ))}
        </div>
      ) : filtered.length === 0 ? (
        <div className="rounded-3xl border border-white/[0.07] bg-[#12131a] py-20 text-center px-4">
          <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-rose-500/15 text-rose-400">
            <Bookmark className="h-7 w-7" />
          </div>
          <h2 className="mt-4 font-display text-xl font-bold text-white">
            {items.length === 0 ? "Your watchlist is empty" : "No films in this view"}
          </h2>
          <p className="mt-1.5 text-sm text-zinc-400 max-w-md mx-auto">
            {items.length === 0
              ? "Save movies from your personalized recommendations or the Explore catalog to keep track of what to watch next."
              : "Switch tabs above or explore more films to add to your queue."}
          </p>
          <Link
            to="/explore"
            className="mt-6 inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-rose-600 to-violet-600 px-5 py-2.5 text-sm font-semibold text-white"
          >
            <Compass className="h-4 w-4" />
            Discover Movies
          </Link>
        </div>
      ) : (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {filtered.map((item) => {
            const m = item.movie;
            if (!m) return null;
            return (
              <div
                key={item.id}
                className="flex gap-4 rounded-2xl border border-white/[0.07] bg-[#12131a] p-4 transition-colors hover:border-white/15"
              >
                <Link
                  to={`/movie/${m.id}`}
                  className="w-24 shrink-0 overflow-hidden rounded-xl ring-1 ring-white/10"
                >
                  <MoviePoster movie={m} />
                </Link>
                <div className="flex flex-1 flex-col justify-between min-w-0">
                  <div>
                    <div className="flex items-start justify-between gap-2">
                      <Link
                        to={`/movie/${m.id}`}
                        className="font-display text-base font-bold text-white hover:text-rose-400 line-clamp-1"
                      >
                        {m.clean_title}
                      </Link>
                      {item.watched && (
                        <span className="shrink-0 rounded-full bg-emerald-500/15 px-2 py-0.5 text-[10px] font-semibold text-emerald-300">
                          Watched
                        </span>
                      )}
                    </div>
                    <p className="mt-1 text-xs text-zinc-400">
                      {m.release_year || "—"} · {(m.genres || []).slice(0, 2).join(", ")}
                    </p>
                    <p className="mt-1 font-mono text-xs text-amber-300">
                      ★ {Number(m.avg_rating || 0).toFixed(2)} avg
                    </p>
                  </div>

                  <div className="mt-3 flex items-center gap-2">
                    <button
                      onClick={() => handleToggleWatched(m.id, item.watched)}
                      className={`inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
                        item.watched
                          ? "bg-emerald-500/15 text-emerald-300 hover:bg-emerald-500/25"
                          : "bg-white/[0.07] text-zinc-200 hover:bg-white/15"
                      }`}
                    >
                      {item.watched ? (
                        <>
                          <Check className="h-3.5 w-3.5" />
                          Watched
                        </>
                      ) : (
                        <>
                          <Eye className="h-3.5 w-3.5" />
                          Mark Watched
                        </>
                      )}
                    </button>

                    <button
                      onClick={() => handleRemove(m.id, m.clean_title)}
                      aria-label="Remove from watchlist"
                      className="rounded-lg bg-white/[0.05] p-1.5 text-zinc-400 hover:bg-rose-500/20 hover:text-rose-400 transition-colors"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
