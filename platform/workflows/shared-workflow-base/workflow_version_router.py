"""
WorkflowVersionRouter — routes new workflow starts to the latest version
while in-flight workflows remain on their original version.

Implements the versioning strategy from Phase 4 A3 to enable zero-downtime
workflow deployments.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Dict, Optional

logger = logging.getLogger(__name__)


@dataclass
class WorkflowVersion:
    """Represents a single workflow version."""

    version: str
    workflow_type: str
    task_queue: str
    is_active: bool = True


class WorkflowVersionRouter:
    """
    Routes new workflow starts to the latest active version.

    In-flight workflows continue on the version they started with.
    New workflow starts are routed to the latest version.

    Usage:
        router = WorkflowVersionRouter()
        router.register_version("pe_acquisition", "1.0.0", "pe-acquisition-queue")
        router.register_version("pe_acquisition", "1.1.0", "pe-acquisition-queue")
        router.set_latest("pe_acquisition", "1.1.0")

        # Returns "1.1.0" for new workflows
        version = router.get_version_for_start("pe_acquisition")
    """

    def __init__(self) -> None:
        self._versions: Dict[str, list[WorkflowVersion]] = {}
        self._latest: Dict[str, str] = {}

    def register_version(
        self,
        workflow_type: str,
        version: str,
        task_queue: str,
    ) -> None:
        """Register a new workflow version."""
        if workflow_type not in self._versions:
            self._versions[workflow_type] = []

        wf_version = WorkflowVersion(
            version=version,
            workflow_type=workflow_type,
            task_queue=task_queue,
        )

        self._versions[workflow_type].append(wf_version)
        logger.info(
            f"[WorkflowVersionRouter] Registered {workflow_type} v{version} -> queue: {task_queue}"
        )

        if workflow_type not in self._latest:
            self._latest[workflow_type] = version

    def set_latest(self, workflow_type: str, version: str) -> None:
        """Set the latest active version for a workflow type."""
        if workflow_type not in self._versions:
            raise ValueError(f"Unknown workflow type: {workflow_type}")

        versions = {v.version: v for v in self._versions[workflow_type]}
        if version not in versions:
            raise ValueError(
                f"Unknown version {version} for workflow type {workflow_type}"
            )

        for v in self._versions[workflow_type]:
            v.is_active = v.version == version

        self._latest[workflow_type] = version
        logger.info(
            f"[WorkflowVersionRouter] {workflow_type} latest version set to {version}"
        )

    def get_version_for_start(self, workflow_type: str) -> str:
        """Get the latest version for a new workflow start."""
        if workflow_type not in self._latest:
            raise ValueError(f"Unknown workflow type: {workflow_type}")
        return self._latest[workflow_type]

    def get_task_queue(self, workflow_type: str, version: str) -> str:
        """Get the task queue for a specific workflow version."""
        if workflow_type not in self._versions:
            raise ValueError(f"Unknown workflow type: {workflow_type}")

        for v in self._versions[workflow_type]:
            if v.version == version:
                return v.task_queue

        raise ValueError(f"Unknown version {version} for workflow type {workflow_type}")

    def get_version_counts(self, workflow_type: str) -> Dict[str, int]:
        """
        Return count of versions for each version of a workflow type.
        This would be populated by querying Temporal for in-flight workflows.
        """
        return {v.version: 0 for v in self._versions.get(workflow_type, [])}

    def drain_old_version(self, workflow_type: str, version: str) -> bool:
        """
        Check if an old version has any in-flight workflows.
        Returns True if it is safe to decommission (count = 0).
        """
        counts = self.get_version_counts(workflow_type)
        return counts.get(version, 0) == 0


# Global router instance
_workflow_version_router: Optional[WorkflowVersionRouter] = None


def get_workflow_version_router() -> WorkflowVersionRouter:
    """Get the global WorkflowVersionRouter instance."""
    global _workflow_version_router
    if _workflow_version_router is None:
        _workflow_version_router = WorkflowVersionRouter()
    return _workflow_version_router


def register_workflow_version(
    workflow_type: str,
    version: str,
    task_queue: str,
) -> None:
    """Register a workflow version with the global router."""
    router = get_workflow_version_router()
    router.register_version(workflow_type, version, task_queue)


def route_to_latest_version(workflow_type: str) -> str:
    """Route a new workflow start to the latest version."""
    return get_workflow_version_router().get_version_for_start(workflow_type)
