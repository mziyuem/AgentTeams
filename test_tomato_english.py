"""Test tomato novel team with English output"""
import asyncio
import anthropic
from typing import Dict, Any, List
from langgraph.agent_team import (
    AsyncTaskTreeScheduler,
    ActionParser,
    ExecutionConfig,
)

API_KEY = "XK8R31BK-TF31-J1DK-K4ZM-BRDRNWBJXMAH"
BASE_URL = "https://yunyi.rdzhvip.com/claude"


class ClaudeAgent:
    """Claude API Agent"""
    def __init__(self, name: str, system_prompt: str, model: str = "claude-sonnet-4-6"):
        self.name = name
        self.system_prompt = system_prompt
        self.model = model
        self.client = anthropic.Anthropic(api_key=API_KEY, base_url=BASE_URL)

    async def ainvoke(self, state: Dict[str, Any]) -> str:
        iteration = state.get("iteration", 0)
        context = state.get("context", {})
        subtask_results = state.get("subtask_results", [])
        caller_request = state.get("caller_request", None)
        my_last_output = state.get("my_last_output", None)

        user_message = self._build_user_message(iteration, context, subtask_results, caller_request, my_last_output)

        print(f"\n{'='*60}")
        print(f"[{self.name}] Iteration {iteration + 1}")
        print(f"{'='*60}")
        print(f"Message length: {len(user_message)} chars")
        if caller_request:
            print(f"Has caller_request: YES ({len(caller_request)} chars)")
        if my_last_output:
            print(f"Has my_last_output: YES ({len(my_last_output)} chars)")
        if subtask_results:
            print(f"Has subtask_results: YES ({len(subtask_results)} items)")

        try:
            response = await asyncio.to_thread(
                self.client.messages.create,
                model=self.model,
                max_tokens=8000,
                system=self.system_prompt,
                messages=[{"role": "user", "content": user_message}]
            )
            content = response.content[0].text
            print(f"Output length: {len(content)} chars")
            print(f"Output preview: {content[:200]}...")
            return content
        except Exception as e:
            print(f"API Error: {e}")
            return f"ERROR: {str(e)}"

    def _build_user_message(self, iteration: int, context: Dict, subtask_results: List, caller_request: str = None, my_last_output: str = None) -> str:
        # First iteration (iteration=1): provide the task
        if iteration == 1 and not caller_request and not my_last_output:
            message = "Please create a complete novel outline with:\n"
            message += "- World setting\n"
            message += "- Main characters\n"
            message += "- Plot summary\n"
            message += "- Key plot points\n\n"
            message += "After creating, you can request review by outputting: ACTION: @Reviewer\n"
            return message

        message = f"This is iteration {iteration}.\n\n"

        if caller_request:
            message += "Previous request:\n"
            message += f"{caller_request}\n\n"

        if my_last_output:
            message += "Your previous output:\n"
            message += f"{my_last_output}\n\n"

        if subtask_results:
            message += "Feedback received:\n"
            for result in subtask_results:
                agent_name = result.get("agent_name", "unknown")
                output = result.get("output", result)
                message += f"\nFrom {agent_name}:\n{output}\n"
            message += "\n"

        message += "Please provide your response."
        return message


WRITER_PROMPT = """You are helping to create a novel outline. When asked, provide a complete outline with:
- World setting
- Main characters
- Plot summary
- Key plot points

After creating the outline, you can request review by outputting: ACTION: @Reviewer

When you receive feedback, you can revise or complete the task by outputting: TASK_COMPLETED"""

REVIEWER_PROMPT = """You are helping to review a novel outline.

When you receive an outline in [Caller's Request], provide constructive feedback on:
- Originality
- Character development
- Plot structure
- Overall quality

After reviewing, output: TASK_COMPLETED"""


async def main():
    print("Testing Tomato Novel Team (English)")
    print("="*70)

    agent_registry = {
        "Writer": ClaudeAgent("Writer", WRITER_PROMPT),
        "Reviewer": ClaudeAgent("Reviewer", REVIEWER_PROMPT),
    }

    scheduler = AsyncTaskTreeScheduler(
        agent_registry=agent_registry,
        parser=ActionParser(),
        executor_config=ExecutionConfig(max_iterations=10, timeout=300.0),
        max_concurrent_tasks=5
    )

    root_task = scheduler.create_root_task(
        agent_name="Writer",
        instruction="Create novel outline",
        initial_state={"project": "Fantasy Novel"},
        max_depth=10,
        timeout=300.0
    )

    result = await scheduler.execute_task_iterative(root_task)

    print(f"\n{'='*70}")
    print(f"Result: {result.get('status')}")
    print(f"Iterations: {result.get('iterations')}")
    print(f"{'='*70}")


if __name__ == "__main__":
    asyncio.run(main())
