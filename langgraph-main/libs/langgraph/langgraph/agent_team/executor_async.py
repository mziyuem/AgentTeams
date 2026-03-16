"""
Async agent loop executor.

Executes agent polling loops with support for:
- Async and sync agents
- Timeout control
- Retry on error
- Action callbacks
- Iteration limiting
"""

from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass
from typing import Any, Callable, Optional

from langgraph.agent_team.parser import ActionParser
from langgraph.agent_team.protocol import ActionType, AgentAction


@dataclass
class ExecutionConfig:
    """Configuration for agent execution."""
    max_iterations: int = 50
    timeout: float = 300.0
    enable_logging: bool = True
    checkpoint_interval: int = 5
    retry_on_error: bool = True
    max_retries: int = 3
    backoff_base: float = 2.0
    min_backoff: float = 1.0
    max_backoff: float = 60.0


class AsyncAgentLoopExecutor:
    """Async agent polling loop executor.

    Executes an agent in a loop until:
    - Agent returns COMPLETE action
    - Agent returns CALL_AGENT action (delegates to subtask)
    - Agent returns FAIL action
    - Max iterations reached
    - Timeout occurs
    """

    def __init__(
        self,
        agent: Callable,
        parser: ActionParser,
        config: Optional[ExecutionConfig] = None
    ):
        """Initialize executor.

        Args:
            agent: Agent callable (sync or async)
            parser: Action parser
            config: Execution configuration
        """
        self.agent = agent
        self.parser = parser
        self.config = config or ExecutionConfig()
        self.iteration_count = 0

    async def execute(
        self,
        state: dict,
        context: Optional[dict] = None,
        on_action: Optional[Callable[[AgentAction], Any]] = None
    ) -> dict:
        """Execute agent polling loop.

        Args:
            state: Current state
            context: Execution context
            on_action: Optional callback for each action

        Returns:
            Execution result with status, result, and iteration count
        """
        self.iteration_count = 0
        context = context or {}
        retry_count = 0

        while self.iteration_count < self.config.max_iterations:
            self.iteration_count += 1

            try:
                # Execute agent
                output = await self._invoke_agent(state, context)

                # Store raw output for later use
                self.last_raw_output = output

                # DEBUG
                import sys

                # Extract WORK_PRODUCT if present
                work_product_match = re.search(
                    r"WORK_PRODUCT:\s*(.+?)(?=\n(?:ACTION|TASK_COMPLETED|TASK_FAILED|$))",
                    output,
                    re.IGNORECASE | re.DOTALL
                )
                if work_product_match:
                    extracted_work = work_product_match.group(1).strip()

                    # Check if this is a continuation or a new work_product
                    # If the new work_product is significantly longer, it's likely a complete rewrite
                    # If it's similar length or shorter, it might be a continuation
                    existing_work = state.get("work_product", "")

                    if existing_work and len(extracted_work) < len(existing_work) * 0.5:
                        # Likely a continuation, append
                        state["work_product"] = existing_work + "\n\n" + extracted_work
                        sys.stderr.write(f"[EXECUTOR-DEBUG] Appended WORK_PRODUCT: {len(extracted_work)} chars (total: {len(state['work_product'])} chars)\n")
                    else:
                        # New or complete work_product, replace
                        state["work_product"] = extracted_work
                        sys.stderr.write(f"[EXECUTOR-DEBUG] Extracted WORK_PRODUCT: {len(extracted_work)} chars\n")

                    sys.stderr.flush()

                sys.stderr.write(f"[EXECUTOR-DEBUG] iteration={self.iteration_count}, output={output[:100]}\n")
                sys.stderr.flush()

                # Parse action
                action = self.parser.parse(output)

                sys.stderr.write(f"[EXECUTOR-DEBUG] action.type={action.type}\n")
                sys.stderr.flush()

                # Trigger callback
                if on_action:
                    await self._trigger_callback(on_action, action)

                # Handle action
                if action.type == ActionType.COMPLETE:
                    return {
                        "status": "completed",
                        "result": action.result,
                        "iterations": self.iteration_count
                    }

                elif action.type == ActionType.CALL_AGENT:
                    return {
                        "status": "call_agent",
                        "action": action,
                        "iterations": self.iteration_count
                    }

                elif action.type == ActionType.FAIL:
                    return {
                        "status": "failed",
                        "reason": action.reason,
                        "iterations": self.iteration_count
                    }

                # CONTINUE: update state and continue
                if isinstance(output, dict):
                    state = {**state, **output}

                # Reset retry count on success
                retry_count = 0

                # Yield control
                await asyncio.sleep(0)

            except Exception as e:
                if self.config.retry_on_error and retry_count < self.config.max_retries:
                    # Calculate backoff
                    backoff = min(
                        self.config.max_backoff,
                        max(
                            self.config.min_backoff,
                            self.config.backoff_base ** retry_count
                        )
                    )
                    retry_count += 1

                    # Wait and retry
                    await asyncio.sleep(backoff)
                    continue
                else:
                    return {
                        "status": "failed",
                        "reason": f"Exception: {str(e)}",
                        "error": e,
                        "iterations": self.iteration_count
                    }

        # Max iterations exceeded
        return {
            "status": "timeout",
            "reason": "Max iterations exceeded",
            "iterations": self.iteration_count
        }

    async def _invoke_agent(self, state: dict, context: dict) -> Any:
        """Invoke agent (handles both sync and async)."""
        agent_input = {
            **state,
            "context": context,
            "iteration": self.iteration_count
        }

        # Check if agent is async
        if asyncio.iscoroutinefunction(self.agent):
            return await self.agent(agent_input)
        elif hasattr(self.agent, "ainvoke"):
            return await self.agent.ainvoke(agent_input)
        elif hasattr(self.agent, "invoke"):
            # Sync agent - run in thread pool
            return await asyncio.to_thread(self.agent.invoke, agent_input)
        else:
            # Assume callable
            return await asyncio.to_thread(self.agent, agent_input)

    async def _trigger_callback(
        self,
        callback: Callable[[AgentAction], Any],
        action: AgentAction
    ) -> None:
        """Trigger action callback (handles both sync and async)."""
        if asyncio.iscoroutinefunction(callback):
            await callback(action)
        else:
            callback(action)
