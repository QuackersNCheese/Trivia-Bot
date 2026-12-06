"""Thread-safe JSON persistence for player profiles, question history, and trivia banks."""

import json
import os
import threading
import time
from pathlib import Path
from typing import Any

import config


class JsonDatabase:
    def __init__(self, base_dir: str | Path = "data"):
        self.base_dir = Path(base_dir)
        self.trivia_dir = self.base_dir / "trivia"
        self.profiles_dir = self.base_dir / "profiles"
        self.history_file = self.base_dir / "question_history.json"

        self.trivia_dir.mkdir(parents=True, exist_ok=True)
        self.profiles_dir.mkdir(parents=True, exist_ok=True)

        self._lock = threading.Lock()
        self._cooldowns: dict[tuple[int, str], float] = {}
        self.questions_by_topic: dict[str, list[dict[str, Any]]] = {}

        self._ensure_history_file()
        self.reload_trivia_banks()

    # ------------------------------------------------------------------
    # Low-level atomic JSON helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _read_json(path: Path, default: Any) -> Any:
        if not path.exists():
            return default
        try:
            with path.open("r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return default

    @staticmethod
    def _write_json(path: Path, payload: Any) -> None:
        tmp_path = path.with_suffix(f"{path.suffix}.tmp")
        with tmp_path.open("w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
        os.replace(tmp_path, path)

    def _ensure_history_file(self) -> None:
        if not self.history_file.exists():
            self._write_json(self.history_file, {})

    # ------------------------------------------------------------------
    # Trivia question banks (data/trivia/<topic>.json)
    # ------------------------------------------------------------------
    def reload_trivia_banks(self) -> None:
        loaded: dict[str, list[dict[str, Any]]] = {}
        for topic_key in config.TOPICS:
            path = self.trivia_dir / f"{topic_key}.json"
            raw = self._read_json(path, [])
            questions = []
            for idx, item in enumerate(raw):
                qid = item.get("id") or f"{topic_key}_{idx + 1:03d}"
                questions.append({
                    "id": qid,
                    "topic": topic_key,
                    "question": item["question"],
                    "choices": item["choices"],
                    "answer": int(item["answer"]),
                    "explanation": item.get("explanation", ""),
                })
            loaded[topic_key] = questions
        self.questions_by_topic = loaded

    def get_questions_for_topics(self, topics: list[str]) -> list[dict[str, Any]]:
        pool: list[dict[str, Any]] = []
        for topic in topics:
            pool.extend(self.questions_by_topic.get(topic, []))
        return pool

    # ------------------------------------------------------------------
    # Individual player profile files (data/profiles/<user_id>.json)
    # ------------------------------------------------------------------
    def _profile_path(self, user_id: int) -> Path:
        return self.profiles_dir / f"{user_id}.json"

    def _default_profile(self, user_id: int, display_name: str | None = None) -> dict[str, Any]:
        return {
            "user_id": user_id,
            "display_name": display_name,
            "points": 0,
            "questions_answered": 0,
            "selected_topics": list(config.DEFAULT_TOPICS),
            "topic_stats": {
                k: {"asked": 0, "correct": 0} for k in config.TOPICS
            },
        }

    def get_profile(self, user_id: int, display_name: str | None = None) -> dict[str, Any]:
        with self._lock:
            path = self._profile_path(user_id)
            profile = self._read_json(path, None)
            if profile is None:
                profile = self._default_profile(user_id, display_name=display_name)
                self._write_json(path, profile)
                return profile

            changed = False
            if display_name and profile.get("display_name") != display_name:
                profile["display_name"] = display_name
                changed = True
            if "selected_topics" not in profile or not profile["selected_topics"]:
                profile["selected_topics"] = list(config.DEFAULT_TOPICS)
                changed = True
            topic_stats = profile.setdefault("topic_stats", {})
            for topic_key in config.TOPICS:
                if topic_key not in topic_stats:
                    topic_stats[topic_key] = {"asked": 0, "correct": 0}
                    changed = True
            if changed:
                self._write_json(path, profile)
            return profile

    def set_selected_topics(self, user_id: int, topics: list[str]) -> dict[str, Any]:
        valid_topics = [t for t in topics if t in config.TOPICS]
        if not valid_topics:
            valid_topics = list(config.DEFAULT_TOPICS)
        with self._lock:
            path = self._profile_path(user_id)
            profile = self._read_json(path, None) or self._default_profile(user_id)
            profile["selected_topics"] = valid_topics
            self._write_json(path, profile)
            return profile

    def get_leaderboard(self, limit: int = 10) -> list[dict[str, Any]]:
        with self._lock:
            entries = []
            for path in self.profiles_dir.glob("*.json"):
                data = self._read_json(path, None)
                if data and "user_id" in data:
                    entries.append(data)
            entries.sort(
                key=lambda p: (p.get("points", 0), -p.get("questions_answered", 0)),
                reverse=True,
            )
            return entries[:limit]

    # ------------------------------------------------------------------
    # Question history tracking (data/question_history.json)
    # ------------------------------------------------------------------
    def get_user_question_history(self, user_id: int) -> dict[str, dict[str, int]]:
        with self._lock:
            all_history = self._read_json(self.history_file, {})
            return dict(all_history.get(str(user_id), {}))

    def record_question_attempt(
        self,
        user_id: int,
        question_id: str,
        topic: str,
        is_correct: bool,
        display_name: str | None = None,
    ) -> dict[str, Any]:
        """Record attempt in question_history.json and update player profile points."""
        with self._lock:
            # 1. Update question_history.json
            all_history = self._read_json(self.history_file, {})
            uid_key = str(user_id)
            user_history = all_history.setdefault(uid_key, {})
            q_record = user_history.setdefault(
                question_id, {"times_asked": 0, "times_correct": 0}
            )
            q_record["times_asked"] += 1
            if is_correct:
                q_record["times_correct"] += 1
            self._write_json(self.history_file, all_history)

            # 2. Update individual player profile JSON
            profile_path = self._profile_path(user_id)
            profile = self._read_json(profile_path, None) or self._default_profile(
                user_id, display_name=display_name
            )
            if display_name:
                profile["display_name"] = display_name
            profile["questions_answered"] = profile.get("questions_answered", 0) + 1
            if is_correct:
                profile["points"] = profile.get("points", 0) + 1

            t_stats = profile.setdefault("topic_stats", {}).setdefault(
                topic, {"asked": 0, "correct": 0}
            )
            t_stats["asked"] += 1
            if is_correct:
                t_stats["correct"] += 1

            self._write_json(profile_path, profile)
            return {
                "profile": profile,
                "question_record": q_record,
            }

    # ------------------------------------------------------------------
    # In-memory cooldown helper
    # ------------------------------------------------------------------
    def try_start_cooldown(self, user_id: int, action: str, duration: float) -> float:
        now = time.monotonic()
        key = (user_id, action)
        with self._lock:
            expires = self._cooldowns.get(key, 0.0)
            if now < expires:
                return expires - now
            self._cooldowns[key] = now + duration
            return 0.0
