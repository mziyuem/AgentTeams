"""测试正确的agent逻辑"""
import asyncio
import sys
sys.path.insert(0, "F:/AgentTeams/langgraph-main/libs/langgraph")

from langgraph.agent_team import (
    AsyncTaskTreeScheduler,
    ActionParser,
    ExecutionConfig,
)

class WriterAgent:
    def __init__(self):
        self.call_count = 0
    
    async def ainvoke(self, state):
        self.call_count += 1
        iteration = state.get("iteration", 0)
        subtask_results = state.get("subtask_results", [])
        
        print(f"[Writer] Call {self.call_count}, iter={iteration}, has_results={len(subtask_results)>0}")
        
        # 如果已经有子任务结果，说明审查完成了
        if subtask_results:
            print(f"[Writer] Got {len(subtask_results)} results, completing task")
            return "TASK_COMPLETED"
        
        # 第一次调用，请求审查
        if self.call_count == 1:
            print(f"[Writer] First call, requesting review")
            return """ACTION: @reviewer
INSTRUCTION: Review this"""
        
        # 不应该到这里
        print(f"[Writer] Unexpected state")
        return "TASK_COMPLETED"

class ReviewerAgent:
    async def ainvoke(self, state):
        print(f"[Reviewer] Reviewing...")
        return "Great! TASK_COMPLETED"

async def main():
    writer = WriterAgent()
    scheduler = AsyncTaskTreeScheduler(
        agent_registry={"writer": writer, "reviewer": ReviewerAgent()},
        parser=ActionParser(),
        executor_config=ExecutionConfig(max_iterations=5, timeout=10.0)
    )
    
    root = scheduler.create_root_task(agent_name="writer", instruction="Test")
    result = await scheduler.execute_task_iterative(root)
    
    print(f"\nStatus: {result.get('status')}")
    print(f"Writer calls: {writer.call_count}")

asyncio.run(main())
