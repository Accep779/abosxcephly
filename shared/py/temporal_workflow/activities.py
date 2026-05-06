"""
Activity registry pattern for Temporal workflows.

Maps string activity names to callables so workflows can be configured
without hardcoded imports.
"""

from __future__ import annotations

import logging
from typing import Any, Callable, Coroutine, Dict, List, Optional

logger = logging.getLogger(__name__)

# Type alias for an activity function
ActivityFn = Callable[..., Coroutine[Any, Any, Any]]


class ActivityRegistry:
    """
    Registry that maps activity names to callables.

    Allows workflows to reference activities by string name rather than
    importing them directly, enabling runtime configuration of which
    activities are available.

    Example:
        registry = ActivityRegistry()
        registry.register("send_notification", send_notification_activity)
        registry.register("run_audit", run_audit_activity)

        # In workflow:
        fn = registry.get("send_notification")
        result = await fn(entity_id, message)
    """

    def __init__(self) -> None:
        self._activities: Dict[str, ActivityFn] = {}

    def register(self, name: str, fn: ActivityFn) -> None:
        """Register an activity function by name."""
        if name in self._activities:
            logger.warning(f"Overwriting existing activity: {name}")
        self._activities[name] = fn
        logger.info(f"Registered activity: {name}")

    def get(self, name: str) -> ActivityFn:
        """Get an activity function by name. Raises KeyError if not found."""
        if name not in self._activities:
            raise KeyError(f"Activity '{name}' not registered. Available: {self.list()}")
        return self._activities[name]

    def has(self, name: str) -> bool:
        """Check if an activity is registered."""
        return name in self._activities

    def list(self) -> List[str]:
        """List all registered activity names."""
        return list(self._activities.keys())

    def unregister(self, name: str) -> bool:
        """Unregister an activity. Returns True if it existed."""
        return self._activities.pop(name, None) is not None

    def register_many(self, activities: Dict[str, ActivityFn]) -> None:
        """Register multiple activities at once."""
        for name, fn in activities.items():
            self.register(name, fn)
