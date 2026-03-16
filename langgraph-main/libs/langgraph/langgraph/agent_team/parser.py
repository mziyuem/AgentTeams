"""
Action parser for extracting agent actions from LLM outputs.

Supports multiple output formats:
- Structured format with ACTION/INSTRUCTION/CONTEXT markers
- JSON format
- Natural language parsing
"""

from __future__ import annotations

import json
import re
from typing import Any, Optional

from langgraph.agent_team.protocol import ActionType, AgentAction


class ActionParser:
    """Parser for agent action outputs.

    Extracts structured actions from agent outputs including:
    - @agent calls
    - Task completion markers
    - Failure signals
    - Context passing
    """

    # Markers
    TASK_COMPLETED_MARKER = "TASK_COMPLETED"
    TASK_FAILED_MARKER = "TASK_FAILED"

    # Patterns
    ACTION_PATTERN = re.compile(r"ACTION:\s*(.+?)(?:\n|$)", re.IGNORECASE)
    AGENT_CALL_PATTERN = re.compile(r"@(\w+)", re.IGNORECASE)
    INSTRUCTION_PATTERN = re.compile(
        r"INSTRUCTION:\s*(.+?)(?=\n(?:CONTEXT|ACTION|$))",
        re.IGNORECASE | re.DOTALL
    )
    CONTEXT_PATTERN = re.compile(
        r"CONTEXT:\s*(\{.+?\})",
        re.IGNORECASE | re.DOTALL
    )
    REASON_PATTERN = re.compile(r"REASON:\s*(.+?)(?:\n|$)", re.IGNORECASE)

    def __init__(self, strict: bool = False):
        """Initialize parser.

        Args:
            strict: If True, raise errors on parse failures.
                   If False, return CONTINUE action on parse failures.
        """
        self.strict = strict

    def parse(self, output: Any) -> AgentAction:
        """Parse agent output into an action.

        Args:
            output: Agent output (string, dict, or object with 'content' attribute)

        Returns:
            Parsed AgentAction
        """
        # Extract text content
        text = self._extract_text(output)

        # Try structured format first
        action = self._parse_structured(text)
        if action:
            return action

        # Try JSON format
        action = self._parse_json(text)
        if action:
            return action

        # Try natural language
        action = self._parse_natural(text)
        if action:
            return action

        # Default: continue polling
        if self.strict:
            raise ValueError(f"Failed to parse action from output: {text[:200]}")

        return AgentAction(type=ActionType.CONTINUE)

    def _extract_text(self, output: Any) -> str:
        """Extract text from various output formats."""
        if isinstance(output, str):
            return output
        elif isinstance(output, dict):
            # Try common keys
            for key in ["content", "output", "text", "message"]:
                if key in output:
                    return str(output[key])
            return json.dumps(output)
        elif hasattr(output, "content"):
            return str(output.content)
        else:
            return str(output)

    def _parse_structured(self, text: str) -> Optional[AgentAction]:
        """Parse structured format with ACTION/INSTRUCTION/CONTEXT markers."""
        # Check for completion
        if self.TASK_COMPLETED_MARKER in text.upper():
            return AgentAction(
                type=ActionType.COMPLETE,
                result=self._extract_result(text)
            )

        # Check for failure
        if self.TASK_FAILED_MARKER in text.upper():
            reason_match = self.REASON_PATTERN.search(text)
            reason = reason_match.group(1).strip() if reason_match else "Unknown"
            return AgentAction(
                type=ActionType.FAIL,
                reason=reason
            )

        # Check for agent call
        action_match = self.ACTION_PATTERN.search(text)
        if action_match:
            action_text = action_match.group(1).strip()
            agent_match = self.AGENT_CALL_PATTERN.search(action_text)

            if agent_match:
                target_agent = agent_match.group(1)

                # Extract instruction
                instruction_match = self.INSTRUCTION_PATTERN.search(text)
                instruction = (
                    instruction_match.group(1).strip()
                    if instruction_match
                    else ""
                )

                # Extract context
                context = {}
                context_match = self.CONTEXT_PATTERN.search(text)
                if context_match:
                    try:
                        context = json.loads(context_match.group(1))
                    except json.JSONDecodeError:
                        pass

                return AgentAction(
                    type=ActionType.CALL_AGENT,
                    target_agent=target_agent,
                    instruction=instruction,
                    context=context
                )

        return None

    def _parse_json(self, text: str) -> Optional[AgentAction]:
        """Parse JSON format."""
        try:
            # Try to find JSON in text
            json_match = re.search(r'\{.+\}', text, re.DOTALL)
            if not json_match:
                return None

            data = json.loads(json_match.group(0))

            # Extract action type
            action_type_str = data.get("action", data.get("type", "")).lower()

            if action_type_str == "complete" or data.get("completed"):
                return AgentAction(
                    type=ActionType.COMPLETE,
                    result=data.get("result")
                )
            elif action_type_str == "fail" or data.get("failed"):
                return AgentAction(
                    type=ActionType.FAIL,
                    reason=data.get("reason", "Unknown")
                )
            elif action_type_str == "call_agent" or "agent" in data:
                return AgentAction(
                    type=ActionType.CALL_AGENT,
                    target_agent=data.get("agent", data.get("target_agent")),
                    instruction=data.get("instruction", ""),
                    context=data.get("context", {})
                )

        except (json.JSONDecodeError, KeyError):
            pass

        return None

    def _parse_natural(self, text: str) -> Optional[AgentAction]:
        """Parse natural language format."""
        text_lower = text.lower()

        # Check for completion signals
        completion_signals = [
            "task complete", "task is complete", "finished",
            "done", "completed successfully"
        ]
        if any(signal in text_lower for signal in completion_signals):
            return AgentAction(type=ActionType.COMPLETE)

        # Check for failure signals
        failure_signals = [
            "task failed", "cannot complete", "unable to",
            "error", "failed"
        ]
        if any(signal in text_lower for signal in failure_signals):
            return AgentAction(
                type=ActionType.FAIL,
                reason="Task failed (natural language detection)"
            )

        # Check for agent calls
        agent_match = self.AGENT_CALL_PATTERN.search(text)
        if agent_match:
            target_agent = agent_match.group(1)
            # Extract instruction (text after @agent)
            instruction = text[agent_match.end():].strip()

            return AgentAction(
                type=ActionType.CALL_AGENT,
                target_agent=target_agent,
                instruction=instruction
            )

        return None

    def _extract_result(self, text: str) -> Optional[dict]:
        """Extract result from completion text."""
        # Try to find JSON result
        json_match = re.search(r'RESULT:\s*(\{.+?\})', text, re.DOTALL | re.IGNORECASE)
        if json_match:
            try:
                return json.loads(json_match.group(1))
            except json.JSONDecodeError:
                pass

        return None

    def format_action_prompt(self) -> str:
        """Get prompt template for action formatting."""
        return """
You can perform the following actions:

1. Call another agent:
   ACTION: @agent_name
   INSTRUCTION: What you want the agent to do
   CONTEXT: {"key": "value"}

2. Complete the task:
   TASK_COMPLETED
   RESULT: {"key": "value"}

3. Fail the task:
   TASK_FAILED
   REASON: Why the task failed

4. Continue working (default):
   Just output your thoughts and continue.
"""
