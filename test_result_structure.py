"""测试结果结构"""
import asyncio
import sys
sys.path.insert(0, "F:/AgentTeams/langgraph-main/libs/langgraph")

from langgraph.agent_team import (
    AsyncTaskTreeScheduler,
    ActionParser,
    ExecutionConfig,
)

class WriterAgent:
    async def ainvoke(self, state):
        iteration = state.get("iteration", 0)
        subtask_results = state.get("subtask_results", [])
        
        if iteration == 1:
            return """ACTION: @reviewer
INSTRUCTION: Review this"""
        
        if subtask_results:
            print(f"[Writer] subtask_results: {subtask_results}")
            result = subtask_results[0]
            print(f"[Writer] result keys: {result.keys()}")
            print(f"[Writer] agent_name: {result.get('agent_name')}")
            print(f"[Writer] output: {result.get('output')}")
            print(f"[Writer] full_result: {result.get('full_result')}")
            return "TASK_COMPLETED"
        
        return "Waiting..."

class ReviewerAgent:
    async def ainvoke(self, state):
        return "Great work! TASK_COMPLETED"

async def main():
    scheduler = AsyncTaskTreeScheduler(
        agent_registry={"writer": WriterAgent(), "reviewer": ReviewerAgent()},
        parser=ActionParser(),
        executor_config=ExecutionConfig(max_iterations=5, timeout=10.0)
    )
    
    root = scheduler.create_root_task(agent_name="writer", instruction="Test")
    result = await scheduler.execute_task_iterative(root)
    print(f"\nStatus: {result.get('status')}")

asyncio.run(main())
