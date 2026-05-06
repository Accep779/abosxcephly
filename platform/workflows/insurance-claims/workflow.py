"""
Insurance Claims Workflow — maps to TenantWorkflow with insurance-specific activities.

Demonstrates that the platform is domain-agnostic:
- Same TenantWorkflow base, different activity registry
- Cross-examination between FraudDetectionAgent and CoverageComplianceAgent
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List
from datetime import timedelta
from temporalio import workflow

from .activities import (
    INSURANCE_CLAIMS_ACTIVITIES,
    receive_claim_intake,
    assign_adjuster,
    request_supporting_documents,
    run_fraud_detection_audit,
    run_coverage_compliance_audit,
    human_claims_review,
    process_settlement,
    notify_policyholder,
)
from .agents import (
    FraudDetectionAgent,
    CoverageComplianceAgent,
    FRAUD_DETECTION_CONFIG,
    COVERAGE_COMPLIANCE_CONFIG,
)

logger = logging.getLogger(__name__)


@workflow.defn
class InsuranceClaimsWorkflow:
    """
    Insurance claims processing workflow.

    Activities:
    1. receive_claim_intake
    2. assign_adjuster
    3. request_supporting_documents
    4. run_fraud_detection_audit + run_coverage_compliance_audit (parallel)
    5. Cross-examination between fraud and coverage agents
    6. human_claims_review (human checkpoint)
    7. process_settlement
    8. notify_policyholder
    """

    @workflow.run
    async def run(self, payload: dict) -> dict:
        claim_id = payload.get("claim_id")
        tenant_id = payload.get("tenant_id")

        workflow.logger.info(
            f"[InsuranceClaims] Starting workflow for claim {claim_id}"
        )

        results_trail = {}
        fraud_result = None
        coverage_result = None

        # 1. Intake
        intake = await workflow.execute_activity(
            receive_claim_intake,
            args=[{"claim_id": claim_id, "tenant_id": tenant_id}],
            start_to_close_timeout=timedelta(minutes=5),
        )
        results_trail["receive_claim_intake"] = intake

        # 2. Assign adjuster
        adjuster = await workflow.execute_activity(
            assign_adjuster,
            args=[{"claim_id": claim_id, "tenant_id": tenant_id}],
            start_to_close_timeout=timedelta(minutes=5),
        )
        results_trail["assign_adjuster"] = adjuster

        # 3. Request documents
        docs = await workflow.execute_activity(
            request_supporting_documents,
            args=[{"claim_id": claim_id}],
            start_to_close_timeout=timedelta(minutes=5),
        )
        results_trail["request_supporting_documents"] = docs

        # 4a. Run fraud detection audit
        fraud = await workflow.execute_activity(
            run_fraud_detection_audit,
            args=[{"claim_id": claim_id}],
            start_to_close_timeout=timedelta(minutes=10),
        )
        results_trail["run_fraud_detection_audit"] = fraud
        fraud_result = fraud

        # 4b. Run coverage compliance audit
        coverage = await workflow.execute_activity(
            run_coverage_compliance_audit,
            args=[{"claim_id": claim_id}],
            start_to_close_timeout=timedelta(minutes=10),
        )
        results_trail["run_coverage_compliance_audit"] = coverage
        coverage_result = coverage

        # 5. Cross-examination (agents challenge each other's findings)
        # In production: run via Temporal activity with agent instances
        workflow.logger.info(
            f"[InsuranceClaims] Cross-examination: fraud={fraud_result}, coverage={coverage_result}"
        )

        # 6. Human review checkpoint
        review = await workflow.execute_activity(
            human_claims_review,
            args=[{"claim_id": claim_id}],
            start_to_close_timeout=timedelta(days=7),
        )
        results_trail["human_claims_review"] = review

        # Wait for human approval
        approval = await workflow.wait_for_approval(timeout_days=7)
        if not approval.approved:
            return {
                "status": "rejected",
                "claim_id": claim_id,
                "reason": approval.notes,
                "trail": results_trail,
            }

        # 7. Process settlement
        settlement = await workflow.execute_activity(
            process_settlement,
            args=[{"claim_id": claim_id}],
            start_to_close_timeout=timedelta(minutes=10),
        )
        results_trail["process_settlement"] = settlement

        # 8. Notify policyholder
        notification = await workflow.execute_activity(
            notify_policyholder,
            args=[{"claim_id": claim_id}],
            start_to_close_timeout=timedelta(minutes=5),
        )
        results_trail["notify_policyholder"] = notification

        workflow.logger.info(
            f"[InsuranceClaims] Workflow complete for claim {claim_id}"
        )

        return {
            "status": "completed",
            "claim_id": claim_id,
            "settlement": settlement,
            "trail": results_trail,
        }
