"""测试栈执行顺序"""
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
        return """ACTION: @reviewer
INSTRUCTION: Review"""

class ReviewerAgent:
    async def ainvoke(self, state):
        return "TASK_COMPLETED"

async def main():
    scheduler = AsyncTaskTreeScheduler(
        agent_registry={"writer": WriterAgent(), "reviewer": ReviewerAgent()},
        parser=ActionParser(),
        executor_config=ExecutionConfig(max_iterations=2, timeout=5.0)
    )
    
    root = scheduler.create_root_task(agent_name="writer", instruction="Test")
    
    # 只运行一次迭代
    result = await scheduler.execute_task_iterative(root)
    print(f"Status: {result.get('status')}")

asyncio.run(main())
