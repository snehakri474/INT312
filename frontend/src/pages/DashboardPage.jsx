import React, { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import {
  ArrowRight,
  Bookmark,
  BookmarkCheck,
  Compass,
  RefreshCw,
  Sparkles,
  Star,
} from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import MovieCard from "../components/MovieCard";
import MoviePoster, { getGenreGradient } from "../components/MoviePoster";
import MovieRow from "../components/MovieRow";
import SkeletonCard from "../components/SkeletonCard";
import StarRating from "../components/StarRating";

export default function DashboardPage() {
  const { user, refreshUser } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [recommendations, setRecommendations] = useState([]);
  const [becauseShelf, setBecauseShelf] = useState({ anchor_movie: null, items: [] });
  const [landing, setLanding] = useState({ trending: [], top_rated: [] });
  const [recentRatings, setRecentRatings] = useState([]);
  const [genres, setGenres] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [heroBackdropErr, setHeroBackdropErr] = useState(false);

  const loadDashboard = useCallback(async () => {
    if (!user?.id) return;
    setLoading(true);
    try {
      const [recRes, landRes, histRes, genreRes] = await Promise.all([
        api.get(`/api/recommendations/${user.id}?limit=20`),
        api.get("/api/movies/landing"),
        api.get("/api/ratings/history?per_page=10"),
        api.get("/api/movies/genres"),
      ]);
      setRecommendations(recRes.recommendations || []);
      setBecauseShelf(recRes.because_you_watched || { anchor_movie: null, items: [] });
      setLanding({
        trending: landRes.trending || [],
        top_rated: landRes.top_rated || [],
      });
      setRecentRatings(histRes.ratings || []);
      setGenres((genreRes.genres || []).slice(0, 12));
    } catch (err) {
      showToast(err.message || "Failed to load dashboard.", "error");
    } finally {
      setLoading(false);
    }
  }, [user?.id, showToast]);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  const handleRefreshRecommendations = async () => {
    setRefreshing(true);
    try {
      const data = await api.post("/api/recommendations/refresh?limit=20", {});
      setRecommendations(data.recommendations || []);
      setBecauseShelf(data.because_you_watched || { anchor_movie: null, items: [] });
      showToast("Recommendations recomputed from latest ratings!");
    } catch (err) {
      showToast(err.message || "Failed to refresh recommendations.", "error");
    } finally {
      setRefreshing(false);
    }
  };

  const handleToggleWatchlist = async (movie) => {
    const movieId = movie.id || movie.movie_id;
    const isAdded = Boolean(movie.in_watchlist);
    try {
      if (isAdded) {
        await api.del(`/api/watchlist/${movieId}`);
        showToast(`Removed "${movie.clean_title}" from watchlist`, "info");
      } else {
        await api.post("/api/watchlist", { movie_id: movieId });
        showToast(`Saved "${movie.clean_title}" to watchlist`);
      }
      await loadDashboard();
    } catch (err) {
      showToast(err.message || "Watchlist update failed.", "error");
    }
  };

  const handleQuickRate = async (movieId, score) => {
    try {
      await api.post("/api/ratings", { movie_id: movieId, rating: score });
      showToast(`Rated ${score}★ — updating your recommendations...`);
      await Promise.all([loadDashboard(), refreshUser()]);
    } catch (err) {
      showToast(err.message || "Could not submit rating.", "error");
    }
  };

  const featuredRec = recommendations[0];
  const featuredMovie = featuredRec?.movie;
  const heroGradient = featuredMovie
    ? getGenreGradient(featuredMovie.genres, featuredMovie.id)
    : "from-rose-950 via-zinc-950 to-black";

  return (
    <div className="min-h-screen bg-[#09090b] pb-16">
      {/* Greeting & Featured Recommendation Hero */}
      <section className="relative overflow-hidden border-b border-white/[0.06]">
        {featuredMovie?.backdrop_url && !heroBackdropErr ? (
          <img
            src={featuredMovie.backdrop_url}
            alt={featuredMovie.clean_title}
            onError={() => setHeroBackdropErr(true)}
            className="absolute inset-0 h-full w-full object-cover opacity-30"
          />
        ) : (
          <div className={`absolute inset-0 bg-gradient-to-br ${heroGradient} opacity-60`} />
        )}
        <div className="absolute inset-0 bg-gradient-to-t from-[#09090b] via-[#09090b]/80 to-[#09090b]/45" />

        <div className="relative mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8 lg:py-14">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <p className="text-xs font-semibold uppercase tracking-widest text-rose-400">
                Personalized Stream
              </p>
              <h1 className="mt-1 font-display text-2xl sm:text-3xl font-bold text-white">
                Welcome back, {user?.display_name || user?.username}
              </h1>
            </div>

            <button
              onClick={handleRefreshRecommendations}
              disabled={refreshing}
              className="inline-flex items-center gap-2 rounded-xl border border-white/15 bg-white/[0.06] px-4 py-2 text-xs font-semibold text-white backdrop-blur-md hover:bg-white/10 disabled:opacity-50 transition-colors"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? "animate-spin" : ""}`} />
              {refreshing ? "Recomputing..." : "Refresh MapReduce Picks"}
            </button>
          </div>

          {recentRatings.length === 0 && !loading && (
            <div className="mt-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4 rounded-2xl border border-violet-500/30 bg-violet-500/10 px-5 py-4">
              <div>
                <p className="text-sm font-semibold text-violet-200">
                  Cold-Start Mode Active — Rate a few films to personalize your collaborative graph!
                </p>
                <p className="mt-0.5 text-xs text-violet-300/80">
                  Right now you are seeing acclaimed MovieLens picks. Rate movies below or in Explore to unlock item-based CF predictions.
                </p>
              </div>
              <Link
                to="/explore"
                className="shrink-0 inline-flex items-center gap-1.5 rounded-xl bg-violet-600 px-4 py-2 text-xs font-semibold text-white hover:bg-violet-500 transition-colors"
              >
                Rate Movies Now
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          )}

          {/* Featured Recommended Spotlight */}
          {loading ? (
            <div className="mt-8 h-64 animate-pulse rounded-3xl bg-zinc-900/70" />
          ) : (
            featuredMovie && (
              <motion.div
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                className="mt-8 grid gap-6 rounded-3xl border border-white/10 bg-[#111218]/85 p-6 backdrop-blur-xl md:grid-cols-12 md:items-center"
              >
                <div className="md:col-span-3 lg:col-span-2">
                  <Link to={`/movie/${featuredMovie.id}`} className="block overflow-hidden rounded-2xl ring-1 ring-white/10">
                    <MoviePoster movie={featuredMovie} />
                  </Link>
                </div>

                <div className="md:col-span-9 lg:col-span-10 space-y-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="inline-flex items-center gap-1.5 rounded-full bg-gradient-to-r from-rose-600 to-violet-600 px-3 py-1 text-xs font-semibold text-white">
                      <Sparkles className="h-3.5 w-3.5" />
                      #1 Pick · {Number(featuredRec.predicted_rating).toFixed(2)}★ Predicted
                    </span>
                    <span className="rounded-full bg-white/[0.07] px-3 py-1 text-xs text-zinc-300">
                      {featuredRec.reason}
                    </span>
                  </div>

                  <Link
                    to={`/movie/${featuredMovie.id}`}
                    className="block font-display text-2xl sm:text-3xl font-bold text-white hover:text-rose-400 transition-colors"
                  >
                    {featuredMovie.clean_title}
                    {featuredMovie.release_year && (
                      <span className="ml-2.5 text-lg font-normal text-zinc-400">
                        ({featuredMovie.release_year})
                      </span>
                    )}
                  </Link>

                  <div className="flex flex-wrap items-center gap-3 text-xs text-zinc-400">
                    <span className="inline-flex items-center gap-1 text-amber-300 font-mono font-semibold">
                      <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" />
                      {Number(featuredMovie.avg_rating).toFixed(2)} MovieLens Avg
                    </span>
                    <span>·</span>
                    <span>{(featuredMovie.genres || []).join(" · ")}</span>
                  </div>

                  <div className="flex flex-wrap items-center gap-4 pt-2">
                    <Link
                      to={`/movie/${featuredMovie.id}`}
                      className="inline-flex items-center gap-2 rounded-xl bg-rose-600 px-5 py-2.5 text-xs font-semibold text-white hover:bg-rose-500 transition-colors"
                    >
                      Open Film Page
                      <ArrowRight className="h-3.5 w-3.5" />
                    </Link>

                    <button
                      onClick={() => handleToggleWatchlist(featuredMovie)}
                      className="inline-flex items-center gap-2 rounded-xl border border-white/15 bg-white/[0.06] px-4 py-2.5 text-xs font-semibold text-white hover:bg-white/10 transition-colors"
                    >
                      {featuredMovie.in_watchlist ? (
                        <>
                          <BookmarkCheck className="h-4 w-4 text-rose-400" />
                          In Watchlist
                        </>
                      ) : (
                        <>
                          <Bookmark className="h-4 w-4" />
                          Add to Watchlist
                        </>
                      )}
                    </button>

                    <div className="flex items-center gap-2 rounded-xl bg-white/[0.04] px-3.5 py-2">
                      <span className="text-xs text-zinc-400">Quick Rate:</span>
                      <StarRating
                        value={featuredMovie.user_rating || 0}
                        onChange={(score) => handleQuickRate(featuredMovie.id, score)}
                      />
                    </div>
                  </div>
                </div>
              </motion.div>
            )
          )}
        </div>
      </section>

      <main className="mx-auto max-w-7xl space-y-12 px-4 pt-10 sm:px-6 lg:px-8">
        {/* Recommended For You */}
        <MovieRow
          title="Recommended For You"
          subtitle="Ranked by user-mean-centered MapReduce item-based collaborative filtering"
        >
          {loading
            ? Array.from({ length: 7 }).map((_, i) => <SkeletonCard key={i} compact />)
            : recommendations.map((rec) => (
                <MovieCard
                  key={rec.movie_id}
                  movie={rec.movie}
                  predictedRating={rec.predicted_rating}
                  reasonText={rec.reason}
                  onToggleWatchlist={handleToggleWatchlist}
                  compact
                />
              ))}
        </MovieRow>

        {/* Because You Watched */}
        {becauseShelf.anchor_movie && becauseShelf.items?.length > 0 && (
          <MovieRow
            title={`Because You Enjoyed ${becauseShelf.anchor_movie.clean_title}`}
            subtitle="Nearest collaborative neighbors computed by MapReduce cosine similarity"
          >
            {becauseShelf.items.map((m) => (
              <MovieCard
                key={m.id}
                movie={m}
                badgeText={
                  m.similarity_score > 0
                    ? `${Math.round(m.similarity_score * 100)}% Similar`
                    : "Genre Match"
                }
                reasonText={m.reason}
                onToggleWatchlist={handleToggleWatchlist}
                compact
              />
            ))}
          </MovieRow>
        )}

        {/* Popular Genres Pills */}
        {genres.length > 0 && (
          <section className="space-y-3">
            <h2 className="font-display text-lg font-bold text-white">Popular Genres</h2>
            <div className="flex flex-wrap gap-2">
              {genres.map((g) => (
                <button
                  key={g.name}
                  onClick={() => navigate(`/explore?genre=${encodeURIComponent(g.name)}`)}
                  className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/[0.04] px-4 py-1.5 text-xs font-medium text-zinc-200 hover:border-rose-500/50 hover:bg-rose-500/10 hover:text-white transition-colors"
                >
                  <span>{g.name}</span>
                  <span className="font-mono text-[10px] text-zinc-500">
                    {g.count.toLocaleString()}
                  </span>
                </button>
              ))}
            </div>
          </section>
        )}

        {/* Trending Movies */}
        <MovieRow
          title="Trending Movies"
          subtitle="Popular films gaining momentum across MovieLens"
          action={
            <Link to="/explore?sort=popular" className="text-xs font-semibold text-rose-400">
              See All
            </Link>
          }
        >
          {loading
            ? Array.from({ length: 7 }).map((_, i) => <SkeletonCard key={i} compact />)
            : landing.trending.map((m) => (
                <MovieCard
                  key={m.id}
                  movie={m}
                  onToggleWatchlist={handleToggleWatchlist}
                  compact
                />
              ))}
        </MovieRow>

        {/* Top Rated */}
        <MovieRow
          title="Top Rated Movies"
          subtitle="Highest-rated classics and modern masterpieces"
          action={
            <Link to="/explore?sort=top_rated" className="text-xs font-semibold text-rose-400">
              See All
            </Link>
          }
        >
          {loading
            ? Array.from({ length: 7 }).map((_, i) => <SkeletonCard key={i} compact />)
            : landing.top_rated.map((m) => (
                <MovieCard
                  key={m.id}
                  movie={m}
                  onToggleWatchlist={handleToggleWatchlist}
                  compact
                />
              ))}
        </MovieRow>

        {/* Recently Rated Movies */}
        {recentRatings.length > 0 && (
          <MovieRow
            title="Your Recently Rated Movies"
            subtitle="Your latest taste signals feeding the recommender"
            action={
              <Link to="/profile" className="text-xs font-semibold text-rose-400">
                Full History
              </Link>
            }
          >
            {recentRatings.map((item) => (
              <MovieCard
                key={item.id}
                movie={item.movie}
                badgeText={`You rated ${item.rating}★`}
                compact
              />
            ))}
          </MovieRow>
        )}

        {/* Continue Exploring CTA */}
        <section className="flex flex-col sm:flex-row items-center justify-between gap-5 rounded-3xl border border-white/[0.08] bg-gradient-to-r from-[#151621] via-[#13131b] to-[#1a1322] p-7">
          <div className="flex items-start gap-4">
            <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-rose-500/15 text-rose-400">
              <Compass className="h-6 w-6" />
            </div>
            <div>
              <h3 className="font-display text-lg font-bold text-white">
                Continue Exploring the 25M Archive
              </h3>
              <p className="mt-1 text-sm text-zinc-400">
                Filter across 62,000+ titles by genre, decade, minimum rating, and tags.
              </p>
            </div>
          </div>
          <Link
            to="/explore"
            className="shrink-0 inline-flex items-center gap-2 rounded-xl bg-white px-5 py-2.5 text-sm font-semibold text-zinc-950 hover:bg-zinc-200 transition-colors"
          >
            Explore Catalog
            <ArrowRight className="h-4 w-4" />
          </Link>
        </section>
      </main>
    </div>
  );
}
