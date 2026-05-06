"""
ThoughtRetentionWorkflow — archives and deletes old agent thoughts.

Runs daily as a Temporal workflow:
- Archives thoughts older than tenant.retention_days to S3 as Parquet
- Deletes from PostgreSQL after S3 archive confirmed
- Logs retention audit to retention_audit table
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from typing import Any, AsyncIterator
from dataclasses import dataclass

import temporalio.activity
import temporalio.workflow
from temporalio import workflow
from temporalio.common import RetryPolicy

logger = logging.getLogger(__name__)


@dataclass
class RetentionResult:
    tenant_id: str
    thoughts_archived: int
    thoughts_deleted: int
    s3_path: str
    duration_ms: int


@dataclass
class RetentionAuditEntry:
    tenant_id: str
    thoughts_archived: int
    thoughts_deleted: int
    s3_path: str
    duration_ms: int
    archived_at: datetime


@workflow.defn
class ThoughtRetentionWorkflow:
    """
    Daily workflow that archives and purges old agent thoughts per tenant.

    Keeps recent thoughts in PostgreSQL for fast access,
    archives older ones to S3 for compliance, and deletes
    from PostgreSQL after archive confirmation.
    """

    @workflow.run
    async def run(self) -> list[RetentionAuditEntry]:
        """
        Execute retention for all tenants.
        Returns audit entries for each tenant processed.
        """
        logger.info("[ThoughtRetention] Starting daily retention workflow")

        # In production: query tenants table for all active tenants
        # tenant_ids = await get_active_tenant_ids()
        tenant_ids = ["demo-tenant"]

        audit_entries: list[RetentionAuditEntry] = []

        for tenant_id in tenant_ids:
            try:
                entry = await self._process_tenant(tenant_id)
                audit_entries.append(entry)
                logger.info(
                    f"[ThoughtRetention] {tenant_id}: "
                    f"archived={entry.thoughts_archived}, "
                    f"deleted={entry.thoughts_deleted}, "
                    f"duration={entry.duration_ms}ms"
                )
            except Exception as e:
                logger.error(
                    f"[ThoughtRetention] Failed to process tenant {tenant_id}: {e}"
                )

        logger.info(
            f"[ThoughtRetention] Completed. Processed {len(audit_entries)} tenants."
        )
        return audit_entries

    async def _process_tenant(self, tenant_id: str) -> RetentionAuditEntry:
        """Process retention for a single tenant."""
        start_time = datetime.utcnow()

        # retention_days would come from tenant config
        retention_days = 30
        cutoff_date = datetime.utcnow() - timedelta(days=retention_days)

        logger.info(
            f"[ThoughtRetention] Processing {tenant_id}, "
            f"cutoff={cutoff_date.isoformat()}"
        )

        # Step 1: Fetch old thoughts (mock - replace with DB query)
        old_thoughts = await workflow.execute_activity(
            "fetch_old_thoughts",
            args=[tenant_id, cutoff_date],
            start_to_close_timeout=timedelta(minutes=5),
        )

        if not old_thoughts:
            logger.info(f"[ThoughtRetention] {tenant_id}: No thoughts to archive")
            return RetentionAuditEntry(
                tenant_id=tenant_id,
                thoughts_archived=0,
                thoughts_deleted=0,
                s3_path="",
                duration_ms=int(
                    (datetime.utcnow() - start_time).total_seconds() * 1000
                ),
                archived_at=datetime.utcnow(),
            )

        # Step 2: Archive to S3 as Parquet
        s3_path = await workflow.execute_activity(
            "archive_thoughts_to_s3",
            args=[tenant_id, old_thoughts],
            start_to_close_timeout=timedelta(minutes=10),
        )

        # Step 3: Delete from PostgreSQL after S3 confirmation
        deleted_count = await workflow.execute_activity(
            "delete_archived_thoughts",
            args=[tenant_id, cutoff_date],
            start_to_close_timeout=timedelta(minutes=5),
        )

        # Step 4: Log to retention_audit table
        await workflow.execute_activity(
            "log_retention_audit",
            args=[
                RetentionAuditEntry(
                    tenant_id=tenant_id,
                    thoughts_archived=len(old_thoughts),
                    thoughts_deleted=deleted_count,
                    s3_path=s3_path,
                    duration_ms=int(
                        (datetime.utcnow() - start_time).total_seconds() * 1000
                    ),
                    archived_at=datetime.utcnow(),
                )
            ],
            start_to_close_timeout=timedelta(minutes=1),
        )

        return RetentionAuditEntry(
            tenant_id=tenant_id,
            thoughts_archived=len(old_thoughts),
            thoughts_deleted=deleted_count,
            s3_path=s3_path,
            duration_ms=int((datetime.utcnow() - start_time).total_seconds() * 1000),
            archived_at=datetime.utcnow(),
        )


@dataclass
class PartitionInfo:
    partition_name: str
    range_start: datetime
    range_end: datetime
    row_count: int


@workflow.defn
class PartitionMaintenanceWorkflow:
    """
    Weekly workflow that ensures PostgreSQL partitions exist for upcoming months.

    Creates next month's partition proactively to avoid
    partition-not-found errors during critical workflows.
    """

    @workflow.run
    async def run(self) -> list[PartitionInfo]:
        """
        Ensure partitions exist for current and next month.
        Returns info about all managed partitions.
        """
        logger.info("[PartitionMaintenance] Starting weekly partition check")

        now = datetime.utcnow()
        months_to_ensure = [
            (now.year, now.month),
            (
                now.year if now.month < 12 else now.year + 1,
                now.month if now.month < 12 else 1,
            ),
            (
                now.year if now.month < 11 else now.year + 1,
                now.month if now.month < 11 else now.month + 2,
            ),
        ]

        partitions: list[PartitionInfo] = []

        for year, month in months_to_ensure:
            try:
                info = await self._ensure_partition(year, month)
                partitions.append(info)
                logger.info(
                    f"[PartitionMaintenance] {year}-{month:02d}: "
                    f"rows={info.row_count}, name={info.partition_name}"
                )
            except Exception as e:
                logger.error(
                    f"[PartitionMaintenance] Failed to ensure partition "
                    f"{year}-{month:02d}: {e}"
                )

        return partitions

    async def _ensure_partition(self, year: int, month: int) -> PartitionInfo:
        """Ensure a partition exists for the given year-month."""
        partition_name = f"agent_thoughts_{year}_{month:02d}"

        # Calculate range for the partition
        from calendar import monthrange

        _, last_day = monthrange(year, month)
        range_start = datetime(year, month, 1)
        range_end = datetime(year, month, last_day, 23, 59, 59)

        # Check if partition exists and create if not
        exists = await workflow.execute_activity(
            "check_partition_exists",
            args=[partition_name],
            start_to_close_timeout=timedelta(minutes=1),
        )

        if not exists:
            await workflow.execute_activity(
                "create_partition",
                args=[partition_name, range_start, range_end],
                start_to_close_timeout=timedelta(minutes=2),
            )
            logger.info(f"[PartitionMaintenance] Created partition: {partition_name}")

        row_count = await workflow.execute_activity(
            "get_partition_row_count",
            args=[partition_name],
            start_to_close_timeout=timedelta(minutes=1),
        )

        return PartitionInfo(
            partition_name=partition_name,
            range_start=range_start,
            range_end=range_end,
            row_count=row_count,
        )
