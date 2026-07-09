"""
app/recommender.py

Generic content recommender that can serve movies, TV shows, and (soon)
anime from the same code, each backed by its own trained TF-IDF space.

Adding a new category (e.g. anime) means: run its own collection/
preprocessing/training notebooks that save artifacts with a matching
prefix, then add one line here — no new recommendation logic needed.
"""

import pickle
import ast
from pathlib import Path
from sklearn.metrics.pairwise import cosine_similarity

MODELS_DIR = Path(__file__).resolve().parent.parent / "models"
POSTER_BASE_URL = "https://image.tmdb.org/t/p/w500"
BACKDROP_BASE_URL = "https://image.tmdb.org/t/p/original"


class ContentRecommender:
    """Loads one content type's artifacts (movies, tv, anime, ...) and
    serves search / recommend / detail lookups against it."""

    def __init__(self, prefix, model_file="recommendation_model.pkl",
                 matrix_file="tfidf_matrix.pkl", indices_file="movie_indices.pkl",
                 vectorizer_file="tfidf_vectorizer.pkl"):
        self.prefix = prefix

        with open(MODELS_DIR / model_file, "rb") as f:
            self.df = pickle.load(f)

        # Defensive fix: if this dataframe was ever saved to CSV and reloaded
        # somewhere in the pipeline, list columns like "genres" come back as
        # their STRING representation (e.g. "['Action', 'Drama']"), not real
        # lists. isinstance(x, list) then silently fails everywhere, which is
        # exactly what caused "0 Genres" on the stats dashboard. Re-parse any
        # such column that's still a string here, once, at load time.
        for col in ("genres", "studios"):
            if col in self.df.columns:
                self.df[col] = self.df[col].apply(
                    lambda v: ast.literal_eval(v) if isinstance(v, str) else v
                )

        with open(MODELS_DIR / matrix_file, "rb") as f:
            self.matrix = pickle.load(f)

        with open(MODELS_DIR / indices_file, "rb") as f:
            self.indices = pickle.load(f)

        # Needed to vectorize free-text queries (e.g. from the "Ask LUMA"
        # natural-language search) into the same space as self.matrix.
        # Wrapped in try/except so older setups without this file saved
        # don't crash on import -- text-query search just won't work.
        self.vectorizer = None
        vectorizer_path = MODELS_DIR / vectorizer_file
        if vectorizer_path.exists():
            with open(vectorizer_path, "rb") as f:
                self.vectorizer = pickle.load(f)

    @staticmethod
    def _image_url(path, base_url):
        if not isinstance(path, str) or not path:
            return None
        if path.startswith("http://") or path.startswith("https://"):
            return path  # already a full URL (e.g. Jikan/anime posters)
        return base_url + path

    def _to_card_dict(self, row, similarity_score=None):
        episodes_val = row.get("episodes")
        total_episodes = int(episodes_val) if episodes_val == episodes_val and episodes_val is not None else None

        return {
            "id": int(row["id"]),
            "content_type": self.prefix,
            "title": row["title"],
            "poster": self._image_url(row.get("poster_path"), POSTER_BASE_URL),
            "backdrop": self._image_url(row.get("backdrop_path"), BACKDROP_BASE_URL),
            "vote_average": round(float(row["vote_average"]), 1) if row.get("vote_average") is not None else None,
            "release_year": int(row["release_year"]) if row.get("release_year") == row.get("release_year") else None,
            "genres": row.get("genres") if isinstance(row.get("genres"), list) else [],
            "overview": row.get("overview"),
            "similarity_score": similarity_score,
            "total_episodes": total_episodes,
        }

    def recommend_from_text(self, text, n=10, min_score=0.03):
        """Vectorizes free-form text (e.g. mood/genre keywords extracted by
        an LLM from a natural-language query) through the same fitted
        TfidfVectorizer used at training time, then finds the closest
        matches by cosine similarity. Used by the 'Ask LUMA' search, where
        there's no single reference title to look up in self.indices.

        Returns [] (not an error) if there's no vectorizer loaded or the
        text is empty -- callers should handle an empty list gracefully.
        """
        if not text or self.vectorizer is None:
            return []

        text_vector = self.vectorizer.transform([text])
        scores = cosine_similarity(text_vector, self.matrix).flatten()

        top_indices = scores.argsort()[::-1][:n]
        results = []
        for i in top_indices:
            if scores[i] < min_score:
                continue
            results.append(self._to_card_dict(self.df.iloc[i], similarity_score=round(float(scores[i]), 3)))

        return results

    def get_id_by_title(self, title):
        """Case-insensitive exact title match -> id, or None if no exact match.
        Used to send a search straight to that title's detail page instead of
        just showing 'similar' results that exclude the title itself."""
        if not title:
            return None

        if title in self.indices:
            idx = self.indices[title]
            return int(self.df.iloc[idx]["id"])

        matches = self.df[self.df["title"].str.lower() == title.strip().lower()]
        if not matches.empty:
            return int(matches.iloc[0]["id"])

        return None

    def search(self, query, limit=10):
        if not query:
            return []

        query = query.strip().lower()
        matches = self.df[self.df["title"].str.lower().str.contains(query, na=False)]
        return matches["title"].head(limit).tolist()

    def search_with_meta(self, query, limit=5):
        """Like search(), but returns id/title/content_type/poster/release_year
        instead of bare titles — needed for the global nav search, which links
        straight to a detail page rather than going through /recommend."""
        if not query:
            return []

        query = query.strip().lower()
        matches = self.df[self.df["title"].str.lower().str.contains(query, na=False)].head(limit)

        return [
            {
                "id": int(row["id"]),
                "title": row["title"],
                "content_type": self.prefix,
                "poster": self._image_url(row.get("poster_path"), POSTER_BASE_URL),
                "release_year": int(row["release_year"]) if row.get("release_year") == row.get("release_year") else None,
            }
            for _, row in matches.iterrows()
        ]

    def _similar_by_idx(self, idx, n):
        scores = cosine_similarity(self.matrix[idx], self.matrix).flatten()
        top_indices = scores.argsort()[::-1]
        top_indices = [i for i in top_indices if i != idx][:n]
        return [
            self._to_card_dict(self.df.iloc[i], similarity_score=round(float(scores[i]), 3))
            for i in top_indices
        ]

    def recommend(self, title, n=5):
        """Similar titles only, excluding the title itself. Used for the
        'You Might Also Like' section on detail pages."""
        if title not in self.indices:
            return [{"title": "Movie Not Found"}]

        idx = self.indices[title]
        return self._similar_by_idx(idx, n)

    def search_and_recommend(self, title, n=5):
        """Used by the search results page: includes the exact match itself
        (tagged is_match=True) followed by similar titles, so results show
        both what you searched for AND recommendations — not just the latter."""
        exact_id = self.get_id_by_title(title)
        if exact_id is None:
            return [{"title": "Movie Not Found"}]

        match_row = self.df[self.df["id"] == exact_id].iloc[0]
        idx = self.df.index[self.df["id"] == exact_id][0]

        match_card = self._to_card_dict(match_row)
        match_card["is_match"] = True

        similar = self._similar_by_idx(idx, n)
        for card in similar:
            card["is_match"] = False

        return [match_card] + similar

    def get_details(self, content_id):
        match = self.df[self.df["id"] == content_id]

        if match.empty:
            return None

        row = match.iloc[0]
        details = self._to_card_dict(row)

        details["original_language"] = row.get("original_language")
        details["popularity"] = round(float(row["popularity"]), 1) if row.get("popularity") is not None else None
        details["vote_count"] = int(row["vote_count"]) if row.get("vote_count") == row.get("vote_count") else None
        details["release_date"] = str(row.get("release_date")) if row.get("release_date") == row.get("release_date") else None

        similar = self.recommend(row["title"], n=6)
        details["similar_movies"] = similar if similar and similar[0].get("title") != "Movie Not Found" else []

        return details

    def top_rated(self, n=10):
        top = self.df.sort_values("vote_average", ascending=False).head(n)
        return [self._to_card_dict(row) for _, row in top.iterrows()]

    def stats(self):
        genres = set()
        for g in self.df["genres"]:
            if isinstance(g, list):
                genres.update(g)

        return {
            "total": len(self.df),
            "total_languages": self.df["original_language"].nunique(),
            "total_genres": len(genres),
            "average_rating": round(self.df["vote_average"].mean(), 2),
        }


# ---------------------------------------------------------------------------
# Movie recommender (existing artifacts, unchanged filenames)
# ---------------------------------------------------------------------------

_movie_recommender = ContentRecommender(
    prefix="movie",
    model_file="recommendation_model.pkl",
    matrix_file="tfidf_matrix.pkl",
    indices_file="movie_indices.pkl",
    vectorizer_file="tfidf_vectorizer.pkl",
)


def search_movie(query, limit=10):
    return _movie_recommender.search(query, limit=limit)


def recommend_movies(title, n=5):
    return _movie_recommender.recommend(title, n=n)


def search_and_recommend_movies(title, n=5):
    return _movie_recommender.search_and_recommend(title, n=n)


def get_movie_details(movie_id):
    return _movie_recommender.get_details(movie_id)


# ---------------------------------------------------------------------------
# TV recommender (new, from 07/08/09_TV_*.ipynb)
# ---------------------------------------------------------------------------

_tv_recommender = ContentRecommender(
    prefix="tv",
    model_file="tv_recommendation_model.pkl",
    matrix_file="tv_tfidf_matrix.pkl",
    indices_file="tv_indices.pkl",
    vectorizer_file="tv_tfidf_vectorizer.pkl",
)


def search_tv(query, limit=10):
    return _tv_recommender.search(query, limit=limit)


def recommend_tv(title, n=5):
    return _tv_recommender.recommend(title, n=n)


def search_and_recommend_tv(title, n=5):
    return _tv_recommender.search_and_recommend(title, n=n)


def get_tv_details(tv_id):
    return _tv_recommender.get_details(tv_id)


# ---------------------------------------------------------------------------
# Anime recommender (new, from 10/11/12_Anime_*.ipynb — sourced from Jikan/MAL)
# ---------------------------------------------------------------------------

_anime_recommender = ContentRecommender(
    prefix="anime",
    model_file="anime_recommendation_model.pkl",
    matrix_file="anime_tfidf_matrix.pkl",
    indices_file="anime_indices.pkl",
    vectorizer_file="anime_tfidf_vectorizer.pkl",
)


def search_anime(query, limit=10):
    return _anime_recommender.search(query, limit=limit)


def recommend_anime(title, n=5):
    return _anime_recommender.recommend(title, n=n)


def search_and_recommend_anime(title, n=5):
    return _anime_recommender.search_and_recommend(title, n=n)


def get_anime_details(anime_id):
    return _anime_recommender.get_details(anime_id)


# ---------------------------------------------------------------------------
# Global search — searches movies, TV, and anime at once for the nav bar
# ---------------------------------------------------------------------------

def global_search(query, limit_per_type=4):
    """Returns up to `limit_per_type` matches from each catalog, tagged with
    content_type, so the nav search dropdown can show mixed results and link
    straight to the correct detail page for whichever type matched."""
    results = []
    results += _movie_recommender.search_with_meta(query, limit=limit_per_type)
    results += _tv_recommender.search_with_meta(query, limit=limit_per_type)
    results += _anime_recommender.search_with_meta(query, limit=limit_per_type)
    return results
