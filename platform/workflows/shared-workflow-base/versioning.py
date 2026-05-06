"""
Workflow versioning utilities for Temporal.

FIXES:
- Replaces manual string prefixing (v1_activity_name) with automatic versioning
- Version is computed from workflow source code hash
- Temporal task queues support multiple versions simultaneously

Usage:
    from agentic_core.platform.workflows.shared_workflow_base.versioning import versioned, get_workflow_version

    @versioned(version="1.0.0")
    @workflow.defn
    class PEAcquisitionWorkflow:
        ...

    # Get the version of a workflow class
    version = get_workflow_version(PEAcquisitionWorkflow)
    # Returns: "1.0.0" or auto-generated hash if not specified
"""

from __future__ import annotations

import functools
import hashlib
import inspect
from typing import Callable, TypeVar, ParamSpec

P = ParamSpec("P")
T = TypeVar("T")


def versioned(version: str | None = None):
    """
    Decorator that marks a workflow with a version string.

    If version is not specified, one is auto-generated from the source code hash.

    Usage:
        @versioned(version="1.0.0")
        @workflow.defn
        class MyWorkflow:
            ...

        # Or auto-generate:
        @versioned()
        @workflow.defn
        class MyWorkflow:
            ...
    """

    def decorator(cls: T) -> T:
        actual_version = version or generate_version_from_source(cls)

        cls._workflow_version = actual_version

        return cls

    return decorator


def get_workflow_version(workflow_class: type) -> str:
    """
    Get the version of a workflow class.

    Returns the version string if set via @versioned(), otherwise
    generates one from the source code hash.
    """
    if hasattr(workflow_class, "_workflow_version"):
        return workflow_class._workflow_version

    return generate_version_from_source(workflow_class)


def generate_version_from_source(cls: type) -> str:
    """
    Generate a version string from the workflow class source code.

    Uses the SHA256 hash of the source, truncated to 8 characters.
    This ensures the version changes whenever the source changes.
    """
    try:
        source = inspect.getsource(cls)
        hash_digest = hashlib.sha256(source.encode()).hexdigest()
        return f"auto-{hash_digest[:8]}"
    except (OSError, TypeError):
        return "unknown"


def version_prefix(activity_name: str, workflow_class: type | None = None) -> str:
    """
    Generate a versioned activity name.

    Format: v{version}_{activity_name}

    Example:
        version_prefix("trigger_financial_audit", MyWorkflow)
        # Returns: "v1.0.0_trigger_financial_audit"
    """
    version = get_workflow_version(workflow_class) if workflow_class else "unknown"
    safe_version = version.replace(".", "_").replace("-", "_")
    return f"v{safe_version}_{activity_name}"


def get_versioned_task_queue(base_name: str, version: str | None = None) -> str:
    """
    Get a versioned task queue name.

    Format: {base_name}-v{version}

    Example:
        get_versioned_task_queue("pe-acquisition", "1.0.0")
        # Returns: "pe-acquisition-v1_0_0"
    """
    if version:
        safe_version = version.replace(".", "_").replace("-", "_")
        return f"{base_name}-v{safe_version}"
    return base_name


class VersionedActivityRegistry:
    """
    Activity registry that automatically version-prefixes activity names.

    Usage:
        registry = VersionedActivityRegistry(base_name="pe-acquisition")
        registry.register("trigger_seller_call", my_activity_fn, version="1.0.0")

        # Activity is registered as: v1_0_0_trigger_seller_call
        activity_name = registry.get_versioned("trigger_seller_call", "1.0.0")
    """

    def __init__(self, base_name: str) -> None:
        self.base_name = base_name
        self._activities: dict[str, dict[str, Callable]] = {}

    def register(
        self,
        name: str,
        fn: Callable,
        version: str | None = None,
    ) -> None:
        """Register an activity with optional version."""
        if version not in self._activities:
            self._activities[version or "default"] = {}

        versioned_name = version_prefix(name, type(fn)) if version else name
        self._activities[version or "default"][name] = fn
        self._activities[version or "default"][versioned_name] = fn

    def get(self, name: str, version: str | None = None) -> Callable | None:
        """Get an activity by name and optional version."""
        return self._activities.get(version or "default", {}).get(name)

    def get_versioned(self, name: str, version: str | None = None) -> str:
        """Get the versioned name of an activity."""
        v = version or "default"
        if v == "default":
            return name
        safe_version = v.replace(".", "_").replace("-", "_")
        return f"v{safe_version}_{name}"

    def list_versions(self) -> list[str]:
        """List all registered versions."""
        return list(self._activities.keys())

    def list_activities(self, version: str | None = None) -> list[str]:
        """List all activity names for a version."""
        return list(self._activities.get(version or "default", {}).keys())


__all__ = [
    "versioned",
    "get_workflow_version",
    "generate_version_from_source",
    "version_prefix",
    "get_versioned_task_queue",
    "VersionedActivityRegistry",
]
