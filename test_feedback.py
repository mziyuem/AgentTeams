"""测试反馈传递"""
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
        
        print(f"[Writer] Call {self.call_count}, iter={iteration}, results={len(subtask_results)}")
        
        if self.call_count == 1:
            return """ACTION: @reviewer
INSTRUCTION: Review this"""
        
        if subtask_results:
            print(f"[Writer] Got feedback: {subtask_results[0]['output']}")
            return "TASK_COMPLETED"
        
        print(f"[Writer] No feedback yet, waiting...")
        return "Waiting..."

class ReviewerAgent:
    async def ainvoke(self, state):
        print(f"[Reviewer] Reviewing...")
        return "Looks good! TASK_COMPLETED"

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
