# 动态协作型 Agent Team Runtime 架构设计文档

## 目录
1. [架构概述](#1-架构概述)
2. [核心设计理念](#2-核心设计理念)
3. [LangGraph 复用策略](#3-langgraph-复用策略)
4. [新增核心组件](#4-新增核心组件)
5. [详细实现设计](#5-详细实现设计)
6. [代码结构](#6-代码结构)
7. [执行流程](#7-执行流程)
8. [实现路线图](#8-实现路线图)

---

## 1. 架构概述

### 1.1 目标架构

我们要构建的是一个 **动态协作型 Agent Team Runtime**，而不是传统的线性流水线。

**传统 LangGraph 模式:**
```
Agent1 → Agent2 → Agent3
```

**我们的动态协作模式:**
```
Linear Task Pipeline
        │
        ▼
    Task 1
        │
    Agent A (轮询执行)
        │
        ├─ @Agent B (动态调用)
        │      │
        │      └─ @Agent C (嵌套调用)
        │             │
        │             └─ TASK_COMPLETED_MARKER
        │                    │
        │                    ▼
        │             返回 Agent B
        │                    │
        │                    └─ TASK_COMPLETED_MARKER
        │                           │
        │                           ▼
        │                    返回 Agent A
        │
        └─ TASK_COMPLETED_MARKER
               │
               ▼
          Task 1 完成
               │
               ▼
          Task 2 开始
```

### 1.2 核心特性

1. **线性任务管道**: Task1 → Task2 → Task3
2. **树状协作**: 每个 Task 内部 Agent 形成动态树
3. **轮询执行**: Agent 持续执行直到 TASK_COMPLETED_MARKER
4. **动态调用**: Agent 可以 @ 其他 Agent
5. **嵌套子任务**: @Agent 形成子任务树
6. **上下文传递**: 父子任务之间传递 context
7. **确认机制**: 父任务必须确认子任务结果

### 1.3 系统层次

```
┌─────────────────────────────────────────────┐
│         Master Scheduler                    │  ← 新增
│  (管理线性任务队列)                          │
└─────────────────────────────────────────────┘
                    │
┌─────────────────────────────────────────────┐
│      Linear Task Manager                    │  ← 新增
│  (Task1 → Task2 → Task3)                    │
└─────────────────────────────────────────────┘
                    │
┌─────────────────────────────────────────────┐
│    Task Collaboration Runtime               │  ← 新增
│  (Agent 动态协作层)                          │
└─────────────────────────────────────────────┘
                    │
┌─────────────────────────────────────────────┐
│         Agent Loop Executor                 │  ← 新增
│  (Agent 轮询执行)                            │
└─────────────────────────────────────────────┘
                    │
┌─────────────────────────────────────────────┐
│         LangGraph Core                      │  ← 复用
│  (State, Channels, Pregel, Checkpoint)      │
└─────────────────────────────────────────────┘
```

---

## 2. 核心设计理念

### 2.1 五大核心规则

#### 规则 1: Agent 必须轮询执行

**传统 LangGraph:**
```python
def node(state):
    return {"result": "done"}  # 执行一次
```

**我们的设计:**
```python
def agent_loop(agent, state):
    while True:
        response = agent.invoke(state)
        action = parse_action(response)

        if action.type == "COMPLETE":
            break
        elif action.type == "CALL_AGENT":
            spawn_subtask(action.target_agent)
        else:
            continue  # 继续轮询
```

#### 规则 2: Agent 可以 @ 其他 Agent

**输出协议:**
```
ACTION: @writer
INSTRUCTION: 修复第3段的语法错误
CONTEXT: {...}
```

**系统行为:**
1. 解析 @writer
2. 创建子任务
3. 调用 writer agent
4. 等待子任务完成
5. 返回结果给父 agent

#### 规则 3: 子任务完成要返回

**执行流程:**
```
Reviewer (父任务)
   │
   └─ @Writer (子任务)
          │
          └─ TASK_COMPLETED_MARKER
                │
                ▼
          返回 Reviewer (父任务继续)
```

#### 规则 4: 父任务必须确认

**Reviewer 收到 Writer 结果:**
```python
if reviewer.validate(writer_result):
    return TASK_COMPLETED_MARKER  # 通过
else:
    return @Writer("再改一次")  # 不通过，重新调用
```

#### 规则 5: @ 可以无限嵌套

**嵌套示例:**
```
Reviewer
   │
   └─ @Writer
          │
          └─ @Researcher
                 │
                 └─ @DataCollector
                        │
                        └─ TASK_COMPLETED_MARKER
                               │
                               ▼
                        返回 Researcher
                               │
                               └─ TASK_COMPLETED_MARKER
                                      │
                                      ▼
                               返回 Writer
                                      │
                                      └─ TASK_COMPLETED_MARKER
                                             │
                                             ▼
                                      返回 Reviewer
```

### 2.2 任务树结构

**TaskNode 数据结构:**
```python
@dataclass
class TaskNode:
    task_id: str
    agent_name: str
    agent: Callable
    parent: Optional['TaskNode']
    children: list['TaskNode']
    state: dict
    context: dict
    status: TaskStatus  # PENDING, RUNNING, COMPLETED, FAILED
    result: Optional[dict]
    created_at: datetime
    completed_at: Optional[datetime]
```

**任务树示例:**
```
TaskNode(id="task_1", agent="reviewer")
    │
    ├─ TaskNode(id="task_1.1", agent="writer", parent="task_1")
    │      │
    │      └─ TaskNode(id="task_1.1.1", agent="researcher", parent="task_1.1")
    │
    └─ TaskNode(id="task_1.2", agent="editor", parent="task_1")
```

---

## 3. LangGraph 复用策略

### 3.1 完全复用的组件

#### 3.1.1 State Management (状态管理)

**复用文件:** `libs/langgraph/langgraph/graph/state.py`

**复用原因:**
- TypedDict 状态定义
- Annotated 归约器
- 状态更新机制

**使用方式:**
```python
from typing import Annotated
from typing_extensions import TypedDict
import operator

class AgentState(TypedDict):
    messages: Annotated[list, operator.add]
    context: dict
    task_history: Annotated[list, operator.add]
    current_agent: str
    action: Optional[str]
```

#### 3.1.2 Channels (通道系统)

**复用文件:** `libs/langgraph/langgraph/channels/`

**复用组件:**
- `LastValue`: 存储当前 agent
- `BinaryOperatorAggregate`: 聚合消息历史
- `Topic`: 发布/订阅事件

**使用方式:**
```python
from langgraph.channels import LastValue, BinaryOperatorAggregate

channels = {
    "current_agent": LastValue(str),
    "messages": BinaryOperatorAggregate(list, operator.add),
    "events": Topic()
}
```

#### 3.1.3 Checkpoint (检查点系统)

**复用文件:** `libs/checkpoint/langgraph/checkpoint/`

**复用原因:**
- 任务状态持久化
- 失败恢复
- 时间旅行调试

**使用方式:**
```python
from langgraph.checkpoint.postgres import PostgresSaver

checkpointer = PostgresSaver.from_conn_string("postgresql://...")

# 保存任务树状态
checkpointer.put(
    config={"configurable": {"task_id": "task_1"}},
    checkpoint=task_tree_checkpoint,
    metadata={"agent": "reviewer", "depth": 2}
)
```

#### 3.1.4 Runtime Context (运行时上下文)

**复用文件:** `libs/langgraph/langgraph/runtime.py`

**复用原因:**
- Context 注入
- Store 访问
- StreamWriter

**使用方式:**
```python
from langgraph.runtime import Runtime

def agent_node(state: AgentState, runtime: Runtime[TaskContext]):
    # 访问任务上下文
    task_id = runtime.context.task_id
    parent_task = runtime.context.parent_task

    # 访问共享存储
    if runtime.store:
        history = runtime.store.get(("tasks",), task_id)

    # 写入事件流
    runtime.stream_writer({"event": "agent_thinking", "agent": "writer"})
```

#### 3.1.5 Pregel Execution Engine (部分复用)

**复用文件:** `libs/langgraph/langgraph/pregel/main.py`

**复用部分:**
- `invoke()` 方法
- `stream()` 方法
- 异步执行

**不复用部分:**
- 单次执行逻辑 (我们需要轮询)
- 固定图结构 (我们需要动态树)

### 3.2 需要扩展的组件

#### 3.2.1 Graph Builder (需要扩展)

**原始:** `StateGraph`
**扩展:** `DynamicCollaborationGraph`

**扩展点:**
```python
class DynamicCollaborationGraph(StateGraph):
    def __init__(self, state_schema, context_schema):
        super().__init__(state_schema, context_schema)
        self.agent_registry = {}  # 新增: Agent 注册表
        self.action_parser = None  # 新增: 动作解析器
        self.task_scheduler = None  # 新增: 任务调度器

    def register_agent(self, name: str, agent: Callable):
        """新增: 注册可被 @ 调用的 Agent"""
        self.agent_registry[name] = agent

    def set_action_parser(self, parser: ActionParser):
        """新增: 设置动作解析器"""
        self.action_parser = parser
```

#### 3.2.2 Node Execution (需要完全重写)

**原始:** 单次执行
**新设计:** 轮询执行

**对比:**
```python
# 原始 LangGraph
def node(state):
    return {"result": "done"}  # 执行一次

# 我们的设计
def agent_loop_node(state, runtime):
    task_node = runtime.context.current_task

    while True:
        # 执行 agent
        response = task_node.agent.invoke(state)

        # 解析动作
        action = parse_action(response)

        if action.type == ActionType.COMPLETE:
            return {"status": "completed", "result": action.result}

        elif action.type == ActionType.CALL_AGENT:
            # 创建子任务
            child_task = create_subtask(
                parent=task_node,
                agent_name=action.target_agent,
                instruction=action.instruction
            )

            # 执行子任务
            child_result = execute_task_tree(child_task)

            # 更新状态
            state = {
                **state,
                "messages": state["messages"] + [child_result],
                "context": {**state["context"], **child_result.get("context", {})}
            }

        elif action.type == ActionType.CONTINUE:
            # 继续轮询
            continue

        else:
            raise ValueError(f"Unknown action type: {action.type}")
```

---

## 4. 新增核心组件

### 4.1 Agent Output Protocol (输出协议)

**文件:** `libs/agent_team/protocol.py`

**设计:**
```python
from enum import Enum
from dataclasses import dataclass
from typing import Optional, Any

class ActionType(Enum):
    """Agent 动作类型"""
    COMPLETE = "COMPLETE"  # 任务完成
    CALL_AGENT = "CALL_AGENT"  # 调用其他 Agent
    CONTINUE = "CONTINUE"  # 继续执行
    FAIL = "FAIL"  # 任务失败

@dataclass
class AgentAction:
    """Agent 动作"""
    type: ActionType
    target_agent: Optional[str] = None  # @agent_name
    instruction: Optional[str] = None  # 给子 Agent 的指令
    context: dict = None  # 传递给子 Agent 的上下文
    result: Any = None  # 任务结果
    reason: Optional[str] = None  # 失败原因

class OutputProtocol:
    """统一输出协议"""

    COMPLETE_MARKER = "TASK_COMPLETED_MARKER"
    CALL_MARKER = "@"

    @staticmethod
    def format_complete(result: Any) -> str:
        """格式化完成输出"""
        return f"""
ACTION: {OutputProtocol.COMPLETE_MARKER}
RESULT: {result}
"""

    @staticmethod
    def format_call_agent(agent_name: str, instruction: str, context: dict = None) -> str:
        """格式化调用 Agent 输出"""
        return f"""
ACTION: {OutputProtocol.CALL_MARKER}{agent_name}
INSTRUCTION: {instruction}
CONTEXT: {context or {}}
"""

    @staticmethod
    def format_continue(thought: str) -> str:
        """格式化继续执行输出"""
        return f"""
ACTION: CONTINUE
THOUGHT: {thought}
"""
```

### 4.2 Action Parser (动作解析器)

**文件:** `libs/agent_team/parser.py`

**设计:**
```python
import re
from typing import Optional
from .protocol import AgentAction, ActionType, OutputProtocol

class ActionParser:
    """解析 Agent 输出为结构化动作"""

    def __init__(self):
        self.complete_pattern = re.compile(
            r"ACTION:\s*" + re.escape(OutputProtocol.COMPLETE_MARKER),
            re.IGNORECASE
        )
        self.call_pattern = re.compile(
            r"ACTION:\s*@(\w+)\s*\n\s*INSTRUCTION:\s*(.+?)(?:\n|$)",
            re.IGNORECASE | re.DOTALL
        )
        self.continue_pattern = re.compile(
            r"ACTION:\s*CONTINUE",
            re.IGNORECASE
        )

    def parse(self, output: str) -> AgentAction:
        """解析 Agent 输出"""

        # 检查是否完成
        if self.complete_pattern.search(output):
            result = self._extract_result(output)
            return AgentAction(
                type=ActionType.COMPLETE,
                result=result
            )

        # 检查是否调用其他 Agent
        call_match = self.call_pattern.search(output)
        if call_match:
            agent_name = call_match.group(1)
            instruction = call_match.group(2).strip()
            context = self._extract_context(output)
            return AgentAction(
                type=ActionType.CALL_AGENT,
                target_agent=agent_name,
                instruction=instruction,
                context=context
            )

        # 检查是否继续
        if self.continue_pattern.search(output):
            return AgentAction(type=ActionType.CONTINUE)

        # 默认继续
        return AgentAction(type=ActionType.CONTINUE)

    def _extract_result(self, output: str) -> Optional[str]:
        """提取结果"""
        match = re.search(r"RESULT:\s*(.+?)(?:\n|$)", output, re.DOTALL)
        return match.group(1).strip() if match else None

    def _extract_context(self, output: str) -> dict:
        """提取上下文"""
        match = re.search(r"CONTEXT:\s*(\{.+?\})", output, re.DOTALL)
        if match:
            try:
                import json
                return json.loads(match.group(1))
            except:
                return {}
        return {}
```

### 4.3 Agent Loop Executor (Agent 轮询执行器)

**文件:** `libs/agent_team/executor.py`

**设计:**
```python
from typing import Callable, Optional
from dataclasses import dataclass
from .protocol import AgentAction, ActionType
from .parser import ActionParser

@dataclass
class ExecutionConfig:
    """执行配置"""
    max_iterations: int = 50
    timeout: float = 300.0
    enable_logging: bool = True
    checkpoint_interval: int = 5

class AgentLoopExecutor:
    """Agent 轮询执行器"""

    def __init__(
        self,
        agent: Callable,
        parser: ActionParser,
        config: ExecutionConfig = None
    ):
        self.agent = agent
        self.parser = parser
        self.config = config or ExecutionConfig()
        self.iteration_count = 0

    def execute(
        self,
        state: dict,
        context: dict = None,
        on_action: Callable[[AgentAction], None] = None
    ) -> dict:
        """执行 Agent 轮询循环"""

        self.iteration_count = 0
        context = context or {}

        while self.iteration_count < self.config.max_iterations:
            self.iteration_count += 1

            # 执行 Agent
            output = self.agent.invoke({
                **state,
                "context": context,
                "iteration": self.iteration_count
            })

            # 解析动作
            action = self.parser.parse(output)

            # 回调
            if on_action:
                on_action(action)

            # 处理动作
            if action.type == ActionType.COMPLETE:
                return {
                    "status": "completed",
                    "result": action.result,
                    "iterations": self.iteration_count
                }

            elif action.type == ActionType.CALL_AGENT:
                return {
                    "status": "call_agent",
                    "action": action,
                    "iterations": self.iteration_count
                }

            elif action.type == ActionType.FAIL:
                return {
                    "status": "failed",
                    "reason": action.reason,
                    "iterations": self.iteration_count
                }

        return {
            "status": "timeout",
            "iterations": self.iteration_count
        }
```

### 4.4 Task Tree Scheduler (任务树调度器)

**文件:** `libs/agent_team/scheduler.py`

**设计:**
```python
from typing import Optional, Callable, Dict
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import uuid

class TaskStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"

@dataclass
class TaskNode:
    """任务节点"""
    task_id: str
    agent_name: str
    agent: Callable
    instruction: str
    parent: Optional['TaskNode'] = None
    children: list['TaskNode'] = field(default_factory=list)
    state: dict = field(default_factory=dict)
    context: dict = field(default_factory=dict)
    status: TaskStatus = TaskStatus.PENDING
    result: Optional[dict] = None
    created_at: datetime = field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None
    iteration_count: int = 0

    @property
    def depth(self) -> int:
        """任务深度"""
        depth = 0
        node = self.parent
        while node:
            depth += 1
            node = node.parent
        return depth

class TaskTreeScheduler:
    """任务树调度器"""

    def __init__(
        self,
        agent_registry: Dict[str, Callable],
        parser: ActionParser,
        executor_config: ExecutionConfig = None
    ):
        self.agent_registry = agent_registry
        self.parser = parser
        self.executor_config = executor_config or ExecutionConfig()
        self.task_tree: Optional[TaskNode] = None

    def create_root_task(
        self,
        agent_name: str,
        instruction: str,
        initial_state: dict = None
    ) -> TaskNode:
        """创建根任务"""
        agent = self.agent_registry.get(agent_name)
        if not agent:
            raise ValueError(f"Agent '{agent_name}' not found")

        task = TaskNode(
            task_id=str(uuid.uuid4()),
            agent_name=agent_name,
            agent=agent,
            instruction=instruction,
            state=initial_state or {}
        )

        self.task_tree = task
        return task

    def spawn_subtask(
        self,
        parent: TaskNode,
        agent_name: str,
        instruction: str,
        context: dict = None
    ) -> TaskNode:
        """创建子任务"""
        agent = self.agent_registry.get(agent_name)
        if not agent:
            raise ValueError(f"Agent '{agent_name}' not found")

        child = TaskNode(
            task_id=f"{parent.task_id}.{len(parent.children) + 1}",
            agent_name=agent_name,
            agent=agent,
            instruction=instruction,
            parent=parent,
            state=parent.state.copy(),
            context=context or {}
        )

        parent.children.append(child)
        return child

    def execute_task(self, task: TaskNode) -> dict:
        """执行单个任务（递归处理子任务）"""
        task.status = TaskStatus.RUNNING

        executor = AgentLoopExecutor(
            agent=task.agent,
            parser=self.parser,
            config=self.executor_config
        )

        while True:
            result = executor.execute(
                state=task.state,
                context=task.context
            )

            task.iteration_count = result["iterations"]

            if result["status"] == "completed":
                task.status = TaskStatus.COMPLETED
                task.result = result
                task.completed_at = datetime.now()
                return result

            elif result["status"] == "call_agent":
                action = result["action"]
                child = self.spawn_subtask(
                    parent=task,
                    agent_name=action.target_agent,
                    instruction=action.instruction,
                    context=action.context
                )

                # 递归执行子任务
                child_result = self.execute_task(child)

                # 更新父任务状态
                task.state = {
                    **task.state,
                    "subtask_results": task.state.get("subtask_results", []) + [child_result]
                }

            else:
                task.status = TaskStatus.FAILED
                task.result = result
                task.completed_at = datetime.now()
                return result
```

### 4.5 Context Memory Manager (上下文内存管理器)

**文件:** `libs/agent_team/memory.py`

**设计:**
```python
from typing import Dict, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime

@dataclass
class ContextEntry:
    """上下文条目"""
    key: str
    value: Any
    source: str
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: dict = field(default_factory=dict)

class ContextMemoryManager:
    """上下文内存管理器"""

    def __init__(self):
        self.global_context: Dict[str, ContextEntry] = {}
        self.task_contexts: Dict[str, Dict[str, ContextEntry]] = {}

    def set_global(self, key: str, value: Any, source: str):
        """设置全局上下文"""
        self.global_context[key] = ContextEntry(
            key=key,
            value=value,
            source=source
        )

    def get_full_context(self, task_id: str) -> dict:
        """获取完整上下文（全局 + 任务）"""
        context = {k: v.value for k, v in self.global_context.items()}
        task_ctx = self.task_contexts.get(task_id, {})
        context.update({k: v.value for k, v in task_ctx.items()})
        return context

    def inherit_context(self, parent_task_id: str, child_task_id: str):
        """子任务继承父任务上下文"""
        if parent_task_id in self.task_contexts:
            self.task_contexts[child_task_id] = self.task_contexts[parent_task_id].copy()
```

### 4.6 Linear Task Manager (线性任务管理器)

**文件:** `libs/agent_team/task_manager.py`

**设计:**
```python
from typing import List, Optional
from dataclasses import dataclass

@dataclass
class LinearTask:
    """线性任务"""
    task_id: str
    name: str
    entry_agent: str
    initial_state: dict
    dependencies: List[str] = None
    status: str = "pending"
    result: Optional[dict] = None

class LinearTaskManager:
    """线性任务管理器"""

    def __init__(self, task_scheduler: TaskTreeScheduler):
        self.task_scheduler = task_scheduler
        self.task_queue: List[LinearTask] = []
        self.completed_tasks: List[LinearTask] = []

    def add_task(self, task: LinearTask):
        """添加任务到队列"""
        self.task_queue.append(task)

    def execute_all(self) -> List[dict]:
        """执行所有任务"""
        results = []

        while self.task_queue:
            task = self.task_queue.pop(0)
            result = self.execute_task(task)
            results.append(result)
            self.completed_tasks.append(task)

        return results

    def execute_task(self, task: LinearTask) -> dict:
        """执行单个线性任务"""
        task.status = "running"

        root_task = self.task_scheduler.create_root_task(
            agent_name=task.entry_agent,
            instruction=task.name,
            initial_state=task.initial_state
        )

        result = self.task_scheduler.execute_task(root_task)

        task.status = "completed" if result["status"] == "completed" else "failed"
        task.result = result

        return result
```

---

## 5. 详细实现设计

### 5.1 完整系统架构图

```
┌──────────────────────────────────────────────────────────┐
│                   Master Scheduler                       │
│  - 管理整个系统生命周期                                    │
│  - 协调 LinearTaskManager 和 TaskTreeScheduler           │
└──────────────────────────────────────────────────────────┘
                            │
                            ▼
┌──────────────────────────────────────────────────────────┐
│              Linear Task Manager                         │
│  - Task Queue: [Task1, Task2, Task3]                    │
│  - 顺序执行任务                                           │
│  - 依赖管理                                               │
└──────────────────────────────────────────────────────────┘
                            │
                            ▼
┌──────────────────────────────────────────────────────────┐
│            Task Tree Scheduler                           │
│  - 管理任务树                                             │
│  - 动态创建子任务                                         │
│  - 递归执行                                               │
└──────────────────────────────────────────────────────────┘
                            │
                ┌───────────┴───────────┐
                ▼                       ▼
┌─────────────────────────┐   ┌─────────────────────────┐
│  Agent Loop Executor    │   │ Context Memory Manager  │
│  - 轮询执行 Agent       │   │  - 全局上下文           │
│  - 解析动作             │   │  - 任务上下文           │
│  - 处理子任务调用       │   │  - 上下文继承           │
└─────────────────────────┘   └─────────────────────────┘
                │
                ▼
┌──────────────────────────────────────────────────────────┐
│                  Action Parser                           │
│  - 解析 TASK_COMPLETED_MARKER                           │
│  - 解析 @agent_name                                      │
│  - 解析 CONTINUE                                         │
└──────────────────────────────────────────────────────────┘
                │
                ▼
┌──────────────────────────────────────────────────────────┐
│              LangGraph Core (复用)                       │
│  - State Management                                      │
│  - Channels                                              │
│  - Checkpoint                                            │
│  - Runtime Context                                       │
└──────────────────────────────────────────────────────────┘
```

### 5.2 执行流程详解

#### 阶段 1: 系统初始化

```python
# 1. 创建 Agent 注册表
agent_registry = {
    "writer": WriterAgent(),
    "reviewer": ReviewerAgent(),
    "researcher": ResearcherAgent()
}

# 2. 创建解析器
parser = ActionParser()

# 3. 创建任务调度器
task_scheduler = TaskTreeScheduler(
    agent_registry=agent_registry,
    parser=parser,
    executor_config=ExecutionConfig(max_iterations=50)
)

# 4. 创建线性任务管理器
task_manager = LinearTaskManager(task_scheduler)

# 5. 添加任务
task_manager.add_task(LinearTask(
    task_id="task_1",
    name="写一篇文章",
    entry_agent="writer",
    initial_state={"topic": "AI"}
))
```

#### 阶段 2: 任务执行

```python
# 执行所有任务
results = task_manager.execute_all()
```

**内部流程:**

```
LinearTaskManager.execute_all()
    │
    └─> LinearTaskManager.execute_task(task_1)
            │
            └─> TaskTreeScheduler.create_root_task("writer")
                    │
                    └─> TaskTreeScheduler.execute_task(root_task)
                            │
                            └─> AgentLoopExecutor.execute()
                                    │
                                    ├─> Iteration 1: writer.invoke()
                                    │       │
                                    │       └─> Output: "@reviewer 检查文章"
                                    │               │
                                    │               └─> ActionParser.parse()
                                    │                       │
                                    │                       └─> AgentAction(CALL_AGENT, "reviewer")
                                    │
                                    ├─> spawn_subtask("reviewer")
                                    │       │
                                    │       └─> TaskTreeScheduler.execute_task(child_task)
                                    │               │
                                    │               └─> AgentLoopExecutor.execute()
                                    │                       │
                                    │                       ├─> Iteration 1: reviewer.invoke()
                                    │                       │       │
                                    │                       │       └─> Output: "@writer 修复第3段"
                                    │                       │               │
                                    │                       │               └─> spawn_subtask("writer")
                                    │                       │                       │
                                    │                       │                       └─> execute_task()
                                    │                       │                               │
                                    │                       │                               └─> Output: "TASK_COMPLETED_MARKER"
                                    │                       │                                       │
                                    │                       │                                       └─> return to reviewer
                                    │                       │
                                    │                       └─> Iteration 2: reviewer.invoke()
                                    │                               │
                                    │                               └─> Output: "TASK_COMPLETED_MARKER"
                                    │                                       │
                                    │                                       └─> return to writer
                                    │
                                    └─> Iteration 2: writer.invoke()
                                            │
                                            └─> Output: "TASK_COMPLETED_MARKER"
                                                    │
                                                    └─> Task 1 完成
```

### 5.3 状态传递机制

**父任务 → 子任务:**
```python
child.state = parent.state.copy()  # 继承父任务状态
child.context = action.context  # 传递特定上下文
```

**子任务 → 父任务:**
```python
parent.state = {
    **parent.state,
    "subtask_results": parent.state.get("subtask_results", []) + [child_result]
}
```

### 5.4 LangGraph 集成点

#### 集成点 1: State Management

**复用 LangGraph 的状态定义:**
```python
from typing import Annotated
from typing_extensions import TypedDict
import operator

class AgentTeamState(TypedDict):
    # 使用 LangGraph 的 Annotated 归约器
    messages: Annotated[list, operator.add]
    task_history: Annotated[list, operator.add]

    # 我们的扩展
    current_task_id: str
    current_agent: str
    action: Optional[str]
    subtask_results: Annotated[list, operator.add]
```

#### 集成点 2: Checkpoint

**使用 LangGraph 的检查点系统:**
```python
from langgraph.checkpoint.postgres import PostgresSaver

checkpointer = PostgresSaver.from_conn_string("postgresql://...")

# 在任务执行前保存检查点
def execute_with_checkpoint(task: TaskNode):
    config = {"configurable": {"task_id": task.task_id}}

    # 保存任务状态
    checkpoint = create_task_checkpoint(task)
    checkpointer.put(config, checkpoint, metadata={
        "agent": task.agent_name,
        "depth": task.depth,
        "status": task.status.value
    })

    # 执行任务
    result = execute_task(task)

    # 保存结果
    checkpoint = create_task_checkpoint(task)
    checkpointer.put(config, checkpoint, metadata={
        "status": "completed",
        "result": result
    })

    return result
```

#### 集成点 3: Runtime Context

**使用 LangGraph 的 Runtime:**
```python
from langgraph.runtime import Runtime

class TaskContext:
    task_id: str
    parent_task_id: Optional[str]
    depth: int
    agent_name: str

def agent_with_runtime(state: AgentTeamState, runtime: Runtime[TaskContext]):
    # 访问任务上下文
    task_id = runtime.context.task_id

    # 访问存储
    if runtime.store:
        history = runtime.store.get(("tasks",), task_id)

    # 写入事件流
    runtime.stream_writer({
        "event": "agent_action",
        "agent": runtime.context.agent_name,
        "iteration": state.get("iteration", 0)
    })

    return {"result": "done"}
```

#### 集成点 4: Channels

**使用 LangGraph 的通道系统:**
```python
from langgraph.channels import LastValue, BinaryOperatorAggregate, Topic

# 定义通道
channels = {
    "current_agent": LastValue(str),
    "messages": BinaryOperatorAggregate(list, operator.add),
    "events": Topic(),
    "task_stack": BinaryOperatorAggregate(list, operator.add)
}
```

---

## 6. 代码结构

### 6.1 目录结构

```
F:\AgentTeams\
├── libs/
│   ├── langgraph/              # 原始 LangGraph (复用)
│   │   ├── langgraph/
│   │   │   ├── graph/
│   │   │   │   ├── state.py
│   │   │   │   └── message.py
│   │   │   ├── pregel/
│   │   │   │   ├── main.py
│   │   │   │   └── _loop.py
│   │   │   ├── channels/
│   │   │   ├── checkpoint/
│   │   │   └── runtime.py
│   │   └── ...
│   │
│   └── agent_team/             # 新增模块
│       ├── __init__.py
│       ├── protocol.py         # 输出协议
│       ├── parser.py           # 动作解析器
│       ├── executor.py         # Agent 轮询执行器
│       ├── scheduler.py        # 任务树调度器
│       ├── memory.py           # 上下文内存管理器
│       ├── task_manager.py     # 线性任务管理器
│       ├── graph.py            # DynamicCollaborationGraph
│       └── runtime.py          # 扩展的运行时
│
├── examples/
│   ├── simple_collaboration.py
│   ├── nested_tasks.py
│   └── multi_task_pipeline.py
│
├── tests/
│   ├── test_parser.py
│   ├── test_executor.py
│   ├── test_scheduler.py
│   └── test_integration.py
│
└── docs/
    ├── langgraph_summary.md
    └── dynamic_agent_team_architecture.md
```

### 6.2 核心文件详解

#### `libs/agent_team/__init__.py`

```python
"""
Dynamic Collaborative Agent Team Runtime

基于 LangGraph 构建的动态协作型 Agent 团队运行时。
"""

from .protocol import ActionType, AgentAction, OutputProtocol
from .parser import ActionParser
from .executor import AgentLoopExecutor, ExecutionConfig
from .scheduler import TaskNode, TaskStatus, TaskTreeScheduler
from .memory import ContextMemoryManager, ContextEntry
from .task_manager import LinearTask, LinearTaskManager
from .graph import DynamicCollaborationGraph

__all__ = [
    "ActionType",
    "AgentAction",
    "OutputProtocol",
    "ActionParser",
    "AgentLoopExecutor",
    "ExecutionConfig",
    "TaskNode",
    "TaskStatus",
    "TaskTreeScheduler",
    "ContextMemoryManager",
    "ContextEntry",
    "LinearTask",
    "LinearTaskManager",
    "DynamicCollaborationGraph",
]

__version__ = "0.1.0"
```

#### `libs/agent_team/graph.py`

```python
"""
DynamicCollaborationGraph - 扩展 LangGraph 的 StateGraph
"""

from typing import Callable, Dict, Optional
from langgraph.graph import StateGraph
from .parser import ActionParser
from .scheduler import TaskTreeScheduler
from .executor import ExecutionConfig

class DynamicCollaborationGraph(StateGraph):
    """动态协作图 - 扩展 StateGraph"""

    def __init__(self, state_schema, context_schema=None):
        super().__init__(state_schema, context_schema)
        self.agent_registry: Dict[str, Callable] = {}
        self.action_parser: Optional[ActionParser] = None
        self.task_scheduler: Optional[TaskTreeScheduler] = None
        self.executor_config: ExecutionConfig = ExecutionConfig()

    def register_agent(self, name: str, agent: Callable):
        """注册可被 @ 调用的 Agent"""
        self.agent_registry[name] = agent
        return self

    def set_action_parser(self, parser: ActionParser):
        """设置动作解析器"""
        self.action_parser = parser
        return self

    def set_executor_config(self, config: ExecutionConfig):
        """设置执行配置"""
        self.executor_config = config
        return self

    def compile_dynamic(self, **kwargs):
        """编译为动态协作图"""
        # 创建任务调度器
        if not self.action_parser:
            self.action_parser = ActionParser()

        self.task_scheduler = TaskTreeScheduler(
            agent_registry=self.agent_registry,
            parser=self.action_parser,
            executor_config=self.executor_config
        )

        # 调用父类 compile
        compiled = super().compile(**kwargs)

        # 注入调度器
        compiled.task_scheduler = self.task_scheduler

        return compiled
```

---

## 7. 执行流程

### 7.1 完整示例

```python
from agent_team import (
    DynamicCollaborationGraph,
    ActionParser,
    ExecutionConfig,
    LinearTaskManager,
    LinearTask
)
from typing_extensions import TypedDict
from typing import Annotated
import operator

# 1. 定义状态
class ArticleState(TypedDict):
    topic: str
    content: str
    messages: Annotated[list, operator.add]
    subtask_results: Annotated[list, operator.add]

# 2. 定义 Agents
class WriterAgent:
    def invoke(self, state):
        iteration = state.get("iteration", 0)

        if iteration == 0:
            return """
ACTION: @reviewer
INSTRUCTION: 请检查这篇文章的质量
CONTEXT: {"draft": "这是初稿..."}
"""
        elif "subtask_results" in state and state["subtask_results"]:
            # 收到 reviewer 的反馈
            return """
ACTION: TASK_COMPLETED_MARKER
RESULT: 文章已完成
"""
        else:
            return """
ACTION: CONTINUE
THOUGHT: 继续写作...
"""

class ReviewerAgent:
    def invoke(self, state):
        iteration = state.get("iteration", 0)

        if iteration == 0:
            return """
ACTION: @writer
INSTRUCTION: 修复第3段的语法错误
CONTEXT: {"issues": ["语法错误"]}
"""
        elif "subtask_results" in state and state["subtask_results"]:
            # 收到 writer 的修复
            return """
ACTION: TASK_COMPLETED_MARKER
RESULT: 审核通过
"""
        else:
            return """
ACTION: CONTINUE
THOUGHT: 继续审核...
"""

# 3. 创建图
graph = DynamicCollaborationGraph(ArticleState)

# 4. 注册 Agents
graph.register_agent("writer", WriterAgent())
graph.register_agent("reviewer", ReviewerAgent())

# 5. 设置配置
graph.set_executor_config(ExecutionConfig(
    max_iterations=50,
    timeout=300.0
))

# 6. 编译
compiled_graph = graph.compile_dynamic(
    checkpointer=checkpointer  # 可选
)

# 7. 创建任务管理器
task_manager = LinearTaskManager(compiled_graph.task_scheduler)

# 8. 添加任务
task_manager.add_task(LinearTask(
    task_id="task_1",
    name="写一篇关于 AI 的文章",
    entry_agent="writer",
    initial_state={"topic": "AI", "content": "", "messages": [], "subtask_results": []}
))

# 9. 执行
results = task_manager.execute_all()

# 10. 查看结果
print(results[0])
```

### 7.2 执行时序图

```
时间轴 →

T0: LinearTaskManager.execute_all()
    │
T1: └─> execute_task(task_1)
         │
T2:      └─> TaskTreeScheduler.create_root_task("writer")
              │
T3:           └─> TaskTreeScheduler.execute_task(root)
                   │
T4:                └─> AgentLoopExecutor.execute()
                        │
T5:                     ├─> writer.invoke() [Iteration 1]
                        │    └─> "@reviewer 检查文章"
                        │
T6:                     ├─> spawn_subtask("reviewer")
                        │    │
T7:                     │    └─> execute_task(child)
                        │         │
T8:                     │         └─> reviewer.invoke() [Iteration 1]
                        │              └─> "@writer 修复第3段"
                        │
T9:                     │              └─> spawn_subtask("writer")
                        │                   │
T10:                    │                   └─> writer.invoke() [Iteration 1]
                        │                        └─> "TASK_COMPLETED_MARKER"
                        │                             │
T11:                    │                             └─> return to reviewer
                        │
T12:                    │         └─> reviewer.invoke() [Iteration 2]
                        │              └─> "TASK_COMPLETED_MARKER"
                        │                   │
T13:                    │                   └─> return to writer
                        │
T14:                    └─> writer.invoke() [Iteration 2]
                             └─> "TASK_COMPLETED_MARKER"
                                  │
T15:                              └─> Task 1 完成
```

---

## 8. 实现路线图

### 8.1 第一阶段: 核心组件 (2-3 天)

**目标:** 实现基础的轮询执行和动作解析

**任务:**
1. ✅ 实现 `OutputProtocol` (1 小时)
2. ✅ 实现 `ActionParser` (2 小时)
3. ✅ 实现 `AgentLoopExecutor` (4 小时)
4. ✅ 编写单元测试 (2 小时)

**验证:**
```python
# 测试 Agent 轮询执行
executor = AgentLoopExecutor(agent, parser)
result = executor.execute(state)
assert result["status"] == "completed"
```

### 8.2 第二阶段: 任务树调度 (2-3 天)

**目标:** 实现动态任务树和子任务调用

**任务:**
1. ✅ 实现 `TaskNode` 数据结构 (1 小时)
2. ✅ 实现 `TaskTreeScheduler` (6 小时)
3. ✅ 实现子任务创建和执行 (4 小时)
4. ✅ 编写集成测试 (3 小时)

**验证:**
```python
# 测试任务树执行
scheduler = TaskTreeScheduler(agent_registry, parser)
root = scheduler.create_root_task("writer", "写文章")
result = scheduler.execute_task(root)
assert len(root.children) > 0  # 有子任务
```

### 8.3 第三阶段: 上下文管理 (1-2 天)

**目标:** 实现上下文传递和内存管理

**任务:**
1. ✅ 实现 `ContextMemoryManager` (3 小时)
2. ✅ 集成到 TaskTreeScheduler (2 小时)
3. ✅ 实现上下文继承 (2 小时)
4. ✅ 编写测试 (2 小时)

**验证:**
```python
# 测试上下文传递
memory = ContextMemoryManager()
memory.set_global("user_id", "123", "system")
context = memory.get_full_context("task_1")
assert context["user_id"] == "123"
```

### 8.4 第四阶段: 线性任务管理 (1 天)

**目标:** 实现任务队列和依赖管理

**任务:**
1. ✅ 实现 `LinearTask` (1 小时)
2. ✅ 实现 `LinearTaskManager` (3 小时)
3. ✅ 实现依赖检查 (2 小时)
4. ✅ 编写测试 (2 小时)

**验证:**
```python
# 测试线性任务执行
manager = LinearTaskManager(scheduler)
manager.add_task(task1)
manager.add_task(task2)
results = manager.execute_all()
assert len(results) == 2
```

### 8.5 第五阶段: LangGraph 集成 (2-3 天)

**目标:** 与 LangGraph 深度集成

**任务:**
1. ✅ 实现 `DynamicCollaborationGraph` (4 小时)
2. ✅ 集成 Checkpoint 系统 (3 小时)
3. ✅ 集成 Runtime Context (3 小时)
4. ✅ 集成 Channels (2 小时)
5. ✅ 编写集成测试 (4 小时)

**验证:**
```python
# 测试完整集成
graph = DynamicCollaborationGraph(State)
graph.register_agent("writer", WriterAgent())
compiled = graph.compile_dynamic(checkpointer=checkpointer)
result = compiled.invoke({"topic": "AI"})
```

### 8.6 第六阶段: 优化和文档 (2-3 天)

**目标:** 性能优化和完善文档

**任务:**
1. ✅ 性能分析和优化 (4 小时)
2. ✅ 错误处理增强 (3 小时)
3. ✅ 日志系统 (2 小时)
4. ✅ API 文档 (4 小时)
5. ✅ 示例代码 (3 小时)

### 8.7 总计

**开发时间:** 10-14 天
**代码量:** 约 1500-2000 行
**测试代码:** 约 800-1000 行

---

## 9. 关键优化点

### 9.1 性能优化

#### 优化 1: 并行执行独立子任务

```python
# 当多个子任务独立时，并行执行
async def execute_parallel_subtasks(self, parent: TaskNode, actions: list[AgentAction]):
    tasks = [
        self.execute_task(self.spawn_subtask(parent, action.target_agent, action.instruction))
        for action in actions
    ]
    results = await asyncio.gather(*tasks)
    return results
```

#### 优化 2: 缓存 Agent 输出

```python
from functools import lru_cache

@lru_cache(maxsize=1000)
def cached_agent_invoke(agent_name: str, state_hash: str):
    return agent.invoke(state)
```

#### 优化 3: 增量检查点

```python
# 只保存变化的部分
def incremental_checkpoint(task: TaskNode, previous_checkpoint):
    diff = compute_diff(task.state, previous_checkpoint.state)
    return create_checkpoint(diff)
```

### 9.2 可靠性优化

#### 优化 1: 超时保护

```python
import asyncio

async def execute_with_timeout(task: TaskNode, timeout: float):
    try:
        return await asyncio.wait_for(
            self.execute_task(task),
            timeout=timeout
        )
    except asyncio.TimeoutError:
        return {"status": "timeout", "task_id": task.task_id}
```

#### 优化 2: 重试机制

```python
def execute_with_retry(task: TaskNode, max_retries: int = 3):
    for attempt in range(max_retries):
        try:
            return self.execute_task(task)
        except Exception as e:
            if attempt == max_retries - 1:
                raise
            time.sleep(2 ** attempt)  # 指数退避
```

#### 优化 3: 死锁检测

```python
def detect_circular_dependency(task: TaskNode, visited: set):
    if task.task_id in visited:
        raise CircularDependencyError(f"Circular dependency detected: {task.task_id}")

    visited.add(task.task_id)
    for child in task.children:
        detect_circular_dependency(child, visited)
```

### 9.3 可观测性优化

#### 优化 1: 结构化日志

```python
import structlog

logger = structlog.get_logger()

def execute_task(self, task: TaskNode):
    logger.info("task_started",
                task_id=task.task_id,
                agent=task.agent_name,
                depth=task.depth)

    result = self._execute(task)

    logger.info("task_completed",
                task_id=task.task_id,
                status=result["status"],
                iterations=result["iterations"])

    return result
```

#### 优化 2: 指标收集

```python
from prometheus_client import Counter, Histogram

task_counter = Counter('agent_tasks_total', 'Total tasks', ['agent', 'status'])
task_duration = Histogram('agent_task_duration_seconds', 'Task duration', ['agent'])

def execute_task(self, task: TaskNode):
    start_time = time.time()

    result = self._execute(task)

    duration = time.time() - start_time
    task_counter.labels(agent=task.agent_name, status=result["status"]).inc()
    task_duration.labels(agent=task.agent_name).observe(duration)

    return result
```

#### 优化 3: 分布式追踪

```python
from opentelemetry import trace

tracer = trace.get_tracer(__name__)

def execute_task(self, task: TaskNode):
    with tracer.start_as_current_span("execute_task") as span:
        span.set_attribute("task.id", task.task_id)
        span.set_attribute("task.agent", task.agent_name)
        span.set_attribute("task.depth", task.depth)

        result = self._execute(task)

        span.set_attribute("task.status", result["status"])
        span.set_attribute("task.iterations", result["iterations"])

        return result
```

---

## 10. 总结

### 10.1 架构优势

1. **复用 LangGraph 核心**: 状态管理、检查点、通道系统
2. **动态协作**: Agent 可以动态调用其他 Agent
3. **轮询执行**: Agent 持续执行直到完成
4. **任务树**: 自然支持嵌套和递归
5. **上下文传递**: 父子任务之间无缝传递上下文
6. **线性任务**: 支持任务队列和依赖管理

### 10.2 与 LangGraph 的关系

**复用的部分 (70%):**
- State Management
- Channels
- Checkpoint
- Runtime Context
- Pregel 执行引擎（部分）

**新增的部分 (30%):**
- Agent Output Protocol
- Action Parser
- Agent Loop Executor
- Task Tree Scheduler
- Context Memory Manager
- Linear Task Manager

### 10.3 开发工作量

**总代码量:** 约 1500-2000 行
**开发时间:** 10-14 天
**核心复杂度:** Task Tree Scheduler

### 10.4 下一步

1. 实现核心组件原型
2. 编写单元测试
3. 集成 LangGraph
4. 性能测试和优化
5. 编写文档和示例
6. 生产环境部署

这个架构设计提供了一个清晰的路线图，将 LangGraph 的强大功能与动态协作型 Agent 团队的需求完美结合。
```

