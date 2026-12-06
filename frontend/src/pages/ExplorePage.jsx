import React, { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { ChevronLeft, ChevronRight, Film, Filter, RotateCcw, Search } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import MovieCard from "../components/MovieCard";
import SkeletonCard from "../components/SkeletonCard";

export default function ExplorePage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const { isAuthenticated } = useAuth();
  const { showToast } = useToast();

  const [q, setQ] = useState(searchParams.get("q") || "");
  const [genre, setGenre] = useState(searchParams.get("genre") || "All");
  const [year, setYear] = useState(searchParams.get("year") || "");
  const [minRating, setMinRating] = useState(searchParams.get("min_rating") || "");
  const [sort, setSort] = useState(searchParams.get("sort") || "popular");
  const [page, setPage] = useState(Number(searchParams.get("page") || 1));

  const [movies, setMovies] = useState([]);
  const [genres, setGenres] = useState([]);
  const [meta, setMeta] = useState({ total: 0, pages: 1 });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get("/api/movies/genres")
      .then((res) => setGenres(res.genres || []))
      .catch(() => {});
  }, []);

  // Sync URL query params into state when navigating from navbar/genre pills
  useEffect(() => {
    setQ(searchParams.get("q") || "");
    setGenre(searchParams.get("genre") || "All");
    setYear(searchParams.get("year") || "");
    setMinRating(searchParams.get("min_rating") || "");
    setSort(searchParams.get("sort") || "popular");
    setPage(Number(searchParams.get("page") || 1));
  }, [searchParams]);

  const fetchMovies = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (q.trim()) params.set("q", q.trim());
      if (genre && genre !== "All") params.set("genre", genre);
      if (year.trim()) params.set("year", year.trim());
      if (minRating) params.set("min_rating", minRating);
      params.set("sort", sort);
      params.set("page", String(page));
      params.set("per_page", "24");

      const data = await api.get(`/api/movies/search?${params.toString()}`);
      setMovies(data.movies || []);
      setMeta({ total: data.total || 0, pages: Math.max(1, data.pages || 1) });
    } catch (err) {
      showToast(err.message || "Search failed.", "error");
    } finally {
      setLoading(false);
    }
  }, [q, genre, year, minRating, sort, page, showToast]);

  useEffect(() => {
    const timer = setTimeout(() => {
      fetchMovies();
    }, 220);
    return () => clearTimeout(timer);
  }, [fetchMovies]);

  const updateFilter = (key, value) => {
    const next = new URLSearchParams(searchParams);
    if (value && value !== "All") {
      next.set(key, value);
    } else {
      next.delete(key);
    }
    if (key !== "page") next.set("page", "1");
    setSearchParams(next);
  };

  const resetFilters = () => {
    setSearchParams({});
  };

  const handleToggleWatchlist = async (movie) => {
    if (!isAuthenticated) {
      showToast("Sign in to save movies to your watchlist.", "info");
      return;
    }
    try {
      if (movie.in_watchlist) {
        await api.del(`/api/watchlist/${movie.id}`);
        showToast(`Removed "${movie.clean_title}" from watchlist`, "info");
      } else {
        await api.post("/api/watchlist", { movie_id: movie.id });
        showToast(`Added "${movie.clean_title}" to watchlist`);
      }
      fetchMovies();
    } catch (err) {
      showToast(err.message || "Watchlist update failed.", "error");
    }
  };

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8 space-y-8">
      {/* Header */}
      <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="font-display text-3xl font-bold text-white">Explore Catalog</h1>
          <p className="mt-1 text-sm text-zinc-400">
            Search and filter across {meta.total.toLocaleString()} matching films in MovieLens 25M
          </p>
        </div>

        {(q || genre !== "All" || year || minRating || sort !== "popular") && (
          <button
            onClick={resetFilters}
            className="inline-flex items-center gap-1.5 self-start rounded-xl border border-white/10 bg-white/[0.04] px-3.5 py-2 text-xs font-medium text-zinc-300 hover:bg-white/10 hover:text-white transition-colors"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Reset Filters
          </button>
        )}
      </div>

      {/* Filter Bar */}
      <div className="grid gap-3 rounded-2xl border border-white/[0.07] bg-[#12131a] p-4 sm:grid-cols-2 lg:grid-cols-12">
        <div className="relative lg:col-span-4">
          <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-zinc-500" />
          <input
            type="text"
            value={q}
            onChange={(e) => updateFilter("q", e.target.value)}
            placeholder="Search by title or theme tag..."
            className="w-full rounded-xl border border-white/10 bg-white/[0.04] py-2.5 pl-10 pr-4 text-sm text-white placeholder-zinc-500 focus:border-rose-500 focus:outline-none"
          />
        </div>

        <div className="lg:col-span-2">
          <select
            value={genre}
            onChange={(e) => updateFilter("genre", e.target.value)}
            className="w-full rounded-xl border border-white/10 bg-[#181922] px-3.5 py-2.5 text-sm text-zinc-200 focus:border-rose-500 focus:outline-none"
          >
            <option value="All">All Genres</option>
            {genres.map((g) => (
              <option key={g.name} value={g.name}>
                {g.name} ({g.count.toLocaleString()})
              </option>
            ))}
          </select>
        </div>

        <div className="lg:col-span-2">
          <input
            type="number"
            min="1900"
            max="2026"
            value={year}
            onChange={(e) => updateFilter("year", e.target.value)}
            placeholder="Year (e.g. 2014)"
            className="w-full rounded-xl border border-white/10 bg-white/[0.04] px-3.5 py-2.5 text-sm text-white placeholder-zinc-500 focus:border-rose-500 focus:outline-none"
          />
        </div>

        <div className="lg:col-span-2">
          <select
            value={minRating}
            onChange={(e) => updateFilter("min_rating", e.target.value)}
            className="w-full rounded-xl border border-white/10 bg-[#181922] px-3.5 py-2.5 text-sm text-zinc-200 focus:border-rose-500 focus:outline-none"
          >
            <option value="">Any Rating</option>
            <option value="4.2">4.2★ & above</option>
            <option value="3.8">3.8★ & above</option>
            <option value="3.5">3.5★ & above</option>
            <option value="3.0">3.0★ & above</option>
          </select>
        </div>

        <div className="lg:col-span-2">
          <select
            value={sort}
            onChange={(e) => updateFilter("sort", e.target.value)}
            className="w-full rounded-xl border border-white/10 bg-[#181922] px-3.5 py-2.5 text-sm text-zinc-200 focus:border-rose-500 focus:outline-none"
          >
            <option value="popular">Most Popular</option>
            <option value="top_rated">Top Rated</option>
            <option value="most_rated">Most Votes</option>
            <option value="newest">Newest Releases</option>
            <option value="title">Title (A–Z)</option>
          </select>
        </div>
      </div>

      {/* Results Grid */}
      {loading ? (
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6">
          {Array.from({ length: 12 }).map((_, i) => (
            <SkeletonCard key={i} />
          ))}
        </div>
      ) : movies.length === 0 ? (
        <div className="rounded-3xl border border-white/[0.07] bg-[#12131a] py-20 text-center px-4">
          <Filter className="mx-auto h-10 w-10 text-zinc-600" />
          <h2 className="mt-4 font-display text-xl font-bold text-white">
            No matching movies found
          </h2>
          <p className="mt-1 text-sm text-zinc-400">
            Try clearing one of your filters or broadening your title query.
          </p>
          <button
            onClick={resetFilters}
            className="mt-5 inline-flex items-center gap-2 rounded-xl bg-rose-600 px-5 py-2.5 text-sm font-semibold text-white"
          >
            Clear All Filters
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6">
          {movies.map((m) => (
            <MovieCard
              key={m.id}
              movie={m}
              onToggleWatchlist={isAuthenticated ? handleToggleWatchlist : undefined}
            />
          ))}
        </div>
      )}

      {/* Pagination */}
      {meta.pages > 1 && (
        <div className="flex items-center justify-center gap-3 pt-4">
          <button
            disabled={page <= 1}
            onClick={() => updateFilter("page", String(page - 1))}
            className="inline-flex items-center gap-1 rounded-xl border border-white/10 bg-white/[0.05] px-4 py-2 text-xs font-semibold text-zinc-200 hover:bg-white/10 disabled:opacity-40"
          >
            <ChevronLeft className="h-4 w-4" />
            Prev
          </button>
          <span className="font-mono text-xs text-zinc-400">
            Page <strong className="text-white">{page}</strong> of{" "}
            <strong className="text-white">{meta.pages.toLocaleString()}</strong>
          </span>
          <button
            disabled={page >= meta.pages}
            onClick={() => updateFilter("page", String(page + 1))}
            className="inline-flex items-center gap-1 rounded-xl border border-white/10 bg-white/[0.05] px-4 py-2 text-xs font-semibold text-zinc-200 hover:bg-white/10 disabled:opacity-40"
          >
            Next
            <ChevronRight className="h-4 w-4" />
          </button>
        </div>
      )}
    </div>
  );
}
