"""
Protocol definitions for dynamic agent collaboration.

Defines core data structures and enums for agent actions, task nodes,
and execution states.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Callable, Optional
from uuid import uuid4


class ActionType(Enum):
    """Agent action types."""
    CONTINUE = "continue"  # Continue polling
    COMPLETE = "complete"  # Task completed
    CALL_AGENT = "call_agent"  # Call another agent
    FAIL = "fail"  # Task failed
    CONFIRM = "confirm"  # Confirm subtask result
    REJECT = "reject"  # Reject subtask result


class TaskStatus(Enum):
    """Task execution status."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMEOUT = "timeout"
    WAITING_SUBTASK = "waiting_subtask"


@dataclass
class AgentAction:
    """Parsed agent action."""
    type: ActionType
    target_agent: Optional[str] = None
    instruction: Optional[str] = None
    context: dict = field(default_factory=dict)
    result: Optional[Any] = None
    reason: Optional[str] = None
    metadata: dict = field(default_factory=dict)

    def __repr__(self) -> str:
        if self.type == ActionType.CALL_AGENT:
            return f"AgentAction(CALL_AGENT: @{self.target_agent})"
        elif self.type == ActionType.COMPLETE:
            return f"AgentAction(COMPLETE)"
        elif self.type == ActionType.FAIL:
            return f"AgentAction(FAIL: {self.reason})"
        return f"AgentAction({self.type.value})"


@dataclass
class TaskNode:
    """Task node in the execution tree.

    Represents a single agent execution task with support for:
    - Parent-child relationships (task tree)
    - State and context management
    - Depth limiting
    - Timeout control
    - Concurrent access protection
    """

    task_id: str
    agent_name: str
    agent: Callable
    instruction: str
    parent: Optional[TaskNode] = None
    children: list[TaskNode] = field(default_factory=list)
    state: dict = field(default_factory=dict)
    context: dict = field(default_factory=dict)
    status: TaskStatus = TaskStatus.PENDING
    result: Optional[dict] = None
    error: Optional[Exception] = None
    created_at: datetime = field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    iteration_count: int = 0
    retry_count: int = 0
    total_invocation_count: int = 0  # Total number of times this task has been invoked

    # Configuration
    max_depth: int = 50
    timeout: float = 300.0
    is_root_workflow: bool = False  # True if this is part of the linear main workflow

    # Concurrency control
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    @property
    def depth(self) -> int:
        """Calculate task depth in the tree."""
        depth = 0
        node = self.parent
        while node:
            depth += 1
            node = node.parent
        return depth

    @property
    def is_depth_exceeded(self) -> bool:
        """Check if maximum depth is exceeded."""
        return self.depth >= self.max_depth

    @property
    def duration(self) -> Optional[float]:
        """Calculate execution duration in seconds."""
        if self.started_at and self.completed_at:
            return (self.completed_at - self.started_at).total_seconds()
        return None

    @property
    def is_root(self) -> bool:
        """Check if this is a root task."""
        return self.parent is None

    @property
    def path(self) -> list[str]:
        """Get the path from root to this task."""
        path = []
        node = self
        while node:
            path.append(node.agent_name)
            node = node.parent
        return list(reversed(path))

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "task_id": self.task_id,
            "agent_name": self.agent_name,
            "instruction": self.instruction,
            "status": self.status.value,
            "depth": self.depth,
            "path": self.path,
            "iteration_count": self.iteration_count,
            "retry_count": self.retry_count,
            "duration": self.duration,
            "created_at": self.created_at.isoformat(),
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "children_count": len(self.children),
            "has_error": self.error is not None,
        }


class MaxDepthExceededError(Exception):
    """Raised when task tree exceeds maximum depth."""
    pass


class TaskTimeoutError(Exception):
    """Raised when task execution times out."""
    pass


class CircularDependencyError(Exception):
    """Raised when circular agent call is detected."""
    pass
