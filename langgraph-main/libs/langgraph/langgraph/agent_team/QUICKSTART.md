# 动态协作型 Agent Team Runtime - 快速开始指南

## 安装

Agent Team Runtime 已集成到 LangGraph 中，位于 `langgraph.agent_team` 模块。

```bash
cd F:\AgentTeams\langgraph-main\libs\langgraph
pip install -e .
```

## 5分钟快速开始

### 1. 创建一个简单的 Agent

```python
import asyncio
from langgraph.agent_team import (
    AsyncTaskTreeScheduler,
    ActionParser,
    ExecutionConfig
)

class SimpleAgent:
    """简单的工作 Agent"""

    async def ainvoke(self, state):
        iteration = state.get("iteration", 0)

        # 执行3次迭代后完成
        if iteration >= 3:
            return "TASK_COMPLETED\nRESULT: {\"status\": \"done\"}"

        # 继续工作
        return f"Working on iteration {iteration}..."

async def main():
    # 1. 创建 Agent 注册表
    agent_registry = {
        "worker": SimpleAgent()
    }

    # 2. 创建调度器
    scheduler = AsyncTaskTreeScheduler(
        agent_registry=agent_registry,
        parser=ActionParser(),
        executor_config=ExecutionConfig(max_iterations=10)
    )

    # 3. 创建任务
    root_task = scheduler.create_root_task(
        agent_name="worker",
        instruction="Complete the task"
    )

    # 4. 执行任务
    result = await scheduler.execute_task_iterative(root_task)

    print(f"Result: {result}")
    print(f"Metrics: {scheduler.get_metrics()}")

if __name__ == "__main__":
    asyncio.run(main())
```

### 2. 创建协作 Agent

```python
class CoordinatorAgent:
    """协调器 Agent - 调用其他 Agent"""

    async def ainvoke(self, state):
        iteration = state.get("iteration", 0)

        if iteration == 0:
            # 第一次迭代：调用 worker
            return """
ACTION: @worker
INSTRUCTION: Process the data
CONTEXT: {"data": "input"}
"""
        elif iteration == 1:
            # 第二次迭代：检查子任务结果
            subtask_results = state.get("subtask_results", [])
            if subtask_results:
                return "TASK_COMPLETED\nRESULT: {\"status\": \"done with help\"}"

        return "Waiting for worker..."

class WorkerAgent:
    """工作 Agent"""

    async def ainvoke(self, state):
        # 直接完成任务
        return "TASK_COMPLETED\nRESULT: {\"processed\": true}"

async def main():
    # Agent 注册表
    agent_registry = {
        "coordinator": CoordinatorAgent(),
        "worker": WorkerAgent()
    }

    # 创建调度器
    scheduler = AsyncTaskTreeScheduler(
        agent_registry=agent_registry,
        parser=ActionParser()
    )

    # 执行协作任务
    root_task = scheduler.create_root_task(
        agent_name="coordinator",
        instruction="Coordinate the work"
    )

    result = await scheduler.execute_task_iterative(root_task)

    print(f"Result: {result}")
    print(f"Task Tree: {scheduler.get_task_tree_dict()}")

if __name__ == "__main__":
    asyncio.run(main())
```

### 3. 添加错误处理和重试

```python
from langgraph.agent_team import (
    ErrorHandler,
    RetryManager,
    RetryPolicy,
    RetryStrategy,
    CircuitBreaker
)

async def main():
    # 创建错误处理器
    error_handler = ErrorHandler(enable_auto_recovery=True)

    # 创建重试管理器
    retry_manager = RetryManager()
    retry_policy = RetryPolicy(
        max_attempts=3,
        strategy=RetryStrategy.EXPONENTIAL,
        base_delay=1.0
    )

    # 创建断路器
    circuit_breaker = CircuitBreaker(name="my_service")

    # 可能失败的操作
    async def risky_operation():
        # 你的业务逻辑
        return "success"

    try:
        # 使用重试和断路器
        result = await retry_manager.execute_with_retry(
            lambda: circuit_breaker.call(risky_operation),
            policy=retry_policy
        )
        print(f"Success: {result}")
    except Exception as e:
        # 处理错误
        error_record = await error_handler.handle_error(e)
        print(f"Error: {error_record.category.value}")

    # 查看统计
    print(f"Retry stats: {retry_manager.get_stats()}")
    print(f"Circuit breaker: {circuit_breaker.get_stats()}")

if __name__ == "__main__":
    asyncio.run(main())
```

### 4. 添加监控

```python
from langgraph.agent_team import MonitoringSystem

# 创建监控系统
monitoring = MonitoringSystem(namespace="my_app")

# 记录指标
monitoring.increment_counter("tasks_completed")
monitoring.set_gauge("active_tasks", 5)
monitoring.observe_histogram("task_duration_seconds", 2.5)

# 获取指标摘要
summary = monitoring.get_metrics_summary()
print(summary)

# 导出 Prometheus 格式
prometheus_metrics = monitoring.export_prometheus()
print(prometheus_metrics)
```

### 5. 添加状态管理

```python
from langgraph.agent_team import StateManager

async def main():
    # 创建状态管理器
    state_manager = StateManager(
        initial_state={"counter": 0},
        enable_versioning=True
    )

    # 基本操作
    await state_manager.set("key", "value")
    value = await state_manager.get("key")

    # 使用事务
    async with state_manager.transaction() as txn:
        await state_manager.set("counter", 1)
        await state_manager.update({"status": "active"})
        await txn.commit()  # 或自动回滚

    # 查看状态
    state = await state_manager.get_all()
    print(f"State: {state}")

    # 查看版本历史
    history = await state_manager.get_version_history(limit=5)
    print(f"History: {len(history)} versions")

if __name__ == "__main__":
    asyncio.run(main())
```

## Agent 动作协议

Agent 通过输出特定格式来控制执行流程：

### 1. 完成任务

```python
return "TASK_COMPLETED\nRESULT: {\"status\": \"done\"}"
```

### 2. 调用其他 Agent

```python
return """
ACTION: @agent_name
INSTRUCTION: What you want the agent to do
CONTEXT: {"key": "value"}
"""
```

### 3. 任务失败

```python
return "TASK_FAILED\nREASON: Why it failed"
```

### 4. 继续工作

```python
return "Still working on it..."
```

## 配置选项

### ExecutionConfig

```python
ExecutionConfig(
    max_iterations=50,      # 最大迭代次数
    timeout=300.0,          # 超时时间（秒）
    retry_on_error=True,    # 错误时重试
    max_retries=3,          # 最大重试次数
    backoff_base=2.0,       # 指数退避基数
)
```

### RetryPolicy

```python
RetryPolicy(
    max_attempts=3,                      # 最大尝试次数
    strategy=RetryStrategy.EXPONENTIAL,  # 重试策略
    base_delay=1.0,                      # 基础延迟
    max_delay=60.0,                      # 最大延迟
    jitter=True                          # 启用抖动
)
```

## 运行示例

```bash
# 运行所有示例
cd F:\AgentTeams\langgraph-main\libs\langgraph
python -m langgraph.agent_team.examples

# 运行测试
pytest langgraph/agent_team/tests.py -v
```

## 常见模式

### 模式 1: 简单顺序执行

```python
Agent1 → Agent2 → Agent3
```

### 模式 2: 树状协作

```python
Coordinator
    ├─ Worker1
    ├─ Worker2
    └─ Worker3
```

### 模式 3: 深度嵌套

```python
Reviewer
    └─ Writer
        └─ Researcher
            └─ DataCollector
```

### 模式 4: 并行执行

```python
Coordinator
    ├─ Worker1 (并行)
    ├─ Worker2 (并行)
    └─ Worker3 (并行)
```

## 最佳实践

### 1. Agent 设计

- ✅ 保持 Agent 职责单一
- ✅ 使用清晰的动作协议
- ✅ 处理所有可能的状态
- ✅ 提供有意义的错误信息

### 2. 错误处理

- ✅ 使用 ErrorHandler 分类错误
- ✅ 配置合适的重试策略
- ✅ 使用断路器保护外部服务
- ✅ 记录详细的错误上下文

### 3. 性能优化

- ✅ 设置合理的并发限制
- ✅ 使用资源管理器控制内存
- ✅ 配置适当的超时时间
- ✅ 监控关键指标

### 4. 监控和调试

- ✅ 启用监控系统
- ✅ 记录任务树结构
- ✅ 使用健康检查
- ✅ 导出 Prometheus 指标

## 故障排查

### 问题 1: 任务超时

```python
# 增加超时时间
root_task = scheduler.create_root_task(
    agent_name="agent",
    instruction="task",
    timeout=600.0  # 10分钟
)
```

### 问题 2: 深度限制

```python
# 增加最大深度
root_task = scheduler.create_root_task(
    agent_name="agent",
    instruction="task",
    max_depth=100  # 允许更深的嵌套
)
```

### 问题 3: 内存不足

```python
# 配置资源管理器
resource_manager = ResourceManager(
    max_memory_mb=1000,  # 增加内存限制
    default_ttl=1800.0   # 减少 TTL
)
```

## 下一步

- 📖 阅读完整文档: `README.md`
- 🔍 查看示例代码: `examples.py`
- 🧪 运行测试: `tests.py`
- 📊 查看架构设计: `dynamic_agent_team_architecture_v2_enterprise.md`

## 获取帮助

- GitHub Issues: https://github.com/anthropics/langgraph/issues
- 文档: 查看 `README.md` 和架构文档
- 示例: 运行 `examples.py` 查看更多用例

---

**祝你使用愉快！🚀**
