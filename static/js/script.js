/* ==========================================
   LUMA AI - Interactive behaviors
========================================== */

document.addEventListener("DOMContentLoaded", function () {

    /* ---------- Autocomplete + submit loading, per search form ---------- */
    /* There can be more than one on the page: the top search bar, and the
       "search another movie" bar shown after results. Each gets its own
       independent state. */

    function initSearchForm(form) {

        const input = form.querySelector(".movie-search-input");
        const suggestions = form.querySelector(".suggestions");
        const btn = form.querySelector(".recommend-btn");
        const searchUrl = form.dataset.searchUrl || "/search";

        if (!input || !suggestions) return;

        let debounceTimer = null;
        let activeIndex = -1;
        let currentItems = [];

        function escapeHtml(str) {
            return str.replace(/[&<>"']/g, function (c) {
                return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
            });
        }

        function highlightMatch(text, query) {
            const safeText = escapeHtml(text);
            const safeQuery = escapeHtml(query).replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
            if (!safeQuery) return safeText;
            const regex = new RegExp("(" + safeQuery + ")", "ig");
            return safeText.replace(regex, "<mark>$1</mark>");
        }

        function closeSuggestions() {
            suggestions.classList.remove("is-visible");
            suggestions.innerHTML = "";
            activeIndex = -1;
            currentItems = [];
        }

        function setActive(index) {
            const items = suggestions.querySelectorAll(".suggestion:not(.is-empty)");
            items.forEach(function (el) { el.classList.remove("is-active"); });
            if (index >= 0 && index < items.length) {
                items[index].classList.add("is-active");
                items[index].scrollIntoView({ block: "nearest" });
            }
            activeIndex = index;
        }

        function renderLoading() {
            suggestions.innerHTML = '<div class="suggestion is-empty">Searching…</div>';
            suggestions.classList.add("is-visible");
        }

        function renderResults(movies, query) {
            suggestions.innerHTML = "";
            currentItems = movies;

            if (!movies.length) {
                suggestions.innerHTML = '<div class="suggestion is-empty">No matches found</div>';
                suggestions.classList.add("is-visible");
                return;
            }

            movies.forEach(function (movie) {
                const div = document.createElement("div");
                div.className = "suggestion";
                div.innerHTML = highlightMatch(movie, query);
                div.addEventListener("click", function () {
                    input.value = movie;
                    closeSuggestions();
                    input.focus();
                });
                suggestions.appendChild(div);
            });

            suggestions.classList.add("is-visible");
        }

        input.addEventListener("keydown", function (e) {
            const items = suggestions.querySelectorAll(".suggestion:not(.is-empty)");
            if (!items.length) return;

            if (e.key === "ArrowDown") {
                e.preventDefault();
                setActive((activeIndex + 1) % items.length);
            } else if (e.key === "ArrowUp") {
                e.preventDefault();
                setActive((activeIndex - 1 + items.length) % items.length);
            } else if (e.key === "Enter") {
                if (activeIndex >= 0 && currentItems[activeIndex]) {
                    e.preventDefault();
                    input.value = currentItems[activeIndex];
                    closeSuggestions();
                }
            } else if (e.key === "Escape") {
                closeSuggestions();
            }
        });

        input.addEventListener("keyup", function (e) {
            if (["ArrowDown", "ArrowUp", "Enter", "Escape"].includes(e.key)) return;

            const query = input.value.trim();

            clearTimeout(debounceTimer);

            if (query.length < 2) {
                closeSuggestions();
                return;
            }

            renderLoading();

            debounceTimer = setTimeout(async function () {
                try {
                    const response = await fetch(searchUrl + "?q=" + encodeURIComponent(query));
                    const movies = await response.json();
                    renderResults(movies, query);
                } catch (err) {
                    suggestions.innerHTML = '<div class="suggestion is-empty">Search unavailable, try again</div>';
                    suggestions.classList.add("is-visible");
                }
            }, 300);
        });

        document.addEventListener("click", function (e) {
            if (e.target !== input && !suggestions.contains(e.target)) {
                closeSuggestions();
            }
        });

        if (btn) {
            form.addEventListener("submit", function () {
                if (!input.value.trim()) return;
                btn.classList.add("is-loading");
                btn.disabled = true;
            });
        }
    }

    document.querySelectorAll(".recommend-form").forEach(initSearchForm);

    // Ask LUMA example chips
    document.querySelectorAll(".chip[data-fill]").forEach(function (chip) {
        chip.addEventListener("click", function () {
            const textarea = document.querySelector(".ask-input");
            if (textarea) {
                textarea.value = chip.dataset.fill;
                textarea.focus();
            }
        });
    });

    /* ---------- Global nav search (searches movies + TV + anime at once) ---------- */

    function initGlobalSearch() {
        const input = document.getElementById("global-search-input");
        const suggestions = document.getElementById("global-search-suggestions");

        if (!input || !suggestions) return;

        let debounceTimer = null;

        const TYPE_LABEL = { movie: "🎬 Movie", tv: "📺 TV", anime: "⛩️ Anime" };

        function close() {
            suggestions.classList.remove("is-visible");
            suggestions.innerHTML = "";
        }

        function renderLoading() {
            suggestions.innerHTML = '<div class="suggestion is-empty">Searching…</div>';
            suggestions.classList.add("is-visible");
        }

        function renderResults(results) {
            suggestions.innerHTML = "";

            if (!results.length) {
                suggestions.innerHTML = '<div class="suggestion is-empty">No matches found</div>';
                suggestions.classList.add("is-visible");
                return;
            }

            results.forEach(function (item) {
                const div = document.createElement("div");
                div.className = "suggestion suggestion--global";
                div.innerHTML =
                    '<span class="suggestion-type">' + (TYPE_LABEL[item.content_type] || item.content_type) + '</span>' +
                    '<span class="suggestion-title">' + item.title + '</span>' +
                    (item.release_year ? '<span class="suggestion-year">' + item.release_year + '</span>' : '');
                div.addEventListener("click", function () {
                    window.location.href = item.url;
                });
                suggestions.appendChild(div);
            });

            suggestions.classList.add("is-visible");
        }

        input.addEventListener("keyup", function (e) {
            const query = input.value.trim();

            clearTimeout(debounceTimer);

            if (query.length < 2) {
                close();
                return;
            }

            renderLoading();

            debounceTimer = setTimeout(async function () {
                try {
                    const response = await fetch("/api/search?q=" + encodeURIComponent(query));
                    const results = await response.json();
                    renderResults(results);
                } catch (err) {
                    suggestions.innerHTML = '<div class="suggestion is-empty">Search unavailable, try again</div>';
                    suggestions.classList.add("is-visible");
                }
            }, 300);
        });

        document.addEventListener("click", function (e) {
            if (e.target !== input && !suggestions.contains(e.target)) {
                close();
            }
        });
    }

    initGlobalSearch();

    /* ---------- Toast for "Movie Not Found" ---------- */

    const toast = document.getElementById("toast");
    const errorNode = document.querySelector(".error");

    if (toast && errorNode) {
        toast.textContent = "🎬 Couldn't find that movie — try another title.";
        requestAnimationFrame(function () {
            toast.classList.add("is-visible");
        });
        setTimeout(function () {
            toast.classList.remove("is-visible");
        }, 4000);
    }

    /* ---------- Animated stat counters ---------- */

    const counters = document.querySelectorAll(".counter");

    function animateCounter(el) {
        const target = parseFloat(el.dataset.target) || 0;
        const decimals = parseInt(el.dataset.decimal || "0", 10);
        const duration = 1200;
        const start = performance.now();

        function tick(now) {
            const progress = Math.min((now - start) / duration, 1);
            const eased = 1 - Math.pow(1 - progress, 3);
            const value = target * eased;
            el.textContent = decimals ? value.toFixed(decimals) : Math.round(value).toLocaleString();
            if (progress < 1) {
                requestAnimationFrame(tick);
            } else {
                el.textContent = decimals ? target.toFixed(decimals) : Math.round(target).toLocaleString();
            }
        }

        requestAnimationFrame(tick);
    }

    if (counters.length && "IntersectionObserver" in window) {
        const counterObserver = new IntersectionObserver(function (entries, observer) {
            entries.forEach(function (entry) {
                if (entry.isIntersecting) {
                    animateCounter(entry.target);
                    observer.unobserve(entry.target);
                }
            });
        }, { threshold: 0.4 });

        counters.forEach(function (c) { counterObserver.observe(c); });
    } else {
        counters.forEach(animateCounter);
    }

    /* ---------- Rating rings ---------- */

    const RING_CIRCUMFERENCE = 106.8; // 2 * PI * r(17)

    document.querySelectorAll(".rating-ring").forEach(function (ring) {
        const score = parseFloat(ring.dataset.score) || 0;
        const fill = ring.querySelector(".ring-fill");
        if (!fill) return;
        const fraction = Math.max(0, Math.min(score / 10, 1));
        const offset = RING_CIRCUMFERENCE * (1 - fraction);
        fill.style.strokeDashoffset = RING_CIRCUMFERENCE;

        if ("IntersectionObserver" in window) {
            const ringObserver = new IntersectionObserver(function (entries, observer) {
                entries.forEach(function (entry) {
                    if (entry.isIntersecting) {
                        fill.style.strokeDashoffset = offset;
                        observer.unobserve(entry.target);
                    }
                });
            }, { threshold: 0.3 });
            ringObserver.observe(ring);
        } else {
            fill.style.strokeDashoffset = offset;
        }
    });

    /* ---------- Match bar fill ---------- */

    document.querySelectorAll(".match-bar-fill").forEach(function (bar) {
        let raw = parseFloat(bar.dataset.match) || 0;
        if (raw <= 1) raw *= 100;
        raw = Math.max(0, Math.min(raw, 100));

        if ("IntersectionObserver" in window) {
            const barObserver = new IntersectionObserver(function (entries, observer) {
                entries.forEach(function (entry) {
                    if (entry.isIntersecting) {
                        bar.style.width = raw + "%";
                        observer.unobserve(entry.target);
                    }
                });
            }, { threshold: 0.3 });
            barObserver.observe(bar);
        } else {
            bar.style.width = raw + "%";
        }
    });

    /* ---------- Scroll-reveal for movie cards ---------- */

    const revealCards = document.querySelectorAll(".reveal-card");

    if (revealCards.length && "IntersectionObserver" in window) {
        const revealObserver = new IntersectionObserver(function (entries, observer) {
            entries.forEach(function (entry) {
                if (entry.isIntersecting) {
                    entry.target.classList.add("is-visible");
                    observer.unobserve(entry.target);
                }
            });
        }, { threshold: 0.15 });

        revealCards.forEach(function (card, i) {
            card.style.transitionDelay = Math.min(i % 8, 8) * 60 + "ms";
            revealObserver.observe(card);
        });
    } else {
        revealCards.forEach(function (card) { card.classList.add("is-visible"); });
    }

    /* ---------- Back to top button ---------- */

    const backToTop = document.getElementById("back-to-top");

    if (backToTop) {
        window.addEventListener("scroll", function () {
            if (window.scrollY > 500) {
                backToTop.classList.add("is-visible");
            } else {
                backToTop.classList.remove("is-visible");
            }
        });

        backToTop.addEventListener("click", function () {
            window.scrollTo({ top: 0, behavior: "smooth" });
        });
    }

    /* ---------- Library actions: wishlist / watched / progress / remove ---------- */

    const isLoggedIn = document.body.dataset.loggedIn === "true";

    function showToast(message) {
        const toast = document.getElementById("toast");
        if (!toast) return;
        toast.textContent = message;
        toast.classList.add("is-visible");
        setTimeout(function () { toast.classList.remove("is-visible"); }, 2500);
    }

    async function postJSON(url, body) {
        const res = await fetch(url, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body),
        });
        if (res.status === 302 || res.redirected) {
            window.location.href = "/login";
            return null;
        }
        return res.json();
    }

    function requireLogin() {
        window.location.href = "/login";
    }

    // Quick "♡" wishlist buttons on movie cards (homepage grids)
    document.querySelectorAll(".wishlist-btn").forEach(function (btn) {
        btn.addEventListener("click", async function (e) {
            e.preventDefault();
            e.stopPropagation();

            if (!isLoggedIn) return requireLogin();

            const { contentType, id, title, poster } = btn.dataset;
            btn.classList.add("is-loading-heart");

            try {
                await postJSON("/library/add", {
                    content_type: contentType,
                    content_id: id,
                    title: title,
                    poster: poster,
                });
                btn.classList.add("is-active");
                btn.textContent = "♥";
                showToast(`Added "${title}" to your wishlist`);
            } catch (err) {
                showToast("Something went wrong — try again");
            } finally {
                btn.classList.remove("is-loading-heart");
            }
        });
    });

    // Detail page: Add to Wishlist / Mark as Watched
    document.querySelectorAll(".detail-actions").forEach(function (box) {
        const { contentType, id, title, poster, totalEpisodes } = box.dataset;
        const wishlistBtn = box.querySelector(".detail-wishlist-btn");
        const watchedBtn = box.querySelector(".detail-watched-btn");

        if (wishlistBtn) {
            wishlistBtn.addEventListener("click", async function () {
                if (!isLoggedIn) return requireLogin();

                await postJSON("/library/add", {
                    content_type: contentType,
                    content_id: id,
                    title: title,
                    poster: poster,
                    total_episodes: totalEpisodes || null,
                });
                wishlistBtn.classList.add("is-active");
                wishlistBtn.textContent = "💜 On Wishlist";
                showToast(`Added "${title}" to your wishlist`);
            });
        }

        if (watchedBtn) {
            watchedBtn.addEventListener("click", async function () {
                if (!isLoggedIn) return requireLogin();

                await postJSON("/library/watched", {
                    content_type: contentType,
                    content_id: id,
                    title: title,
                    poster: poster,
                    total_episodes: totalEpisodes || null,
                });
                showToast(`Marked "${title}" as watched — reloading...`);
                setTimeout(function () { window.location.reload(); }, 700);
            });
        }
    });

    // Save progress buttons (both detail pages and profile library cards)
    document.querySelectorAll(".save-progress-btn").forEach(function (btn) {
        btn.addEventListener("click", async function () {
            const box = btn.closest(".detail-actions, .library-card-controls");
            if (!box) return;

            const { contentType, id, title, poster } = box.dataset;
            const episodesInput = box.querySelector(".episodes-input");
            const hoursInput = box.querySelector(".hours-input");

            await postJSON("/library/progress", {
                content_type: contentType,
                content_id: id,
                title: title,
                poster: poster,
                episodes_watched: episodesInput ? parseInt(episodesInput.value || "0", 10) : null,
                hours_watched: hoursInput ? parseFloat(hoursInput.value || "0") : null,
            });
            showToast("Progress saved");
        });
    });

    // Profile page: mark-watched button on wishlist cards
    document.querySelectorAll(".mark-watched-btn").forEach(function (btn) {
        btn.addEventListener("click", async function () {
            const box = btn.closest(".library-card-controls");
            if (!box) return;

            const { contentType, id, title, poster } = box.dataset;

            await postJSON("/library/watched", {
                content_type: contentType,
                content_id: id,
                title: title,
                poster: poster,
            });
            showToast(`Marked "${title}" as watched`);
            setTimeout(function () { window.location.reload(); }, 700);
        });
    });

    // Profile page: remove from library
    document.querySelectorAll(".remove-item-btn").forEach(function (btn) {
        btn.addEventListener("click", async function () {
            const box = btn.closest(".library-card-controls");
            if (!box) return;

            const { contentType, id } = box.dataset;

            await postJSON("/library/remove", { content_type: contentType, content_id: id });
            const card = btn.closest(".library-card");
            if (card) card.remove();
            showToast("Removed from your library");
        });
    });

});
