"""Shared API schema primitives."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    """Base schema that rejects undocumented request fields."""

    model_config = ConfigDict(extra="forbid", protected_namespaces=())


class ErrorDetail(StrictModel):
    code: str = Field(min_length=1)
    message: str = Field(min_length=1)
    retryable: bool = False
    request_id: str | None = None
    details: dict[str, Any] | None = None


class ErrorResponse(StrictModel):
    error: ErrorDetail


class FeatureStatus(StrictModel):
    mode: Literal["disabled", "mock", "live"]
    ready: bool
    endpoint: str
    target_mission: str | None = None
    description: str
