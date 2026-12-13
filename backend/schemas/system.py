"""System health, capability, and final readiness response schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field

from schemas.common import FeatureStatus, StrictModel


class HealthResponse(StrictModel):
    status: str
    application: str
    version: str
    database_configured: bool


class CapabilitiesResponse(StrictModel):
    application: str
    version: str
    contract_version: str
    features: dict[str, FeatureStatus]


ReadinessState = Literal["ready", "degraded", "disabled", "error"]


class ReadinessComponent(StrictModel):
    state: ReadinessState
    required: bool
    ready: bool
    message: str
    details: dict[str, object] = Field(default_factory=dict)


class ReadinessResponse(StrictModel):
    ready: bool
    degraded: bool
    application: str
    version: str
    contract_version: str
    checked_at: datetime
    components: dict[str, ReadinessComponent]
    issues: list[str] = Field(default_factory=list)
