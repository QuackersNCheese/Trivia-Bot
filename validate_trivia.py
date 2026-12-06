"""Validate all subject JSON files under data/trivia/."""

import json
from pathlib import Path
import config


def main() -> None:
    trivia_dir = Path("data/trivia")
    seen_ids: set[str] = set()
    total_questions = 0
    errors: list[str] = []

    for topic_key in config.TOPICS:
        path = trivia_dir / f"{topic_key}.json"
        if not path.exists():
            errors.append(f"Missing trivia file: {path}")
            continue

        try:
            items = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"Invalid JSON in {path}: {exc}")
            continue

        if not isinstance(items, list) or not items:
            errors.append(f"{path} must contain a non-empty JSON list.")
            continue

        for idx, item in enumerate(items, start=1):
            qid = item.get("id", f"{topic_key}_{idx:03d}")
            if qid in seen_ids:
                errors.append(f"Duplicate question ID '{qid}' in {path}")
            seen_ids.add(qid)

            if not isinstance(item.get("question"), str) or not item["question"].strip():
                errors.append(f"{qid}: missing valid 'question' string")

            choices = item.get("choices")
            if not isinstance(choices, list) or not (2 <= len(choices) <= 4):
                errors.append(f"{qid}: 'choices' must be a list of 2-4 strings")
            else:
                for c_idx, choice in enumerate(choices):
                    if not isinstance(choice, str) or not choice.strip():
                        errors.append(f"{qid}: choice {c_idx} must be a non-empty string")
                    elif len(choice) > 77:
                        errors.append(
                            f"{qid}: choice {c_idx} is {len(choice)} chars (max 77 so 'A. ' + choice fits Discord's 80-char button limit)"
                        )

            ans = item.get("answer")
            if not isinstance(ans, int) or not (0 <= ans < len(choices or [])):
                errors.append(f"{qid}: 'answer' must be a valid 0-based choice index")

            total_questions += 1

    if errors:
        print("Validation FAILED:")
        for err in errors:
            print(f" - {err}")
        raise SystemExit(1)

    print(f"Validation PASSED: {total_questions} questions across {len(config.TOPICS)} subject files.")


if __name__ == "__main__":
    main()
