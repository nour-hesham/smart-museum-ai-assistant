"""Finalize abandoned interaction/session lifecycle rows.

Usage from backend/:
    python -m scripts.finalize_stale_interactions
"""

from __future__ import annotations

from services import interaction_service


def main() -> int:
    result = interaction_service.finalize_stale_records()
    print("Mission 3.9 stale lifecycle finalization")
    print("========================================")
    print(f"interactions_timed_out: {result['interactions']}")
    print(f"sessions_expired: {result['sessions']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
