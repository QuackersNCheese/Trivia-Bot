"""Rank progression calculations, smart question selection, and formatting helpers."""

import random
from typing import Any

import config


def get_mage_rank(points: int) -> dict[str, Any]:
    """Return current Mage rank metadata and progress toward the next rank."""
    current_idx = 0
    for idx, (min_pts, _, _, _) in enumerate(config.MAGE_RANKS):
        if points >= min_pts:
            current_idx = idx
        else:
            break

    min_pts, title, emoji, color = config.MAGE_RANKS[current_idx]
    has_next = current_idx + 1 < len(config.MAGE_RANKS)

    if has_next:
        next_min, next_title, next_emoji, _ = config.MAGE_RANKS[current_idx + 1]
        span = next_min - min_pts
        earned_in_tier = points - min_pts
        pct = min(1.0, max(0.0, earned_in_tier / span)) if span > 0 else 1.0
    else:
        next_min = None
        next_title = None
        next_emoji = None
        pct = 1.0

    return {
        "index": current_idx,
        "title": title,
        "emoji": emoji,
        "color": color,
        "min_points": min_pts,
        "next_points": next_min,
        "next_title": next_title,
        "next_emoji": next_emoji,
        "progress_pct": pct,
    }


def render_progress_bar(pct: float, length: int = 12) -> str:
    filled = round(pct * length)
    return "█" * filled + "░" * (length - filled)


def select_next_question(
    pool: list[dict[str, Any]],
    user_history: dict[str, dict[str, int]],
) -> dict[str, Any] | None:
    """Pick a question while avoiding repeats.

    Priority order:
    1. Questions never asked to this user (`times_asked == 0`).
    2. Questions answered correctly 0 times (previously missed), lowest `times_asked` first.
    3. Remaining questions sorted by lowest `times_correct`, then lowest `times_asked`.
    """
    if not pool:
        return None

    unseen = [q for q in pool if user_history.get(q["id"], {}).get("times_asked", 0) == 0]
    if unseen:
        return random.choice(unseen)

    # All questions in selected topics have been seen at least once:
    # Find the minimum (times_correct, times_asked) tier and pick randomly from it.
    scored = []
    for q in pool:
        rec = user_history.get(q["id"], {"times_asked": 0, "times_correct": 0})
        scored.append((rec.get("times_correct", 0), rec.get("times_asked", 0), q))

    best_score = min((s[0], s[1]) for s in scored)
    candidates = [q for tc, ta, q in scored if (tc, ta) == best_score]
    return random.choice(candidates)
