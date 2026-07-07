from flask import Flask, render_template, request, redirect, url_for, abort, session, jsonify
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash

from app.recommender import (
    recommend_movies, get_movie_details, search_movie,
    recommend_tv, get_tv_details, search_tv,
    recommend_anime, get_anime_details, search_anime,
    search_and_recommend_movies, search_and_recommend_tv, search_and_recommend_anime,
    global_search,
    _movie_recommender, _tv_recommender, _anime_recommender,
)
from app import database as db
from app.query_parser import parse_natural_query
from config import SECRET_KEY

import random
import logging
from pathlib import Path

# ===============================
# Logging
# ===============================

Path("logs").mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("logs/app.log"),
        logging.StreamHandler(),
    ],
)

logger = logging.getLogger("luma_ai")

app = Flask(__name__)
app.secret_key = SECRET_KEY

db.init_db()


# ===============================
# Auth helpers
# ===============================

def login_required(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login", next=request.path))
        return view_func(*args, **kwargs)
    return wrapped


@app.context_processor
def inject_globals():
    """Makes `active_nav` and `current_user` available in every template."""
    tv_endpoints = {"tv_home", "tv_recommend", "tv_detail", "tv_search"}
    anime_endpoints = {"anime_home", "anime_recommend", "anime_detail", "anime_search"}
    ask_endpoints = {"ask_home", "ask_search"}

    if request.endpoint in tv_endpoints:
        active_nav = "tv"
    elif request.endpoint in anime_endpoints:
        active_nav = "anime"
    elif request.endpoint in ask_endpoints:
        active_nav = "ask"
    else:
        active_nav = "movies"

    current_user = None
    if "user_id" in session:
        current_user = {"id": session["user_id"], "username": session.get("username")}

    return {"active_nav": active_nav, "current_user": current_user}


# ===============================
# Home Page (Movies)
# ===============================

@app.route("/")
def home():

    stats = _movie_recommender.stats()

    return render_template(
        "index.html",
        total_movies=stats["total"],
        total_languages=stats["total_languages"],
        total_genres=stats["total_genres"],
        average_rating=stats["average_rating"],
        top_movies=_movie_recommender.top_rated(10),
    )


# ===============================
# Movie Search / Recommend
# ===============================

@app.route("/recommend", methods=["GET", "POST"])
def recommend():

    if request.method == "POST":
        movie_name = request.form.get("query", "").strip()
    else:
        movie_name = request.args.get("query", "").strip()

    recommendations = search_and_recommend_movies(movie_name)
    stats = _movie_recommender.stats()

    if recommendations and recommendations[0].get("title") == "Movie Not Found":
        logger.warning(f"Movie not found: '{movie_name}'")
    else:
        logger.info(f"Search served for movie: '{movie_name}'")

    return render_template(
        "index.html",
        movie=movie_name,
        recommendations=recommendations,
        total_movies=stats["total"],
        total_languages=stats["total_languages"],
        total_genres=stats["total_genres"],
        average_rating=stats["average_rating"],
        top_movies=_movie_recommender.top_rated(10),
    )


# ===============================
# Movie Detail Page
# ===============================

@app.route("/movie/<int:movie_id>")
def movie_detail(movie_id):

    movie = get_movie_details(movie_id)

    if movie is None:
        abort(404)

    library_item = None
    if "user_id" in session:
        library_item = db.get_library_item(session["user_id"], "movie", movie_id)

    return render_template("movie_detail.html", movie=movie, library_item=library_item)


# ===============================
# TV Home Page
# ===============================

@app.route("/tv")
def tv_home():

    stats = _tv_recommender.stats()

    return render_template(
        "tv.html",
        total_shows=stats["total"],
        total_languages=stats["total_languages"],
        total_genres=stats["total_genres"],
        average_rating=stats["average_rating"],
        top_shows=_tv_recommender.top_rated(10),
    )


# ===============================
# TV Search / Recommend
# ===============================

@app.route("/tv/recommend", methods=["GET", "POST"])
def tv_recommend():

    if request.method == "POST":
        show_name = request.form.get("query", "").strip()
    else:
        show_name = request.args.get("query", "").strip()

    recommendations = search_and_recommend_tv(show_name)
    stats = _tv_recommender.stats()

    return render_template(
        "tv.html",
        show=show_name,
        recommendations=recommendations,
        total_shows=stats["total"],
        total_languages=stats["total_languages"],
        total_genres=stats["total_genres"],
        average_rating=stats["average_rating"],
        top_shows=_tv_recommender.top_rated(10),
    )


# ===============================
# TV Detail Page
# ===============================

@app.route("/tv/<int:show_id>")
def tv_detail(show_id):

    show = get_tv_details(show_id)

    if show is None:
        abort(404)

    library_item = None
    if "user_id" in session:
        library_item = db.get_library_item(session["user_id"], "tv", show_id)

    return render_template("tv_detail.html", movie=show, library_item=library_item)


# ===============================
# Random Movie
# ===============================

@app.route("/random")
def random_movie():

    title = random.choice(_movie_recommender.df["title"].tolist())
    return redirect(url_for("recommend", query=title))


# ===============================
# Search (autocomplete)
# ===============================

@app.route("/search")
def search():

    keyword = request.args.get("q", "").strip()
    return search_movie(keyword)


@app.route("/tv/search")
def tv_search():

    keyword = request.args.get("q", "").strip()
    return search_tv(keyword)


# ===============================
# Anime Home Page
# ===============================

@app.route("/anime")
def anime_home():

    stats = _anime_recommender.stats()

    return render_template(
        "anime.html",
        total_anime=stats["total"],
        total_languages=stats["total_languages"],
        total_genres=stats["total_genres"],
        average_rating=stats["average_rating"],
        top_anime=_anime_recommender.top_rated(10),
    )


# ===============================
# Anime Search / Recommend
# ===============================

@app.route("/anime/recommend", methods=["GET", "POST"])
def anime_recommend():

    if request.method == "POST":
        anime_title = request.form.get("query", "").strip()
    else:
        anime_title = request.args.get("query", "").strip()

    recommendations = search_and_recommend_anime(anime_title)
    stats = _anime_recommender.stats()

    return render_template(
        "anime.html",
        anime=anime_title,
        recommendations=recommendations,
        total_anime=stats["total"],
        total_languages=stats["total_languages"],
        total_genres=stats["total_genres"],
        average_rating=stats["average_rating"],
        top_anime=_anime_recommender.top_rated(10),
    )


# ===============================
# Anime Detail Page
# ===============================

@app.route("/anime/<int:anime_id>")
def anime_detail(anime_id):

    anime = get_anime_details(anime_id)

    if anime is None:
        abort(404)

    library_item = None
    if "user_id" in session:
        library_item = db.get_library_item(session["user_id"], "anime", anime_id)

    return render_template("anime_detail.html", movie=anime, library_item=library_item)


@app.route("/anime/search")
def anime_search():

    keyword = request.args.get("q", "").strip()
    return search_anime(keyword)


# ===============================
# Global Search (nav bar)
# ===============================

@app.route("/api/search")
def api_global_search():

    keyword = request.args.get("q", "").strip()
    results = global_search(keyword)

    url_builders = {
        "movie": lambda r: url_for("movie_detail", movie_id=r["id"]),
        "tv": lambda r: url_for("tv_detail", show_id=r["id"]),
        "anime": lambda r: url_for("anime_detail", anime_id=r["id"]),
    }

    for r in results:
        r["url"] = url_builders[r["content_type"]](r)

    return results


# ===============================
# Ask LUMA (natural language search)
# ===============================

_RECOMMENDER_BY_TYPE = {
    "movie": _movie_recommender,
    "tv": _tv_recommender,
    "anime": _anime_recommender,
}

_DETAIL_URL_BUILDERS = {
    "movie": lambda r: url_for("movie_detail", movie_id=r["id"]),
    "tv": lambda r: url_for("tv_detail", show_id=r["id"]),
    "anime": lambda r: url_for("anime_detail", anime_id=r["id"]),
}


@app.route("/ask")
def ask_home():
    return render_template("ask.html")


@app.route("/ask/search", methods=["POST"])
def ask_search():

    query_text = request.form.get("query", "").strip()

    if not query_text:
        return render_template("ask.html")

    parsed = parse_natural_query(query_text)

    if parsed.get("error"):
        logger.warning(f"Ask LUMA query parsing issue: {parsed['error']}")

    content_type = parsed.get("content_type") or "movie"
    recommender = _RECOMMENDER_BY_TYPE.get(content_type, _movie_recommender)

    results = []

    # If a specific reference title was named and it's an exact match in
    # this category, use the existing search_and_recommend flow (shows the
    # matched title itself + similar ones). Otherwise fall back to vectorizing
    # the extracted search terms directly.
    reference_title = parsed.get("reference_title")
    if reference_title and recommender.get_id_by_title(reference_title) is not None:
        results = recommender.search_and_recommend(reference_title, n=8)
    else:
        search_terms = parsed.get("search_terms") or query_text
        results = recommender.recommend_from_text(search_terms, n=8)

    # Soft post-filter: drop results whose genres/overview mention excluded terms
    exclude_terms = [t.lower() for t in (parsed.get("exclude_terms") or [])]
    if exclude_terms and results:
        def is_excluded(item):
            haystack = " ".join(item.get("genres") or []).lower() + " " + (item.get("overview") or "").lower()
            return any(term in haystack for term in exclude_terms)
        results = [r for r in results if r.get("title") != "Movie Not Found" and not is_excluded(r)]

    # Optional min_rating filter
    min_rating = parsed.get("min_rating")
    if min_rating:
        results = [r for r in results if (r.get("vote_average") or 0) >= min_rating]

    for r in results:
        if r.get("title") != "Movie Not Found":
            r["detail_url"] = _DETAIL_URL_BUILDERS[r["content_type"]](r)

    logger.info(f"Ask LUMA query: '{query_text}' -> content_type={content_type}, "
                f"reference={reference_title}, {len(results)} results")

    return render_template(
        "ask.html",
        query_text=query_text,
        parsed=parsed,
        content_type=content_type,
        results=results,
    )


# ===============================
# Auth: Sign Up / Login / Logout
# ===============================

@app.route("/signup", methods=["GET", "POST"])
def signup():

    if "user_id" in session:
        return redirect(url_for("profile"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        error = None
        if len(username) < 3:
            error = "Username must be at least 3 characters."
        elif "@" not in email:
            error = "Enter a valid email."
        elif len(password) < 6:
            error = "Password must be at least 6 characters."

        if error:
            return render_template("signup.html", error=error, username=username, email=email)

        password_hash = generate_password_hash(password)
        ok, err = db.create_user(username, email, password_hash)

        if not ok:
            return render_template("signup.html", error=err, username=username, email=email)

        user = db.get_user_by_username(username)
        session["user_id"] = user["id"]
        session["username"] = user["username"]
        logger.info(f"New user signed up: {username}")
        return redirect(url_for("profile"))

    return render_template("signup.html")


@app.route("/login", methods=["GET", "POST"])
def login():

    if "user_id" in session:
        return redirect(url_for("profile"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        user = db.get_user_by_username(username)

        if user is None or not check_password_hash(user["password_hash"], password):
            return render_template("login.html", error="Incorrect username or password.", username=username)

        session["user_id"] = user["id"]
        session["username"] = user["username"]
        logger.info(f"User logged in: {username}")

        next_url = request.args.get("next") or url_for("profile")
        return redirect(next_url)

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


# ===============================
# Profile / Library dashboard
# ===============================

@app.route("/profile")
@login_required
def profile():

    user_id = session["user_id"]
    wishlist = db.get_user_library(user_id, status="wishlist")
    watched = db.get_user_library(user_id, status="watched")
    stats = db.get_user_stats(user_id)

    return render_template(
        "profile.html",
        wishlist=wishlist,
        watched=watched,
        stats=stats,
    )


# ===============================
# Library actions (AJAX)
# ===============================

@app.route("/library/add", methods=["POST"])
@login_required
def library_add():
    """Add to wishlist. Expects JSON: content_type, content_id, title, poster, total_episodes(optional)."""
    payload = request.get_json(force=True)

    db.upsert_library_item(
        user_id=session["user_id"],
        content_type=payload["content_type"],
        content_id=int(payload["content_id"]),
        title=payload["title"],
        poster=payload.get("poster"),
        status="wishlist",
        total_episodes=payload.get("total_episodes"),
    )
    return jsonify({"ok": True, "status": "wishlist"})


@app.route("/library/watched", methods=["POST"])
@login_required
def library_watched():
    """Mark as watched. Expects JSON: content_type, content_id, title, poster,
    optional episodes_watched, total_episodes, hours_watched."""
    payload = request.get_json(force=True)

    db.upsert_library_item(
        user_id=session["user_id"],
        content_type=payload["content_type"],
        content_id=int(payload["content_id"]),
        title=payload["title"],
        poster=payload.get("poster"),
        status="watched",
        episodes_watched=payload.get("episodes_watched"),
        total_episodes=payload.get("total_episodes"),
        hours_watched=payload.get("hours_watched"),
    )
    return jsonify({"ok": True, "status": "watched"})


@app.route("/library/progress", methods=["POST"])
@login_required
def library_progress():
    """Update episodes_watched / hours_watched on an existing library item."""
    payload = request.get_json(force=True)

    db.upsert_library_item(
        user_id=session["user_id"],
        content_type=payload["content_type"],
        content_id=int(payload["content_id"]),
        title=payload.get("title", ""),
        poster=payload.get("poster"),
        episodes_watched=payload.get("episodes_watched"),
        hours_watched=payload.get("hours_watched"),
    )
    return jsonify({"ok": True})


@app.route("/library/remove", methods=["POST"])
@login_required
def library_remove():
    payload = request.get_json(force=True)

    db.remove_library_item(
        user_id=session["user_id"],
        content_type=payload["content_type"],
        content_id=int(payload["content_id"]),
    )
    return jsonify({"ok": True})


# ===============================
# Error Handlers
# ===============================

@app.errorhandler(404)
def not_found(e):
    return render_template("404.html"), 404


@app.errorhandler(500)
def server_error(e):
    logger.exception("Unhandled server error")
    return render_template("500.html"), 500


# ===============================
# Run App
# ===============================

if __name__ == "__main__":
    app.run(debug=True)
