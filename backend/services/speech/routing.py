"""Deterministic confidence-gated accent-routing policy."""

from __future__ import annotations

from .contracts import AccentPrediction, RoutingDecision


def decide_asr_route(
    *,
    prediction: AccentPrediction,
    threshold: float,
    routing_enabled: bool,
    bundle_approved: bool,
    other_label: str,
    routable_labels: set[str],
    available_adapters: set[str],
) -> RoutingDecision:
    """Select an adapter only when every safety gate succeeds.

    The most important invariant is explicit: a low-confidence accent prediction
    always routes to the clean general ASR model.
    """

    label = prediction.label.strip() or "unknown"
    confidence = max(0.0, min(1.0, float(prediction.confidence)))

    if not routing_enabled:
        return RoutingDecision(
            target="general_asr",
            reason="routing_disabled",
            accent_label=label,
            accent_confidence=confidence,
        )

    if not bundle_approved:
        return RoutingDecision(
            target="general_asr",
            reason="bundle_not_approved",
            accent_label=label,
            accent_confidence=confidence,
        )

    if not prediction.available:
        return RoutingDecision(
            target="general_asr",
            reason="classifier_unavailable",
            accent_label=label,
            accent_confidence=confidence,
        )

    if label == other_label:
        return RoutingDecision(
            target="general_asr",
            reason="other_class",
            accent_label=label,
            accent_confidence=confidence,
        )

    if label not in routable_labels:
        return RoutingDecision(
            target="general_asr",
            reason="unsupported_accent",
            accent_label=label,
            accent_confidence=confidence,
        )

    if confidence < threshold:
        return RoutingDecision(
            target="general_asr",
            reason="low_confidence",
            accent_label=label,
            accent_confidence=confidence,
        )

    if label not in available_adapters:
        return RoutingDecision(
            target="general_asr",
            reason="adapter_unavailable",
            accent_label=label,
            accent_confidence=confidence,
        )

    return RoutingDecision(
        target="accent_adapter",
        reason="high_confidence",
        accent_label=label,
        accent_confidence=confidence,
        adapter_key=label,
    )
