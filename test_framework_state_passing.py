"""
测试框架的状态传递和conversation_history功能
使用mock agents，不依赖真实API
"""

import asyncio
from langgraph.agent_team import (
    AsyncTaskTreeScheduler,
    ActionParser,
    ExecutionConfig,
)


class MockWriterAgent:
    """模拟写手"""
    
    async def ainvoke(self, state):
        iteration = state.get("iteration", 0)
        conversation_history = state.get("conversation_history", [])
        
        print(f"\n【写手】第 {iteration + 1} 次迭代")
        print(f"  收到的conversation_history: {len(conversation_history)} 条记录")
        
        if iteration == 0:
            # 第一次：创作大纲
            outline = """
## 《修仙爽文大纲》

### 世界观
修仙界有气运系统

### 人物
- 女主：云挽月
- 男主：谢青澜

### 剧情
三卷结构，逆天改命
"""
            print(f"  写手创作了大纲")
            return f"{outline}\n\nACTION: @审查员\nINSTRUCTION: 请审查这个大纲"
        
        elif iteration == 1:
            # 第二次：收到审查员反馈后修改
            subtask_results = state.get("subtask_results", [])
            print(f"  收到 {len(subtask_results)} 个子任务结果")
            
            if subtask_results:
                print(f"  审查员的反馈: {subtask_results[0].get('output', '')[:100]}...")
                return "TASK_COMPLETED\nRESULT: 大纲已根据反馈修改完成"
            else:
                return "等待审查员反馈..."
        
        return "TASK_COMPLETED"


class MockReviewerAgent:
    """模拟审查员"""
    
    async def ainvoke(self, state):
        iteration = state.get("iteration", 0)
        conversation_history = state.get("conversation_history", [])
        
        print(f"\n【审查员】第 {iteration + 1} 次迭代")
        print(f"  收到的conversation_history: {len(conversation_history)} 条记录")
        
        # 打印协作历史
        if conversation_history:
            print(f"\n  【团队协作历史】")
            for i, record in enumerate(conversation_history):
                agent_name = record.get("agent", "未知")
                output = record.get("output", "")
                print(f"    {i+1}. {agent_name}: {output[:100]}...")
        
        if iteration == 0:
            # 检查是否收到了写手的大纲
            found_outline = False
            for record in conversation_history:
                if "写手" in record.get("agent", "") and "大纲" in str(record.get("output", "")):
                    found_outline = True
                    print(f"\n  ✓ 成功收到写手的大纲！")
                    break
            
            if found_outline:
                feedback = """
审查意见：
1. 世界观设定需要更详细
2. 人物性格需要更立体
3. 爆点设计需要更密集

建议修改后重新提交。
"""
                return f"ACTION: @写手\nINSTRUCTION: {feedback}"
            else:
                print(f"\n  ✗ 没有收到写手的大纲！")
                return "TASK_FAILED\nREASON: 没有收到需要审查的内容"
        
        return "TASK_COMPLETED"


async def main():
    print("="*70)
    print("测试框架的状态传递功能")
    print("="*70)
    
    # 创建mock agents
    agent_registry = {
        "写手": MockWriterAgent(),
        "审查员": MockReviewerAgent()
    }
    
    # 创建调度器
    scheduler = AsyncTaskTreeScheduler(
        agent_registry=agent_registry,
        parser=ActionParser(),
        executor_config=ExecutionConfig(max_iterations=10)
    )
    
    # 创建根任务
    root_task = scheduler.create_root_task(
        agent_name="写手",
        instruction="创作大纲",
        initial_state={"conversation_history": []}
    )
    
    # 执行任务
    print("\n开始执行...\n")
    result = await scheduler.execute_task_iterative(root_task)
    
    # 输出结果
    print("\n" + "="*70)
    print("执行结果")
    print("="*70)
    print(f"状态: {result.get('status')}")
    print(f"迭代次数: {result.get('iterations')}")
    
    metrics = scheduler.get_metrics()
    print(f"\n总任务数: {metrics['total_tasks']}")
    print(f"完成任务数: {metrics['completed_tasks']}")
    print(f"成功率: {metrics['success_rate']:.2%}")
    
    if metrics['completed_tasks'] == metrics['total_tasks']:
        print("\n✓ 测试通过：状态传递正常工作！")
    else:
        print("\n✗ 测试失败：状态传递有问题")


if __name__ == "__main__":
    asyncio.run(main())
