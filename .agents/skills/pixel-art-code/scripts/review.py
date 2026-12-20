"""Decide whether a visually reviewed, structurally valid candidate needs another edit."""

import argparse
import json


def review(revisions, visual, note, limit=3, stalled=False):
    if limit < 0 or revisions < 0 or revisions > limit:
        raise ValueError("Expected 0 <= revisions <= limit")
    if visual not in ("accept", "revise", "unavailable") or not note.strip():
        raise ValueError("Supply a visual assessment and a non-empty observation")
    if visual == "unavailable":
        reason = "visual_unverified"
    elif visual == "accept":
        reason = "accepted"
    elif stalled:
        reason = "stalled"
    elif revisions == limit:
        reason = "limit_reached"
    else:
        reason = "revision_requested"
    return {
        "action": "revise" if reason == "revision_requested" else "stop",
        "reason": reason,
        "revisions": revisions,
        "limit": limit,
        "visual": visual,
        "note": note,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revisions", type=int, required=True)
    parser.add_argument("--limit", type=int, default=3)
    parser.add_argument("--visual", choices=("accept", "revise", "unavailable"), required=True)
    parser.add_argument("--note", required=True)
    parser.add_argument("--stalled", action="store_true")
    try:
        print(json.dumps(review(**vars(parser.parse_args())), ensure_ascii=False))
    except ValueError as exc:
        parser.error(str(exc))
