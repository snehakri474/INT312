import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import {
  ArrowRight,
  Cpu,
  Database,
  Film,
  Layers,
  Play,
  Sparkles,
  Star,
  TrendingUp,
} from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";
import MovieCard from "../components/MovieCard";
import MoviePoster, { getGenreGradient } from "../components/MoviePoster";
import MovieRow from "../components/MovieRow";
import SkeletonCard from "../components/SkeletonCard";

const GENRE_HIGHLIGHTS = [
  { name: "Sci-Fi", desc: "Mind-bending futures & cosmic epics", accent: "from-violet-600/30 to-indigo-950/60" },
  { name: "Action", desc: "High-octane blockbusters & thrillers", accent: "from-rose-600/30 to-red-950/60" },
  { name: "Drama", desc: "Award-winning character studies", accent: "from-amber-600/25 to-stone-950/60" },
  { name: "Thriller", desc: "Edge-of-your-seat suspense & mystery", accent: "from-slate-600/30 to-zinc-950/60" },
  { name: "Comedy", desc: "Sharp wit, satire & feel-good hits", accent: "from-fuchsia-600/25 to-purple-950/60" },
  { name: "Animation", desc: "Visionary worlds for every generation", accent: "from-cyan-600/25 to-slate-950/60" },
];

export default function LandingPage() {
  const { isAuthenticated } = useAuth();
  const navigate = useNavigate();
  const [showcase, setShowcase] = useState({ featured: [], trending: [], top_rated: [] });
  const [heroIdx, setHeroIdx] = useState(0);
  const [heroBackdropErr, setHeroBackdropErr] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const data = await api.get("/api/movies/landing");
        if (active) {
          setShowcase({
            featured: data.featured || [],
            trending: data.trending || [],
            top_rated: data.top_rated || [],
          });
        }
      } catch (err) {
        if (active) setError(err.message || "Unable to load movie catalog.");
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (showcase.featured.length <= 1) return;
    const timer = setInterval(() => {
      setHeroIdx((prev) => (prev + 1) % showcase.featured.length);
    }, 7000);
    return () => clearInterval(timer);
  }, [showcase.featured.length]);

  useEffect(() => {
    setHeroBackdropErr(false);
  }, [heroIdx]);

  const heroMovie = showcase.featured[heroIdx];
  const heroGradient = heroMovie
    ? getGenreGradient(heroMovie.genres, heroMovie.id)
    : "from-rose-950 via-zinc-950 to-black";

  return (
    <div className="min-h-screen bg-[#09090b] text-zinc-100">
      {/* Cinematic Hero Section */}
      <section className="relative overflow-hidden border-b border-white/[0.06]">
        {heroMovie?.backdrop_url && !heroBackdropErr ? (
          <img
            src={heroMovie.backdrop_url}
            alt={heroMovie.clean_title}
            onError={() => setHeroBackdropErr(true)}
            className="absolute inset-0 h-full w-full object-cover opacity-35 transition-opacity duration-700"
          />
        ) : (
          <div className={`absolute inset-0 bg-gradient-to-br ${heroGradient} opacity-65`} />
        )}
        <div className="absolute inset-0 bg-gradient-to-t from-[#09090b] via-[#09090b]/75 to-[#09090b]/40" />
        <div className="absolute inset-0 bg-gradient-to-r from-[#09090b] via-[#09090b]/80 to-transparent" />

        <div className="relative mx-auto grid max-w-7xl gap-10 px-4 py-16 sm:px-6 lg:grid-cols-12 lg:items-center lg:px-8 lg:py-24">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5 }}
            className="lg:col-span-7 space-y-6"
          >
            <div className="inline-flex items-center gap-2 rounded-full border border-rose-500/30 bg-rose-500/10 px-3.5 py-1 text-xs font-semibold text-rose-300 backdrop-blur-md">
              <Sparkles className="h-3.5 w-3.5" />
              MapReduce Item-Based Collaborative Filtering · MovieLens 25M
            </div>

            <h1 className="font-display text-4xl font-extrabold tracking-tight text-white sm:text-5xl lg:text-6xl leading-[1.08]">
              Cinema discovery,{" "}
              <span className="bg-gradient-to-r from-rose-400 via-fuchsia-400 to-violet-400 bg-clip-text text-transparent">
                engineered to your taste.
              </span>
            </h1>

            <p className="max-w-2xl text-base sm:text-lg leading-relaxed text-zinc-300">
              CineMatch pairs distributed MapReduce cosine similarity over 25 million ratings
              with transparent explanations—surfacing films you will genuinely love, and
              showing exactly why each pick fits.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              {isAuthenticated ? (
                <Link
                  to="/dashboard"
                  className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-rose-600 to-violet-600 px-6 py-3.5 text-sm font-semibold text-white shadow-xl shadow-rose-950/40 hover:opacity-95 transition-opacity"
                >
                  <Play className="h-4 w-4 fill-current" />
                  Open Your Dashboard
                </Link>
              ) : (
                <>
                  <Link
                    to="/register"
                    className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-rose-600 to-violet-600 px-6 py-3.5 text-sm font-semibold text-white shadow-xl shadow-rose-950/40 hover:opacity-95 transition-opacity"
                  >
                    Create Free Account
                    <ArrowRight className="h-4 w-4" />
                  </Link>
                  <Link
                    to="/login"
                    className="inline-flex items-center gap-2 rounded-xl border border-white/15 bg-white/[0.06] px-6 py-3.5 text-sm font-semibold text-white backdrop-blur-md hover:bg-white/10 transition-colors"
                  >
                    Sign In
                  </Link>
                </>
              )}
              <Link
                to="/explore"
                className="inline-flex items-center gap-1.5 rounded-xl px-4 py-3.5 text-sm font-medium text-zinc-300 hover:text-white transition-colors"
              >
                Browse 62K+ Movies
                <ArrowRight className="h-4 w-4" />
              </Link>
            </div>
          </motion.div>

          {/* Featured Movie Spotlight Card */}
          <motion.div
            key={heroMovie?.id || "placeholder"}
            initial={{ opacity: 0, scale: 0.97 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ duration: 0.45 }}
            className="lg:col-span-5"
          >
            {heroMovie ? (
              <div className="relative overflow-hidden rounded-3xl border border-white/10 bg-[#12131a]/90 p-5 shadow-2xl backdrop-blur-xl">
                <div className="flex gap-5">
                  <div className="w-32 sm:w-36 shrink-0 overflow-hidden rounded-2xl ring-1 ring-white/10">
                    <MoviePoster movie={heroMovie} />
                  </div>
                  <div className="flex flex-1 flex-col justify-between py-1">
                    <div>
                      <span className="text-[11px] font-semibold uppercase tracking-widest text-rose-400">
                        Featured Spotlight
                      </span>
                      <h2 className="mt-1 font-display text-xl font-bold text-white line-clamp-2">
                        {heroMovie.clean_title}
                      </h2>
                      <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-zinc-400">
                        {heroMovie.release_year && <span>{heroMovie.release_year}</span>}
                        <span>·</span>
                        <span className="inline-flex items-center gap-1 text-amber-300 font-mono font-semibold">
                          <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" />
                          {Number(heroMovie.avg_rating).toFixed(2)}
                        </span>
                        <span className="text-zinc-500">
                          ({heroMovie.rating_count.toLocaleString()} votes)
                        </span>
                      </div>
                      <div className="mt-3 flex flex-wrap gap-1.5">
                        {(heroMovie.genres || []).slice(0, 3).map((g) => (
                          <span
                            key={g}
                            className="rounded-md bg-white/[0.06] px-2 py-0.5 text-[11px] text-zinc-300"
                          >
                            {g}
                          </span>
                        ))}
                      </div>
                    </div>

                    <p className="mt-3 text-xs leading-relaxed text-zinc-400 line-clamp-2">
                      {heroMovie.overview}
                    </p>

                    <div className="mt-4 flex items-center justify-between">
                      <Link
                        to={`/movie/${heroMovie.id}`}
                        className="inline-flex items-center gap-1.5 text-xs font-semibold text-rose-400 hover:text-rose-300"
                      >
                        View Film Details
                        <ArrowRight className="h-3.5 w-3.5" />
                      </Link>
                      <div className="flex gap-1.5">
                        {showcase.featured.map((m, idx) => (
                          <button
                            key={m.id}
                            onClick={() => setHeroIdx(idx)}
                            aria-label={`Spotlight ${idx + 1}`}
                            className={`h-1.5 rounded-full transition-all ${
                              idx === heroIdx
                                ? "w-5 bg-rose-500"
                                : "w-1.5 bg-zinc-700 hover:bg-zinc-500"
                            }`}
                          />
                        ))}
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            ) : (
              <div className="h-64 animate-pulse rounded-3xl bg-zinc-900/70 ring-1 ring-white/5" />
            )}
          </motion.div>
        </div>
      </section>

      <main className="mx-auto max-w-7xl space-y-16 px-4 py-14 sm:px-6 lg:px-8">
        {error && (
          <div className="rounded-2xl border border-rose-500/30 bg-rose-500/10 px-5 py-4 text-sm text-rose-200">
            {error}
          </div>
        )}

        {/* Trending Movies */}
        <MovieRow
          title="Trending Across MovieLens"
          subtitle="Most-active films driven by global rating velocity and acclaim"
          action={
            <Link
              to="/explore?sort=popular"
              className="text-xs font-semibold text-rose-400 hover:text-rose-300"
            >
              View All
            </Link>
          }
        >
          {loading
            ? Array.from({ length: 7 }).map((_, i) => <SkeletonCard key={i} compact />)
            : showcase.trending.map((m) => <MovieCard key={m.id} movie={m} compact />)}
        </MovieRow>

        {/* Popular Categories */}
        <section className="space-y-5">
          <div>
            <h2 className="font-display text-xl sm:text-2xl font-bold text-white">
              Browse by Mood & Genre
            </h2>
            <p className="mt-0.5 text-sm text-zinc-400">
              Jump straight into curated slices of the 25M catalog
            </p>
          </div>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {GENRE_HIGHLIGHTS.map((g) => (
              <button
                key={g.name}
                onClick={() => navigate(`/explore?genre=${encodeURIComponent(g.name)}`)}
                className={`group relative overflow-hidden rounded-2xl border border-white/[0.07] bg-gradient-to-br ${g.accent} p-6 text-left transition-all hover:border-rose-500/40 hover:-translate-y-0.5`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-display text-lg font-bold text-white">{g.name}</span>
                  <ArrowRight className="h-4 w-4 text-zinc-400 transition-transform group-hover:translate-x-1 group-hover:text-white" />
                </div>
                <p className="mt-1.5 text-xs text-zinc-300/80">{g.desc}</p>
              </button>
            ))}
          </div>
        </section>

        {/* Top Rated */}
        <MovieRow
          title="Critically Acclaimed Classics"
          subtitle="Highest Bayesian-weighted ratings across thousands of moviegoers"
          action={
            <Link
              to="/explore?sort=top_rated"
              className="text-xs font-semibold text-rose-400 hover:text-rose-300"
            >
              Explore Top Rated
            </Link>
          }
        >
          {loading
            ? Array.from({ length: 7 }).map((_, i) => <SkeletonCard key={i} compact />)
            : showcase.top_rated.map((m) => <MovieCard key={m.id} movie={m} compact />)}
        </MovieRow>

        {/* Architecture / Platform Intro */}
        <section className="rounded-3xl border border-white/[0.07] bg-gradient-to-br from-[#12131a] to-[#0b0b0f] p-8 sm:p-10">
          <div className="max-w-2xl">
            <span className="text-xs font-semibold uppercase tracking-widest text-violet-400">
              Under the Hood
            </span>
            <h2 className="mt-2 font-display text-2xl sm:text-3xl font-bold text-white">
              Transparent Big-Data Recommendations
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-zinc-400">
              No black-box hype. Every recommendation is computed by a multi-stage MapReduce
              collaborative filtering pipeline and backed by explainable taste signals.
            </p>
          </div>

          <div className="mt-8 grid gap-6 md:grid-cols-3">
            {[
              {
                icon: Database,
                title: "1. Mean-Centered MapReduce",
                body: "Mappers stream MovieLens ratings and group them by user; Stage 1 Reducers normalize user rating biases and emit canonical co-rated pairs.",
              },
              {
                icon: Cpu,
                title: "2. Significance Cosine Similarity",
                body: "Stage 2 Combiners and Reducers aggregate dot products across millions of pairs with shrinkage weighting, retaining the Top-K strongest neighbors.",
              },
              {
                icon: Layers,
                title: "3. Explainable Taste Graphs",
                body: "Every pick traces directly back to films you loved—complete with predicted rating, confidence score, and your genre affinity.",
              },
            ].map(({ icon: Icon, title, body }) => (
              <div
                key={title}
                className="rounded-2xl border border-white/[0.06] bg-white/[0.02] p-5"
              >
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-rose-500/15 text-rose-400">
                  <Icon className="h-5 w-5" />
                </div>
                <h3 className="mt-4 font-display text-base font-semibold text-white">
                  {title}
                </h3>
                <p className="mt-2 text-xs leading-relaxed text-zinc-400">{body}</p>
              </div>
            ))}
          </div>
        </section>
      </main>

      <footer className="border-t border-white/[0.06] py-8 text-center text-xs text-zinc-500">
        <div className="mx-auto flex max-w-7xl flex-col sm:flex-row items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
          <div className="flex items-center gap-2 text-zinc-300 font-medium">
            <Film className="h-4 w-4 text-rose-500" />
            CineMatch · MapReduce Collaborative Filtering Engine
          </div>
          <p>Powered by MovieLens 25M & Python/Hadoop MapReduce Architecture</p>
        </div>
      </footer>
    </div>
  );
}
