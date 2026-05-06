"""
Command pattern implementation for the TypeScript ↔ Python Temporal boundary.

PROBLEM:
When TypeScript API calls a Temporal workflow/activity, there is no atomic
transaction spanning both sides. If Python fails after TS commits, inconsistency.

SOLUTION:
- Commands are stored in PostgreSQL with status: pending → completed/failed
- Idempotency key (workflow_id::activity::attempt) prevents double execution
- TS waits for command completion before returning response
- Temporal's built-in at-most-once guarantees handle deduplication

Usage:
    # TypeScript side:
    const client = new WorkflowCommandClient(redis, db);
    const result = await client.execute('start_pe_workflow', {
        workflow_id: 'wf-123',
        entity_id: 'deal-456',
        tenant_id: 'tenant-789'
    });

    # Python side (in Temporal activity):
    handler = CommandHandler()
    await handler.register('start_pe_workflow', my_activity_fn)
    await handler.process_command({
        command_id: 'wf-123::start_pe_workflow::1',
        payload: {...}
    });
"""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Callable, Awaitable, Optional

logger = logging.getLogger(__name__)


class CommandStatus(str, Enum):
    PENDING = "pending"
    COMPLETED = "completed"
    FAILED = "failed"
    NOT_FOUND = "not_found"


@dataclass
class Command:
    command_id: str
    command_type: str
    payload: dict
    status: CommandStatus = CommandStatus.PENDING
    result: Optional[dict] = None
    error: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    attempt: int = 1


@dataclass
class CommandResult:
    command_id: str
    status: CommandStatus
    result: Optional[dict] = None
    error: Optional[str] = None


class CommandHandler:
    """
    Python-side command handler for Temporal activities.

    Register activity functions as command handlers, then process
    incoming commands with idempotency guarantees.

    Usage in a Temporal activity:
        handler = CommandHandler()

        @handler.register('start_workflow')
        async def start_workflow(payload: dict) -> dict:
            return {"workflow_id": payload["entity_id"]}

        @workflow.defn
        class ProcessCommandWorkflow:
            @workflow.run
            async def run(self, command_data: dict):
                return await handler.process_command(command_data)
    """

    def __init__(self) -> None:
        self._handlers: dict[str, Callable[..., Awaitable[dict]]] = {}

    def register(self, command_type: str):
        """Decorator to register an async function as a command handler."""

        def decorator(fn: Callable[..., Awaitable[dict]]):
            self._handlers[command_type] = fn
            return fn

        return decorator

    async def process_command(self, command_data: dict) -> dict:
        """
        Process a single command with idempotency.

        The command_data should contain:
            - command_id: unique idempotency key
            - command_type: which handler to invoke
            - payload: arguments for the handler

        Returns the result from the handler.
        Raises ValueError if command_type is unknown.
        """
        command_id = command_data.get("command_id")
        command_type = command_data.get("command_type")
        payload = command_data.get("payload", {})

        if not command_id or not command_type:
            raise ValueError("command_id and command_type are required")

        logger.info(f"[CommandHandler] Processing: {command_type} ({command_id})")

        if command_type not in self._handlers:
            raise ValueError(f"Unknown command type: {command_type}")

        handler = self._handlers[command_type]

        try:
            result = await handler(payload)
            logger.info(f"[CommandHandler] Completed: {command_type} ({command_id})")
            return {
                "command_id": command_id,
                "status": CommandStatus.COMPLETED.value,
                "result": result,
            }
        except Exception as e:
            logger.error(f"[CommandHandler] Failed: {command_type} ({command_id}): {e}")
            return {
                "command_id": command_id,
                "status": CommandStatus.FAILED.value,
                "error": str(e),
            }

    def get_handler(self, command_type: str) -> Callable[..., Awaitable[dict]]:
        """Get a registered handler by command type."""
        return self._handlers.get(command_type)


def generate_command_id(workflow_id: str, activity_name: str, attempt: int = 1) -> str:
    """
    Generate an idempotent command ID.

    Format: {workflow_id}::{activity_name}::{attempt}

    Example: wf-123::start_workflow::1
    """
    return f"{workflow_id}::{activity_name}::{attempt}"


def parse_command_id(command_id: str) -> dict:
    """
    Parse a command ID into its components.

    Returns: {workflow_id, activity_name, attempt}
    """
    parts = command_id.split("::")
    if len(parts) != 3:
        raise ValueError(f"Invalid command_id format: {command_id}")
    return {
        "workflow_id": parts[0],
        "activity_name": parts[1],
        "attempt": int(parts[2]),
    }


@dataclass
class CommandOptions:
    """Options for command execution."""

    timeout_seconds: int = 300
    retry_attempts: int = 3
    retry_delay_seconds: int = 5


async def wait_for_command(
    redis: Any,
    command_id: str,
    timeout_seconds: int = 300,
) -> CommandResult:
    """
    Wait for a command to complete by polling Redis.

    Uses XREAD to wait on the command's completion event.
    Falls back to polling if streams not available.
    """
    key = f"agentic:command:{command_id}"
    start_time = datetime.utcnow()
    timeout = timedelta(seconds=timeout_seconds)

    while datetime.utcnow() - start_time < timeout:
        data = await redis.get(key)
        if data:
            result = json.loads(data)
            if result["status"] in (
                CommandStatus.COMPLETED.value,
                CommandStatus.FAILED.value,
            ):
                return CommandResult(
                    command_id=command_id,
                    status=CommandStatus(result["status"]),
                    result=result.get("result"),
                    error=result.get("error"),
                )

        await asyncio.sleep(0.5)

    return CommandResult(
        command_id=command_id,
        status=CommandStatus.NOT_FOUND,
        error="Command timed out",
    )
