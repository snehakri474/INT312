# CineMatch — MovieLens 25M MapReduce Collaborative Filtering Platform

CineMatch is a full-stack movie recommendation platform built on the **MovieLens 25M** dataset. It combines a **3-stage MapReduce item-based collaborative filtering engine** (executable locally via disk-backed external merge sort or on Hadoop Streaming) with a **Python Flask REST API**, **SQLite/PostgreSQL-ready SQLAlchemy models**, **TMDB metadata enrichment**, and a cinematic **React + Tailwind CSS + Framer Motion + Recharts** streaming interface.

---

## Features

- **Real MapReduce Collaborative Filtering Engine**
  - Clearly separated **Mapper → Shuffle/Combiner → Reducer** stages across 3 MapReduce jobs.
  - User-mean-centered adjusted cosine similarity with significance shrinkage weighting.
  - Disk-backed external merge-sort shuffle keeps RAM bounded on large datasets.
  - Modular **Hadoop Streaming** runner reusing the exact same Python mapper/combiner/reducer scripts.
- **Explainable Recommendations**
  - Every personalized pick includes a data-backed reason (e.g., *"Because you enjoyed Inception (5.0★) and like Sci-Fi"*), predicted rating, confidence score, and driver movie metadata.
  - Handles cold-start users, cold-start movies, sparse co-rating matrices, and zero-variance raters gracefully.
- **Full-Stack Streaming Experience**
  - **Landing Page**: Cinematic spotlight carousel, trending & top-rated shelves, genre browser, and architecture overview.
  - **Authentication**: JWT-backed registration, login, token-revoking logout, and bcrypt password hashing.
  - **Personalized Dashboard**: Featured #1 pick, *Recommended For You*, *Because You Enjoyed…*, *Top Rated*, *Trending*, *Recently Rated*, and one-click MapReduce recommendation refresh.
  - **Movie Details**: Overview, MovieLens genome tags, TMDB poster/backdrop enrichment (with deterministic cinematic poster fallback), 1–5 star rating control, watchlist toggle, and MapReduce similar movies.
  - **Search & Explore**: Real-time title/tag search, genre, release year, minimum rating, sorting, and pagination across 62,423+ movies.
  - **Watchlist & Profile**: Save movies, mark watched/unwatched, view rating history, and edit/remove ratings.
  - **Analytics Dashboard**: Recharts visualizations for rating distribution, favorite genres, ratings over time, user vs. global rating trends, recommendation mix, and MapReduce run telemetry.

---

## Technology Stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | React 18, Vite, Tailwind CSS, React Router, Framer Motion, Lucide React, Recharts |
| **Backend** | Python 3.11, Flask, Flask-SQLAlchemy, Flask-Bcrypt, Flask-JWT-Extended, Flask-CORS |
| **Database** | SQLite (dev) with PostgreSQL-compatible SQLAlchemy schema & indexes |
| **Recommendation Engine** | Apache Hadoop 3.4.3 Java MapReduce (`CineMatchDriver`), Pure-Python MapReduce, Hadoop Streaming |
| **External Metadata** | TMDB API v3 (cached in DB, graceful offline fallback via MovieLens `links.csv` & genome tags) |
| **Testing** | Pytest |

---

## System Architecture

```mermaid
flowchart LR
    ML[MovieLens 25M CSVs] --> Prep[preprocess_movielens.py]
    ML --> MR[3-Stage MapReduce Pipeline]
    Prep --> DB[(SQLite / PostgreSQL)]
    MR -->|Top-K Item Similarities| DB
    DB --> Flask[Flask REST API + ItemCFPredictor]
    TMDB[TMDB API v3] -. cached metadata .-> Flask
    Flask <-->|JWT + JSON| React[React + Vite + Tailwind + Recharts]
```

---

## Recommendation Algorithm & MapReduce Workflow

1. **Job 1 — User Rating Grouping & Mean-Centered Pair Emission**
   - **Mapper (`recommender/mapper_ratings.py`)**: Streams `ratings.csv` line-by-line, filters invalid rows/headers, emits `userId \t movieId,rating`.
   - **Shuffle**: External merge sort groups records by `userId`.
   - **Reducer (`recommender/reducer_user_pairs.py`)**: Computes each user's mean rating $\bar{r}_u$, centers ratings $c_{u,i} = r_{u,i} - \bar{r}_u$, and emits canonical unordered movie pairs `(m_i < m_j)`:
     $$m_i|m_j \t c_{u,i}c_{u,j},\; c_{u,i}^2,\; c_{u,j}^2,\; 1$$

2. **Job 2 — Pairwise Aggregation & Significance-Weighted Cosine Similarity**
   - **Mapper (`recommender/mapper_pairs.py`)** & **Combiner (`recommender/combiner_pairs.py`)**: Validates pair records and computes partial sums per partition before disk merge.
   - **Reducer (`recommender/reducer_similarity.py`)**: Sums $(c_i c_j, c_i^2, c_j^2, n_{ij})$ across all co-rating users, enforces `min_co_ratings`, computes adjusted cosine similarity with shrinkage $\beta$:
     $$\text{sim}(i, j) = \frac{\sum c_{u,i} c_{u,j}}{\sqrt{\sum c_{u,i}^2}\sqrt{\sum c_{u,j}^2}} \cdot \frac{\min(n_{ij}, \beta)}{\beta}$$
   - Emits symmetric directed edges `movie_i \t movie_j,sim,count`.

3. **Job 3 — Top-K Neighbor Pruning**
   - **Mapper (`recommender/mapper_topk.py`)** & **Reducer (`recommender/reducer_topk.py`)**: Retains the Top-$K$ highest-similarity neighbors per movie for fast $O(K)$ online serving.

4. **Online Prediction & Explainability (`recommender/predictor.py`)**
   - Excludes already-rated movies and predicts:
     $$\hat{r}_{u,m} = \bar{r}_u + \frac{\sum_{j \in R_u \cap N(m)} \text{sim}(m,j)\,(r_{u,j} - \bar{r}_u)}{\sum_{j \in R_u \cap N(m)} |\text{sim}(m,j)|}$$
   - Tracks the highest-contributing source movie $j$ and matching genres to produce human-readable explanations.

---

## Setup & Installation

### 1. Environment Configuration

Copy `.env.example` to `.env` and update paths/keys:

```env
MOVIELENS_DATASET_PATH=C:\Users\sneha\Downloads\ml-25m\ml-25m
TMDB_API_KEY=your_optional_tmdb_api_key
SECRET_KEY=your-secret-key
JWT_SECRET_KEY=your-jwt-secret-key
```

> **Note:** `TMDB_API_KEY` is optional. If omitted, CineMatch uses MovieLens `links.csv` metadata, genome tags, and deterministic genre-themed poster artwork without failing.

### 2. Backend Setup

```powershell
python3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 3. Preprocess Dataset & Train MapReduce Model

```powershell
# Stream movies.csv, links.csv, ratings.csv stats, and genome-scores.csv into SQLite
.\.venv\Scripts\python.exe -m backend.scripts.preprocess_movielens

# Run 3-stage local MapReduce training across all 25M ratings (top 3,000 movies)
.\.venv\Scripts\python.exe -m backend.scripts.train_model --top-movies 3000 --max-rows 0 --max-items-per-user 25 --min-co-ratings 15

# Optional: export compact gzipped seed snapshot (~1.2 MB) for cloud deployment
.\.venv\Scripts\python.exe -m backend.scripts.export_seed --max-movies 5000
```

To compile and execute the **native Java Hadoop MapReduce** pipeline (`mapreduce_java/src/com/cinematch/mapreduce/`):

```powershell
# Compile Java Mappers, Combiner, Reducers, and CineMatchDriver into cinematch-mapreduce.jar
powershell -ExecutionPolicy Bypass -File mapreduce_java\build.ps1

# Run all 3 Java MapReduce jobs locally on Hadoop 3.4.3 (adds --skip-db to leave existing DB intact)
.\.venv\Scripts\python.exe -m backend.scripts.train_model --hadoop-java --hadoop-local --top-movies 2500 --max-rows 250000 --skip-db
```

To inspect or execute the **Hadoop Streaming** commands using the Python MapReduce scripts:

```powershell
.\.venv\Scripts\python.exe -m backend.scripts.train_model --hadoop --dry-run
```

### 4. Start Flask Backend

```powershell
.\.venv\Scripts\python.exe -m backend.app
```

Backend runs on `http://127.0.0.1:5000`.

### 5. Frontend Setup & Startup

> Requires **Node.js 18+ / npm**.

```powershell
cd frontend
npm install
npm run dev
```

Frontend runs on `http://localhost:5173` and proxies `/api/*` requests to `http://127.0.0.1:5000`.

---

## Running Tests

```powershell
.\.venv\Scripts\python.exe -m pytest tests/ -v
```

Tests verify:
- Stage 1–3 Mapper, Combiner, Shuffle, and Reducer outputs
- Cosine similarity & shrinkage math
- Deterministic Top-K pruning and reproducible local disk-backed MapReduce runs
- Recommendation ranking, exclusion of already-rated films, cold-start fallback, and explainability
- Authentication, authorization (403 on other users' recommendations), movie search/filters, rating upsert/history, watchlist CRUD, and analytics endpoints

---

## API Reference

| Group | Method & Endpoint | Description |
| --- | --- | --- |
| **Auth** | `POST /api/auth/register` | Register a new user and receive JWT |
| | `POST /api/auth/login` | Sign in with email or username |
| | `POST /api/auth/logout` | Revoke current JWT token |
| | `GET /api/auth/me` | Current user profile & quick stats |
| **Movies** | `GET /api/movies` | Paginated catalog with filters & sort |
| | `GET /api/movies/search` | Search by title/tags + filters |
| | `GET /api/movies/genres` | Distinct genres with counts |
| | `GET /api/movies/landing` | Featured, trending, and top-rated shelves |
| | `GET /api/movies/:id` | Detailed movie metadata + TMDB cache |
| **Recommendations** | `GET /api/recommendations/:user_id` | Personalized CF picks + Because You Watched |
| | `GET /api/recommendations/similar/:movie_id` | MapReduce similar movies |
| | `POST /api/recommendations/refresh` | Recompute & cache recommendations |
| **Ratings** | `POST /api/ratings` | Submit or update rating (0.5–5.0) |
| | `GET /api/ratings/history` | User rating history |
| | `DELETE /api/ratings/:movie_id` | Remove rating |
| **Watchlist** | `GET /api/watchlist` | Saved watchlist items & stats |
| | `POST /api/watchlist` | Add movie to watchlist |
| | `PATCH /api/watchlist/:movie_id` | Toggle watched status |
| | `DELETE /api/watchlist/:movie_id` | Remove from watchlist |
| **Analytics** | `GET /api/analytics/overview` | User, recommendation & MapReduce stats |
| | `GET /api/analytics/genres` | Genre counts and averages |
| | `GET /api/analytics/ratings` | Distribution, timeline, and rating trends |

---

## Screenshots

- *Landing Page*: Hero spotlight, trending carousel, genre cards, and MapReduce architecture section.
- *Dashboard*: Personalized recommendations with predicted ratings and explanations.
- *Movie Details*: Poster, backdrop, 1–5 star rating control, watchlist action, and similar movies.
- *Analytics*: Recharts interactive visualizations for user taste and engine telemetry.

---

## Deployment (Docker & Cloud PaaS)

CineMatch supports single-origin production deployment: Flask serves `/api/*` endpoints and the built React SPA (`frontend/dist`) through Gunicorn (`wsgi:app`).

### Option 1: Docker / Docker Compose (Recommended)

```powershell
# Build the multi-stage image and run with the pre-populated SQLite DB mounted
docker compose up --build -d
```

The production app is available at `http://localhost:5000`.

### Option 2: Render / Railway / Cloud Run

- **Render**: Connect your GitHub repository and use the included [render.yaml](render.yaml) (Docker runtime, health check `/api/health`, persistent disk at `/app/backend/instance`).
- **Railway / Heroku-style PaaS**: Uses [Procfile](Procfile) (`python -m backend.scripts.import_seed && gunicorn ...`) or [Dockerfile](Dockerfile).
- On first boot against an empty SQLite or PostgreSQL database, `backend/scripts/import_seed.py` automatically imports `backend/seed_snapshot.json.gz` (5,000 top MovieLens 25M movies + 120,838 MapReduce similarity edges).
- Set `SECRET_KEY`, `JWT_SECRET_KEY`, and optionally `TMDB_API_KEY` and `DATABASE_URL` (PostgreSQL or persistent SQLite) in your hosting provider's environment variables.

### Option 3: PythonAnywhere (Free, No Credit Card)

1. Sign up for a free Beginner account at **https://www.pythonanywhere.com**.
2. Open a **Bash console** and run:
   ```bash
   git clone https://github.com/snehakri474/INT312.git
   cd INT312
   python3.11 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
   *(Prebuilt `frontend/dist` and `backend/seed_snapshot.json.gz` are included, so no Node.js install is needed and the SQLite DB seeds automatically on first WSGI load.)*
3. In the **Web** tab:
   - **Add a new web app** → **Manual configuration** → **Python 3.11**.
   - Set **Virtualenv** to `/home/<your-username>/INT312/.venv`.
   - Edit the **WSGI configuration file** to:
     ```python
     import os
     import sys

     project_home = "/home/<your-username>/INT312"
     if project_home not in sys.path:
         sys.path.insert(0, project_home)

     os.environ.setdefault("SECRET_KEY", "replace-with-a-random-secret")
     os.environ.setdefault("JWT_SECRET_KEY", "replace-with-a-long-jwt-secret")

     from wsgi import application
     ```
   - Click **Reload** and open `https://<your-username>.pythonanywhere.com`.

---

## Future Enhancements

- Hybrid matrix factorization (SVD/ALS) + genome-tag embeddings blended with MapReduce item-CF.
- Full PostgreSQL + Redis deployment configuration via Docker Compose.
- Automated background TMDB poster pre-warming job.
