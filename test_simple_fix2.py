"""测试修复后的框架 - 添加更多调试"""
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
        
        print(f"[W] iter={iteration} results={len(subtask_results)}", flush=True)
        sys.stderr.write(f"[W-DEBUG] iteration={iteration}, subtask_results={subtask_results}\n")
        sys.stderr.flush()
        
        if iteration == 0:
            output = """ACTION: @reviewer
INSTRUCTION: Review this outline
CONTEXT: {"outline": "test"}"""
            sys.stderr.write(f"[W-DEBUG] Returning call_agent action\n")
            sys.stderr.flush()
            return output
        
        if subtask_results:
            print(f"[W] Got feedback: {subtask_results[0]['output']}", flush=True)
            return "TASK_COMPLETED"
        
        return "Waiting for feedback..."

class ReviewerAgent:
    def __init__(self):
        self.call_count = 0
    
    async def ainvoke(self, state):
        self.call_count += 1
        sys.stderr.write(f"[R-DEBUG] Reviewer called\n")
        sys.stderr.flush()
        print(f"[R] called", flush=True)
        return "Looks good! TASK_COMPLETED"

async def main():
    writer = WriterAgent()
    reviewer = ReviewerAgent()
    
    scheduler = AsyncTaskTreeScheduler(
        agent_registry={"writer": writer, "reviewer": reviewer},
        parser=ActionParser(),
        executor_config=ExecutionConfig(max_iterations=5, timeout=10.0)
    )
    
    root = scheduler.create_root_task(
        agent_name="writer",
        instruction="Create outline"
    )
    
    result = await scheduler.execute_task_iterative(root)
    
    print(f"\nStatus: {result.get('status')}")
    print(f"Writer calls: {writer.call_count}")
    print(f"Reviewer calls: {reviewer.call_count}")

if __name__ == "__main__":
    asyncio.run(main())
