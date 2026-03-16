"""简化的番茄小说测试"""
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
        
        if iteration == 1 and not subtask_results:
            return """ACTION: @reviewer
INSTRUCTION: 审查这个大纲
CONTEXT: {"outline": "修仙爽文大纲"}"""
        
        if subtask_results:
            feedback = subtask_results[0]['output']
            print(f"[写手] 收到反馈: {feedback}")
            return "TASK_COMPLETED"
        
        return "等待反馈..."

class ReviewerAgent:
    async def ainvoke(self, state):
        print(f"[审查员] 收到大纲，开始审查")
        return "大纲很好！TASK_COMPLETED"

async def main():
    scheduler = AsyncTaskTreeScheduler(
        agent_registry={"writer": WriterAgent(), "reviewer": ReviewerAgent()},
        parser=ActionParser(),
        executor_config=ExecutionConfig(max_iterations=5, timeout=10.0)
    )
    
    root = scheduler.create_root_task(agent_name="writer", instruction="创作大纲")
    result = await scheduler.execute_task_iterative(root)
    
    print(f"\n最终状态: {result.get('status')}")
    print(f"迭代次数: {result.get('iterations')}")

asyncio.run(main())
