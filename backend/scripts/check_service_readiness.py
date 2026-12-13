"""Read-only final release validation for Mission 3.9."""

from __future__ import annotations

from repositories import interactions_repository
from services import readiness_service


def main() -> int:
    readiness = readiness_service.get_readiness()
    integrity = interactions_repository.get_integrity_metrics()

    print("Museum Kiosk service readiness and integrity")
    print("============================================")
    print(f"application_ready: {readiness.ready}")
    print(f"degraded_optional_services: {readiness.degraded}")
    for name, component in readiness.components.items():
        print(f"{name}: {component.state} - {component.message}")

    print("\nInteraction integrity")
    for key, value in dict(integrity or {}).items():
        print(f"{key}: {value}")

    failures = []
    if not readiness.ready:
        failures.append("required readiness component failed")
    if integrity:
        if integrity.get("total_rows") != integrity.get("unique_request_ids"):
            failures.append("duplicate request IDs")
        if integrity.get("null_request_ids"):
            failures.append("null request IDs")
        if integrity.get("terminal_without_completed_at"):
            failures.append("terminal rows missing completed_at")
        if integrity.get("failed_without_error_code"):
            failures.append("failed rows missing error_code")

    if failures:
        print("\nFAILED: " + "; ".join(failures))
        return 1

    if integrity and integrity.get("non_null_rating_rows"):
        print(
            "\nWARNING: legacy non-null rating rows exist. This application does not "
            "create, expose, display, or evaluate ratings."
        )
    print("\nPASSED: final release schema and required services are ready.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
