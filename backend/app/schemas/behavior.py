"""Pydantic schemas for Explainable Behavioral Analytics (Phase 11)."""

from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field


class BehaviorRuleResponse(BaseModel):
    """Configuration details for a behavioral surveillance rule."""
    rule_id: str
    name: str
    rule_type: str
    description: str
    enabled: bool
    severity: str
    parameters: Dict[str, Any] = Field(default_factory=dict)


class BehaviorRuleUpdateRequest(BaseModel):
    """Request payload to update a behavioral surveillance rule."""
    enabled: Optional[bool] = None
    severity: Optional[str] = None
    parameters: Optional[Dict[str, Any]] = None


class BehaviorStatsResponse(BaseModel):
    """Aggregated behavioral analytics metrics."""
    metrics: Dict[str, int]
    recent_observations: List[Dict[str, Any]] = Field(default_factory=list)
