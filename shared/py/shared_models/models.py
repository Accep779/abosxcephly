"""
Shared Pydantic models for cross-service communication.

Generic replacements for domain-specific models. Every model
includes a schema_version field for workflow versioning.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class EntityIntakePayload(BaseModel):
    """
    Generic intake payload — replaces domain-specific DealIntakePayload.
    Used when an external system submits an entity into a workflow.
    """
    schema_version: str = Field(default="1.0.0", description="Schema version for forward compatibility")
    entity_id: str = Field(..., description="Unique entity identifier")
    tenant_id: str = Field(..., description="Tenant owning this entity")
    workflow_type: str = Field(..., description="Type of workflow to trigger (e.g., 'acquisition', 'claims')")
    payload: Dict[str, Any] = Field(default_factory=dict, description="Arbitrary payload data")
    submitted_at: datetime = Field(default_factory=datetime.utcnow, description="Submission timestamp")

    class Config:
        json_schema_extra = {
            "example": {
                "schema_version": "1.0.0",
                "entity_id": "entity-abc-123",
                "tenant_id": "acme-corp",
                "workflow_type": "acquisition",
                "payload": {"name": "Target Corp", "value": 2500000},
                "submitted_at": "2026-01-15T10:30:00Z",
            }
        }


class AuditResult(BaseModel):
    """
    Generic audit result — replaces domain-specific DealAuditResult.
    Structured output from any specialist agent audit.
    """
    schema_version: str = Field(default="1.0.0", description="Schema version for forward compatibility")
    entity_id: str = Field(..., description="Entity that was audited")
    agent_name: str = Field(..., description="Name of the agent that performed the audit")
    risk_score: float = Field(..., ge=0, le=100, description="0=no risk, 100=max risk")
    findings: List[str] = Field(default_factory=list, description="List of key findings")
    approved: bool = Field(default=False, description="Whether the entity passed the audit")
    summary: Optional[str] = Field(default=None, description="Human-readable summary")
    details: Optional[Dict[str, Any]] = Field(default=None, description="Raw agent reasoning")

    class Config:
        json_schema_extra = {
            "example": {
                "schema_version": "1.0.0",
                "entity_id": "entity-abc-123",
                "agent_name": "FinancialAuditor",
                "risk_score": 35.0,
                "findings": ["Healthy margins", "Low customer concentration"],
                "approved": True,
                "summary": "Entity passes financial due diligence.",
            }
        }


class WorkflowSignal(BaseModel):
    """
    Generic workflow signal payload for Temporal workflows.
    """
    schema_version: str = Field(default="1.0.0")
    workflow_id: str = Field(..., description="The Temporal workflow ID to signal")
    signal_name: str = Field(..., description="Signal handler name")
    tenant_id: Optional[str] = Field(default=None, description="Tenant ID for signal verification")
    payload: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Signal data")

    class Config:
        json_schema_extra = {
            "example": {
                "workflow_id": "tenant::workflow-abc123",
                "signal_name": "human_approved",
                "tenant_id": "acme-corp",
                "payload": {"reviewer": "admin"},
            }
        }


class HumanApprovalSignal(WorkflowSignal):
    """
    Specialized signal for human approval, extending the generic signal contract.
    """
    signal_name: str = "human_approved"
    entity_id: str = Field(..., description="The entity being approved")
    approved: bool = Field(default=True, description="Whether the entity is approved")
    notes: Optional[str] = Field(default=None, description="Reviewer notes")
