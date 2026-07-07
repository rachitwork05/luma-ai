# 🎬 LUMA AI

**LUMA AI** is a content-based recommendation engine covering movies, TV series, and anime.
Search for something you like, and it finds similar titles using TF-IDF + cosine similarity over
genres, plot summaries, and (for anime) studios — no user ratings or collaborative filtering
required, so it works well even with no user history.

> Built as an end-to-end data science + web app project: data collection → cleaning → model
> training → a Flask app serving the results, all in one repo.

---

## Features

- 🔍 **Content-based recommendations** for movies, TV series, and anime, each with an independently
  trained similarity model
- ✨ **"Ask LUMA" natural-language search** — describe what you want in plain English (e.g. "something
  like Breaking Bad but funnier, not too violent") and an LLM (Claude, via the Anthropic API) parses
  it into structured intent, which is then matched against the real dataset by the existing TF-IDF
  recommender. The LLM only interprets the request — it never invents recommendations, so results
  are always real titles that exist in the catalog. Falls back to plain keyword matching if no API
  key is configured.
- 🌐 **Global search** in the nav bar — search across all three categories at once and jump
  straight to a title's detail page
- 👤 **User accounts** with a personal wishlist, watched tracking, and episode/hours progress logging
- 🎞️ **Per-title detail pages** with backdrop banner, rating, genres, and a "You might also like"
  section
- 📊 **Dashboard stats** (catalog size, languages, genres, average rating) computed live from the
  loaded dataset
- ⚡ **Debounced, keyboard-navigable autocomplete** on every search box
- 🎨 Colorful, glassmorphic UI with animated rating rings, genre pills, and scroll-reveal cards across
  all three categories

---

## Architecture

```
                    ┌─────────────────────────────────────────┐
                    │              Data Sources                │
                    │   TMDb API (movies, TV)  ·  Jikan/MAL API (anime)  │
                    └───────────────────┬───────────────────────┘
                                        │
                     notebooks/  (collection → preprocessing → training)
                                        │
                                        ▼
                    ┌─────────────────────────────────────────┐
                    │      models/  (per category, prefixed)   │
                    │  {prefix}_recommendation_model.pkl        │
                    │  {prefix}_tfidf_matrix.pkl                │
                    │  {prefix}_indices.pkl                     │
                    └───────────────────┬───────────────────────┘
                                        │
                                        ▼
                    ┌─────────────────────────────────────────┐
                    │   app/recommender.py — ContentRecommender │
                    │   one class, three instances              │
                    │   (movie / tv / anime)                     │
                    └───────────────────┬───────────────────────┘
                                        │
                                        ▼
                    ┌─────────────────────────────────────────┐
                    │              app.py (Flask)               │
                    │   /  /recommend  /movie/<id>               │
                    │   /tv  /tv/recommend  /tv/<id>             │
                    │   /anime  /anime/recommend  /anime/<id>    │
                    │   /api/search  (global, cross-category)    │
                    └─────────────────────────────────────────┘
```

**Why a single `ContentRecommender` class instead of separate movie/TV/anime code paths:**
adding a new category means writing its own collection/preprocessing/training notebooks and
instantiating one more `ContentRecommender` — not duplicating recommendation logic a third time.

**Why similarity is computed on demand instead of precomputed:** an N×N similarity matrix grows
quadratically with catalog size. Computing `cosine_similarity(matrix[i], matrix)` per request
instead of precomputing the whole grid keeps memory flat regardless of how large any one catalog
gets — important once you're running three separate catalogs side by side.

---

## Tech Stack

| Layer          | Tools |
|----------------|-------|
| Data collection | TMDb API (movies, TV), Jikan API (anime, unofficial MyAnimeList wrapper) |
| Data processing | pandas, numpy |
| Model           | scikit-learn (`TfidfVectorizer`, `cosine_similarity`) |
| Backend         | Flask |
| Frontend        | Vanilla HTML/CSS/JS (no framework) |

---

## Project Structure

```
LUMA-AI/
├── app.py                     # Flask app — all routes
├── config.py                  # Loads secrets from .env
├── requirements.txt
├── .env.example                # Copy to .env and add your TMDb key
│
├── app/
│   ├── __init__.py
│   └── recommender.py          # ContentRecommender class + movie/tv/anime instances
│
├── notebooks/
│   ├── 01_Data_Collection.ipynb        # Movies: TMDb popular/top_rated/discover
│   ├── 02_Data_Preprocessing.ipynb
│   ├── 03_Model_Training.ipynb
│   ├── 07_TV_Data_Collection.ipynb     # TV: TMDb /tv endpoints
│   ├── 08_TV_Preprocessing.ipynb
│   ├── 09_TV_Model_Training.ipynb
│   ├── 10_Anime_Data_Collection.ipynb  # Anime: Jikan/MAL
│   ├── 11_Anime_Preprocessing.ipynb
│   └── 12_Anime_Model_Training.ipynb
│
├── data/                       # Generated by the notebooks (gitignored)
├── models/                     # Generated by the notebooks (gitignored)
├── logs/                       # app.log (gitignored)
│
├── templates/
│   ├── _nav.html                # Shared nav + global search, included on every page
│   ├── index.html / tv.html / anime.html
│   ├── movie_detail.html / tv_detail.html / anime_detail.html
│   └── 404.html / 500.html
│
└── static/
    ├── css/style.css
    └── js/script.js
```

---

## Setup

**1. Clone and install dependencies**

```bash
git clone <your-repo-url>
cd LUMA-AI
pip install -r requirements.txt
```

**2. Add your TMDb API key**

```bash
cp .env.example .env
```

Edit `.env` and paste in a free key from [themoviedb.org/settings/api](https://www.themoviedb.org/settings/api).
Anime data uses the Jikan API, which needs no key.

**3. Run the notebooks to generate data and models**

The `data/` and `models/` folders are gitignored — they're generated, not committed. Run the
notebooks in order (each stage depends on the previous one's output):

```
01 → 02 → 03   (movies)
07 → 08 → 09   (TV)
10 → 11 → 12   (anime)
```

Each collection notebook makes hundreds of API calls with a short delay between them to respect
rate limits — expect each to take a few minutes.

**4. Run the app**

```bash
python app.py
```

Visit `http://localhost:5000`.

---

## How Recommendations Work

For each category, the pipeline:

1. Combines each title's genres (+ studios, for anime) and overview into one text blob
   (`combined_features`)
2. Vectorizes that text with TF-IDF (`TfidfVectorizer`, capped at 5,000 features, English stop
   words removed)
3. At request time, computes cosine similarity between the searched title's vector and every other
   title in that category, and returns the highest-scoring matches

This is **content-based filtering** — it works from a title's own attributes, not from what other
users liked. That means it works from day one with no user interaction history, but it also means
it won't pick up on patterns collaborative filtering would catch (e.g. "people who liked X also
liked Y" for reasons not captured in genre/plot text).

---

## Possible Future Improvements

- Collaborative filtering or a hybrid model, once/if user rating data exists
- Cast/crew as a similarity signal, not just genre + overview
- Pagination for search results and top-rated lists
- User accounts + watchlists
- Caching layer (Redis) in front of `/api/search` for high-traffic use

---

## License

This project is for educational/portfolio purposes. Movie and TV data via
[TMDb](https://www.themoviedb.org/) (this product uses the TMDb API but is not endorsed or
certified by TMDb). Anime data via [Jikan](https://jikan.moe/), an unofficial MyAnimeList API.
