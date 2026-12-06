import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Cpu, Database, Sparkles, Star, TrendingUp } from "lucide-react";
import { api } from "../api/client";
import { useToast } from "../context/ToastContext";

const CHART_COLORS = ["#f43f5e", "#8b5cf6", "#ec4899", "#06b6d4", "#f59e0b", "#10b981"];

function DarkTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-xl border border-white/10 bg-[#0d0e14]/95 px-3.5 py-2.5 text-xs shadow-2xl backdrop-blur-md">
      {label && <p className="font-semibold text-white mb-1">{label}</p>}
      {payload.map((entry, idx) => (
        <p key={idx} className="flex items-center gap-2 text-zinc-300">
          <span
            className="inline-block h-2 w-2 rounded-full"
            style={{ backgroundColor: entry.color }}
          />
          <span>{entry.name}:</span>
          <strong className="font-mono text-white">{entry.value}</strong>
        </p>
      ))}
    </div>
  );
}

export default function AnalyticsPage() {
  const { showToast } = useToast();
  const [overview, setOverview] = useState(null);
  const [genresData, setGenresData] = useState({ user_genres: [], catalog_genres: [] });
  const [ratingsData, setRatingsData] = useState({
    distribution: [],
    timeline: [],
    trends: [],
  });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const [ov, gen, rat] = await Promise.all([
          api.get("/api/analytics/overview"),
          api.get("/api/analytics/genres"),
          api.get("/api/analytics/ratings"),
        ]);
        if (active) {
          setOverview(ov);
          setGenresData(gen);
          setRatingsData(rat);
        }
      } catch (err) {
        if (active) showToast(err.message || "Failed to load analytics.", "error");
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [showToast]);

  const userStats = overview?.user_stats || {};
  const recStats = overview?.recommendation_stats || {};
  const engineStats = overview?.engine_stats || {};
  const latestRun = engineStats.latest_run;

  const recMixData = [
    { name: "MapReduce CF", value: recStats.collaborative_count || 0 },
    { name: "Cold-Start / Genre", value: recStats.fallback_count || 0 },
  ].filter((d) => d.value > 0);

  if (loading) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8 space-y-6">
        <div className="h-28 animate-pulse rounded-2xl bg-zinc-900/70" />
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="h-80 animate-pulse rounded-2xl bg-zinc-900/70" />
          <div className="h-80 animate-pulse rounded-2xl bg-zinc-900/70" />
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8 space-y-8">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <span className="text-xs font-semibold uppercase tracking-widest text-rose-400">
            Taste & Engine Telemetry
          </span>
          <h1 className="mt-1 font-display text-3xl font-bold text-white">
            CineMatch Analytics
          </h1>
          <p className="mt-1 text-sm text-zinc-400">
            Live breakdown of your rating behavior, genre affinities, and MapReduce similarity graph.
          </p>
        </div>

        {userStats.total_rated === 0 && (
          <Link
            to="/explore"
            className="inline-flex items-center gap-2 rounded-xl bg-rose-600 px-4 py-2.5 text-xs font-semibold text-white"
          >
            Rate Movies to Populate Charts
          </Link>
        )}
      </div>

      {/* Top KPI Grid */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-2xl border border-white/[0.07] bg-[#12131a] p-5">
          <div className="flex items-center justify-between text-xs text-zinc-400">
            <span>Your Avg Rating</span>
            <Star className="h-4 w-4 text-amber-400" />
          </div>
          <p className="mt-2 font-display text-2xl font-bold text-white">
            {userStats.avg_rating_given ? `${userStats.avg_rating_given}★` : "—"}
          </p>
          <p className="mt-1 text-xs text-zinc-500">
            Across {userStats.total_rated || 0} rated titles
          </p>
        </div>

        <div className="rounded-2xl border border-white/[0.07] bg-[#12131a] p-5">
          <div className="flex items-center justify-between text-xs text-zinc-400">
            <span>Top Genre Affinity</span>
            <TrendingUp className="h-4 w-4 text-rose-400" />
          </div>
          <p className="mt-2 font-display text-2xl font-bold text-white">
            {userStats.favorite_genre || "Unassigned"}
          </p>
          <p className="mt-1 text-xs text-zinc-500">Derived from your highest ratings</p>
        </div>

        <div className="rounded-2xl border border-white/[0.07] bg-[#12131a] p-5">
          <div className="flex items-center justify-between text-xs text-zinc-400">
            <span>Avg Predicted Match</span>
            <Sparkles className="h-4 w-4 text-violet-400" />
          </div>
          <p className="mt-2 font-display text-2xl font-bold text-white">
            {recStats.avg_predicted_rating ? `${recStats.avg_predicted_rating}★` : "—"}
          </p>
          <p className="mt-1 text-xs text-zinc-500">
            {recStats.collaborative_count || 0} CF · {recStats.fallback_count || 0} fallback picks
          </p>
        </div>

        <div className="rounded-2xl border border-white/[0.07] bg-[#12131a] p-5">
          <div className="flex items-center justify-between text-xs text-zinc-400">
            <span>MapReduce Similarity Graph</span>
            <Cpu className="h-4 w-4 text-cyan-400" />
          </div>
          <p className="mt-2 font-display text-2xl font-bold text-white">
            {(engineStats.similarity_edges || 0).toLocaleString()} edges
          </p>
          <p className="mt-1 text-xs text-zinc-500">
            {(engineStats.catalog_movies || 0).toLocaleString()} movies indexed
          </p>
        </div>
      </div>

      {/* Charts Row 1 */}
      <div className="grid gap-6 lg:grid-cols-2">
        {/* Rating Distribution */}
        <div className="rounded-2xl border border-white/[0.07] bg-[#12131a] p-6">
          <h2 className="font-display text-lg font-bold text-white">Rating Distribution</h2>
          <p className="text-xs text-zinc-400">How generously or strictly you score films</p>
          <div className="mt-5 h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={ratingsData.distribution}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                <XAxis dataKey="rating" stroke="#71717a" fontSize={12} />
                <YAxis allowDecimals={false} stroke="#71717a" fontSize={12} />
                <Tooltip content={<DarkTooltip />} />
                <Bar dataKey="count" name="Movies" radius={[8, 8, 0, 0]}>
                  {ratingsData.distribution.map((_, idx) => (
                    <Cell
                      key={idx}
                      fill={CHART_COLORS[idx % CHART_COLORS.length]}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Favorite Genres */}
        <div className="rounded-2xl border border-white/[0.07] bg-[#12131a] p-6">
          <h2 className="font-display text-lg font-bold text-white">
            {genresData.user_genres.length > 0
              ? "Your Favorite Genres"
              : "Catalog Genre Distribution"}
          </h2>
          <p className="text-xs text-zinc-400">
            {genresData.user_genres.length > 0
              ? "Number of movies rated & average score per genre"
              : "MovieLens 25M catalog distribution (rate films to see your personal genres)"}
          </p>
          <div className="mt-5 h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                layout="vertical"
                data={
                  genresData.user_genres.length > 0
                    ? genresData.user_genres.slice(0, 8)
                    : genresData.catalog_genres.slice(0, 8)
                }
                margin={{ left: 20 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                <XAxis type="number" stroke="#71717a" fontSize={12} />
                <YAxis
                  type="category"
                  dataKey="genre"
                  stroke="#a1a1aa"
                  fontSize={12}
                  width={90}
                />
                <Tooltip content={<DarkTooltip />} />
                <Bar
                  dataKey={genresData.user_genres.length > 0 ? "count" : "movie_count"}
                  name="Movies"
                  fill="#8b5cf6"
                  radius={[0, 8, 8, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Charts Row 2 */}
      <div className="grid gap-6 lg:grid-cols-2">
        {/* Movies Rated Over Time */}
        <div className="rounded-2xl border border-white/[0.07] bg-[#12131a] p-6">
          <h2 className="font-display text-lg font-bold text-white">
            Movies Rated Over Time
          </h2>
          <p className="text-xs text-zinc-400">Daily rating activity timeline</p>
          <div className="mt-5 h-72">
            {ratingsData.timeline.length === 0 ? (
              <div className="flex h-full items-center justify-center text-sm text-zinc-500">
                No rating timeline data yet.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={ratingsData.timeline}>
                  <defs>
                    <linearGradient id="roseArea" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#f43f5e" stopOpacity={0.45} />
                      <stop offset="95%" stopColor="#f43f5e" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                  <XAxis dataKey="date" stroke="#71717a" fontSize={11} />
                  <YAxis allowDecimals={false} stroke="#71717a" fontSize={12} />
                  <Tooltip content={<DarkTooltip />} />
                  <Area
                    type="monotone"
                    dataKey="count"
                    name="Rated"
                    stroke="#f43f5e"
                    strokeWidth={2}
                    fillOpacity={1}
                    fill="url(#roseArea)"
                  />
                </AreaChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        {/* User Rating Trends vs Global Average */}
        <div className="rounded-2xl border border-white/[0.07] bg-[#12131a] p-6">
          <h2 className="font-display text-lg font-bold text-white">
            Your Ratings vs. MovieLens Global Average
          </h2>
          <p className="text-xs text-zinc-400">
            Recent rating alignment against 25M crowd consensus
          </p>
          <div className="mt-5 h-72">
            {ratingsData.trends.length === 0 ? (
              <div className="flex h-full items-center justify-center text-sm text-zinc-500">
                Rate movies to compare your taste with the MovieLens crowd.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={ratingsData.trends}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                  <XAxis
                    dataKey="movie_title"
                    stroke="#71717a"
                    fontSize={10}
                    tickFormatter={(v) => (v.length > 10 ? `${v.slice(0, 10)}…` : v)}
                  />
                  <YAxis domain={[0, 5]} stroke="#71717a" fontSize={12} />
                  <Tooltip content={<DarkTooltip />} />
                  <Legend wrapperStyle={{ fontSize: "12px" }} />
                  <Line
                    type="monotone"
                    dataKey="user_rating"
                    name="Your Rating"
                    stroke="#f43f5e"
                    strokeWidth={2.5}
                    dot={{ r: 4 }}
                  />
                  <Line
                    type="monotone"
                    dataKey="global_avg"
                    name="Global Avg"
                    stroke="#8b5cf6"
                    strokeWidth={2}
                    strokeDasharray="4 4"
                  />
                </LineChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>
      </div>

      {/* Recommendation & MapReduce Run Summary */}
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="rounded-2xl border border-white/[0.07] bg-[#12131a] p-6">
          <h2 className="font-display text-lg font-bold text-white">
            Recommendation Source Mix
          </h2>
          <p className="text-xs text-zinc-400">
            MapReduce collaborative vs. cold-start fallback picks
          </p>
          <div className="mt-4 h-56">
            {recMixData.length === 0 ? (
              <div className="flex h-full items-center justify-center text-sm text-zinc-500">
                Open Dashboard to generate recommendations.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={recMixData}
                    dataKey="value"
                    nameKey="name"
                    innerRadius={50}
                    outerRadius={78}
                    paddingAngle={4}
                  >
                    {recMixData.map((_, i) => (
                      <Cell key={i} fill={i === 0 ? "#f43f5e" : "#8b5cf6"} />
                    ))}
                  </Pie>
                  <Tooltip content={<DarkTooltip />} />
                  <Legend wrapperStyle={{ fontSize: "12px" }} />
                </PieChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        <div className="lg:col-span-2 rounded-2xl border border-white/[0.07] bg-[#12131a] p-6 flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-widest text-violet-400">
              <Database className="h-4 w-4" />
              Latest MapReduce Training Run
            </div>
            <h2 className="mt-1 font-display text-xl font-bold text-white">
              Collaborative Filtering Pipeline Telemetry
            </h2>
            <p className="mt-1 text-sm text-zinc-400">
              Offline 3-stage MapReduce execution keeps online serving sub-second.
            </p>
          </div>

          {latestRun ? (
            <div className="mt-6 grid gap-4 sm:grid-cols-4">
              <div className="rounded-xl bg-white/[0.03] p-4">
                <p className="text-xs text-zinc-400">Execution Mode</p>
                <p className="mt-1 font-mono text-sm font-semibold text-white">
                  {latestRun.execution_mode}
                </p>
              </div>
              <div className="rounded-xl bg-white/[0.03] p-4">
                <p className="text-xs text-zinc-400">Ratings Mapped</p>
                <p className="mt-1 font-mono text-sm font-semibold text-rose-400">
                  {latestRun.ratings_processed.toLocaleString()}
                </p>
              </div>
              <div className="rounded-xl bg-white/[0.03] p-4">
                <p className="text-xs text-zinc-400">Movies Indexed</p>
                <p className="mt-1 font-mono text-sm font-semibold text-violet-300">
                  {latestRun.movies_indexed.toLocaleString()}
                </p>
              </div>
              <div className="rounded-xl bg-white/[0.03] p-4">
                <p className="text-xs text-zinc-400">Pipeline Duration</p>
                <p className="mt-1 font-mono text-sm font-semibold text-emerald-400">
                  {latestRun.elapsed_seconds}s
                </p>
              </div>
            </div>
          ) : (
            <p className="mt-4 text-sm text-zinc-500">
              No training run logged yet. Run `python -m backend.scripts.train_model`.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
