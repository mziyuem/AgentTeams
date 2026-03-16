"""
State manager with transaction support and consistency protection.

Provides:
- Thread-safe state updates
- Transaction support with rollback
- State versioning
- Lock-based consistency
- State snapshots
"""

from __future__ import annotations

import asyncio
import copy
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, Optional
from uuid import uuid4
import logging

logger = logging.getLogger(__name__)


@dataclass
class StateVersion:
    """State version snapshot."""
    version_id: str
    state: dict
    timestamp: datetime
    metadata: dict = field(default_factory=dict)


class Transaction:
    """State transaction with rollback support."""

    def __init__(self, state_manager: StateManager, transaction_id: str):
        self.state_manager = state_manager
        self.transaction_id = transaction_id
        self.original_state: Optional[dict] = None
        self.committed = False
        self.rolled_back = False

    async def __aenter__(self):
        """Start transaction."""
        await self.state_manager._start_transaction(self.transaction_id)
        self.original_state = copy.deepcopy(self.state_manager.state)
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """End transaction."""
        if exc_type is not None and not self.committed:
            # Exception occurred, rollback
            await self.rollback()
        elif not self.committed and not self.rolled_back:
            # Auto-commit if not explicitly committed or rolled back
            await self.commit()

    async def commit(self):
        """Commit transaction."""
        if self.committed or self.rolled_back:
            raise RuntimeError("Transaction already finalized")

        await self.state_manager._commit_transaction(self.transaction_id)
        self.committed = True
        logger.debug(f"Transaction {self.transaction_id} committed")

    async def rollback(self):
        """Rollback transaction."""
        if self.committed or self.rolled_back:
            raise RuntimeError("Transaction already finalized")

        if self.original_state is not None:
            await self.state_manager._rollback_transaction(
                self.transaction_id,
                self.original_state
            )
        self.rolled_back = True
        logger.debug(f"Transaction {self.transaction_id} rolled back")


class StateManager:
    """Thread-safe state manager with transaction support.

    Features:
    - Async lock-based consistency
    - Transaction support with rollback
    - State versioning and history
    - Snapshot creation
    - State validation
    """

    def __init__(
        self,
        initial_state: Optional[dict] = None,
        max_history: int = 100,
        enable_versioning: bool = True
    ):
        """Initialize state manager.

        Args:
            initial_state: Initial state
            max_history: Maximum version history to keep
            enable_versioning: Enable state versioning
        """
        self.state: dict = initial_state or {}
        self.lock = asyncio.Lock()
        self.max_history = max_history
        self.enable_versioning = enable_versioning

        # Version history
        self.versions: list[StateVersion] = []
        self.current_version = 0

        # Active transactions
        self.active_transactions: Dict[str, datetime] = {}

        # Initialize first version
        if enable_versioning:
            self._create_version("initial")

    async def get(self, key: str, default: Any = None) -> Any:
        """Get state value.

        Args:
            key: State key
            default: Default value if key not found

        Returns:
            State value
        """
        async with self.lock:
            return self.state.get(key, default)

    async def get_all(self) -> dict:
        """Get entire state (copy).

        Returns:
            State copy
        """
        async with self.lock:
            return copy.deepcopy(self.state)

    async def set(self, key: str, value: Any) -> None:
        """Set state value.

        Args:
            key: State key
            value: State value
        """
        async with self.lock:
            self.state[key] = value
            if self.enable_versioning:
                self._create_version(f"set_{key}")

    async def update(self, updates: dict) -> None:
        """Update multiple state values.

        Args:
            updates: Dictionary of updates
        """
        async with self.lock:
            self.state.update(updates)
            if self.enable_versioning:
                self._create_version("update")

    async def delete(self, key: str) -> None:
        """Delete state key.

        Args:
            key: State key to delete
        """
        async with self.lock:
            if key in self.state:
                del self.state[key]
                if self.enable_versioning:
                    self._create_version(f"delete_{key}")

    async def clear(self) -> None:
        """Clear all state."""
        async with self.lock:
            self.state.clear()
            if self.enable_versioning:
                self._create_version("clear")

    def transaction(self) -> Transaction:
        """Create a new transaction.

        Returns:
            Transaction context manager

        Example:
            async with state_manager.transaction() as txn:
                await state_manager.set("key", "value")
                # Auto-commits on success, rolls back on exception
        """
        transaction_id = str(uuid4())
        return Transaction(self, transaction_id)

    async def _start_transaction(self, transaction_id: str) -> None:
        """Start transaction (internal)."""
        async with self.lock:
            self.active_transactions[transaction_id] = datetime.now()

    async def _commit_transaction(self, transaction_id: str) -> None:
        """Commit transaction (internal)."""
        async with self.lock:
            if transaction_id in self.active_transactions:
                del self.active_transactions[transaction_id]
                if self.enable_versioning:
                    self._create_version(f"commit_{transaction_id[:8]}")

    async def _rollback_transaction(
        self,
        transaction_id: str,
        original_state: dict
    ) -> None:
        """Rollback transaction (internal)."""
        async with self.lock:
            self.state = original_state
            if transaction_id in self.active_transactions:
                del self.active_transactions[transaction_id]
            if self.enable_versioning:
                self._create_version(f"rollback_{transaction_id[:8]}")

    def _create_version(self, metadata_label: str) -> None:
        """Create state version snapshot (internal, must hold lock)."""
        version = StateVersion(
            version_id=str(uuid4()),
            state=copy.deepcopy(self.state),
            timestamp=datetime.now(),
            metadata={"label": metadata_label}
        )

        self.versions.append(version)
        self.current_version = len(self.versions) - 1

        # Trim history
        if len(self.versions) > self.max_history:
            self.versions = self.versions[-self.max_history:]
            self.current_version = len(self.versions) - 1

    async def get_version(self, version_id: str) -> Optional[StateVersion]:
        """Get specific version by ID.

        Args:
            version_id: Version ID

        Returns:
            State version or None
        """
        async with self.lock:
            for version in self.versions:
                if version.version_id == version_id:
                    return version
            return None

    async def get_version_history(self, limit: int = 10) -> list[StateVersion]:
        """Get recent version history.

        Args:
            limit: Maximum versions to return

        Returns:
            List of recent versions
        """
        async with self.lock:
            return self.versions[-limit:]

    async def restore_version(self, version_id: str) -> bool:
        """Restore state to specific version.

        Args:
            version_id: Version ID to restore

        Returns:
            True if restored, False if version not found
        """
        async with self.lock:
            for version in self.versions:
                if version.version_id == version_id:
                    self.state = copy.deepcopy(version.state)
                    self._create_version(f"restore_{version_id[:8]}")
                    return True
            return False

    async def create_snapshot(self, label: str = "") -> StateVersion:
        """Create named snapshot.

        Args:
            label: Snapshot label

        Returns:
            Created snapshot
        """
        async with self.lock:
            snapshot = StateVersion(
                version_id=str(uuid4()),
                state=copy.deepcopy(self.state),
                timestamp=datetime.now(),
                metadata={"label": label, "snapshot": True}
            )
            return snapshot

    def get_stats(self) -> dict:
        """Get state manager statistics."""
        return {
            "state_size": len(self.state),
            "version_count": len(self.versions),
            "current_version": self.current_version,
            "active_transactions": len(self.active_transactions),
            "versioning_enabled": self.enable_versioning,
        }
