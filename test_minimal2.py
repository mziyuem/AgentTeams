"""最小测试 - 检查iteration=0的情况"""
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
        print(f"[W] iter={iteration}", flush=True)
        sys.stderr.write(f"[W-DEBUG] state keys: {list(state.keys())}\n")
        sys.stderr.flush()
        
        # 第一次迭代应该是0，但实际是1
        if iteration <= 1:
            return """ACTION: @reviewer
INSTRUCTION: Review"""
        return "TASK_COMPLETED"

class ReviewerAgent:
    async def ainvoke(self, state):
        print(f"[R] called", flush=True)
        return "TASK_COMPLETED"

async def main():
    scheduler = AsyncTaskTreeScheduler(
        agent_registry={"writer": WriterAgent(), "reviewer": ReviewerAgent()},
        parser=ActionParser(),
        executor_config=ExecutionConfig(max_iterations=3, timeout=5.0)
    )
    
    root = scheduler.create_root_task(agent_name="writer", instruction="Test")
    result = await scheduler.execute_task_iterative(root)
    print(f"Status: {result.get('status')}")

asyncio.run(main())
