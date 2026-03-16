# LangGraph Agent Team 架构设计文档

## 目录
1. [架构总览](#架构总览)
2. [核心组件详解](#核心组件详解)
3. [数据流转机制](#数据流转机制)
4. [关键修复说明](#关键修复说明)
5. [性能优化](#性能优化)

---

## 架构总览

### 设计理念

**核心思想**：线性工作流 + 树状协作

- **线性层**：任务按顺序通过多个Stage（如：写手 → 审查员1 → 审查员2 → 读者）
- **树状层**：每个Stage内部可以@其他Agent形成树状协作
- **结果传递**：线性层传递total_result（总任务成果），树状层传递subtask_results（反馈）

### 架构层次

```
┌─────────────────────────────────────────────────────────┐
│         LinearWorkflowManager (线性工作流管理器)          │
│  - 维护 total_result（总任务结果）                        │
│  - 管理 Stage 之间的顺序执行                              │
│  - 传递 workflow_output 给下一个 Stage                   │
└─────────────────────────────────────────────────────────┘
                          ↓
        ┌─────────────────┼─────────────────┐
        ↓                 ↓                 ↓
   ┌─────────┐      ┌─────────┐      ┌─────────┐
   │ Stage 1 │      │ Stage 2 │      │ Stage 3 │
   │  写手   │  →   │审查员1  │  →   │审查员2  │
   └─────────┘      └─────────┘      └─────────┘
        ↓                 ↓                 ↓
┌───────────────┐  ┌───────────────┐  ┌───────────────┐
│AsyncTaskTree  │  │AsyncTaskTree  │  │AsyncTaskTree  │
│  Scheduler    │  │  Scheduler    │  │  Scheduler    │
│- 管理任务树    │  │- 管理任务树    │  │- 管理任务树    │
│- 处理@调用    │  │- 处理@调用    │  │- 处理@调用    │
└───────────────┘  └───────────────┘  └───────────────┘
        ↓                 ↓                 ↓
┌───────────────┐  ┌───────────────┐  ┌───────────────┐
│AsyncAgentLoop │  │AsyncAgentLoop │  │AsyncAgentLoop │
│  Executor     │  │  Executor     │  │  Executor     │
│- 执行Agent    │  │- 执行Agent    │  │- 执行Agent    │
│- 提取WORK_    │  │- 提取WORK_    │  │- 提取WORK_    │
│  PRODUCT      │  │  PRODUCT      │  │  PRODUCT      │
└───────────────┘  └───────────────┘  └───────────────┘
```

---

## 核心组件详解

### 1. LinearWorkflowManager

**文件位置**：`libs/langgraph/langgraph/agent_team/linear_workflow.py`

**职责**：
- 管理线性工作流的执行
- 维护total_result（总任务结果）
- 在Stage之间传递数据

**关键代码**：

```python
async def execute_workflow(
    self,
    workflow_stages: List[str],
    initial_state: Dict[str, Any],
    timeout: float = 3600.0
) -> Dict[str, Any]:
    # 维护total_result和last_stage_output
    total_result = None
    last_stage_output = None

    for stage_idx, agent_name in enumerate(workflow_stages):
        # 准备state
        stage_state = initial_state.copy()

        # 传递total_result（总任务的当前结果）
        if total_result:
            stage_state["total_result"] = total_result

        # 传递last_stage_output（上一个Stage的输出）
        if last_stage_output:
            stage_state["workflow_output"] = last_stage_output

        # 创建scheduler并执行
        scheduler = AsyncTaskTreeScheduler(...)
        root_task = scheduler.create_root_task(
            agent_name=agent_name,
            initial_state=stage_state,
            ...
        )
        stage_result = await scheduler.execute_task_iterative(root_task)

        # 更新last_stage_output
        if hasattr(root_task, 'last_output'):
            last_stage_output = root_task.last_output

        # 只有当Stage输出work_product时，才更新total_result
        if hasattr(root_task, 'work_product') and root_task.work_product:
            total_result = root_task.work_product

    return {
        "status": "completed",
        "final_output": total_result if total_result else last_stage_output
    }
```

**关键设计决策**：

1. **total_result vs last_stage_output**：
   - total_result：总任务的成果（如大纲），只有创作型Agent更新
   - last_stage_output：上一个Stage的输出（可能是反馈），每个Stage都更新

2. **为什么分开**：
   - 避免审查型Agent的反馈覆盖创作型Agent的成果
   - 确保最终输出是成果而不是反馈

### 2. AsyncTaskTreeScheduler

**文件位置**：`libs/langgraph/langgraph/agent_team/scheduler_async.py`

**职责**：
- 管理任务树的执行
- 处理@调用（创建子任务）
- 收集子任务结果并传递给父任务

**关键代码**：

```python
async def execute_task_iterative(self, root: TaskNode) -> dict:
    stack: List[tuple[TaskNode, str]] = [(root, "execute")]

    while stack:
        task, phase = stack.pop()

        if phase == "execute":
            # 递增total_invocation_count
            task.total_invocation_count += 1
            task.state["total_invocation_count"] = task.total_invocation_count

            # 执行agent
            result = await self._execute_agent_loop(task)

            if result["status"] == "call_agent":
                action = result["action"]

                # 权限检查：只有root_workflow任务可以@
                if not task.is_root_workflow:
                    # 自动转为TASK_COMPLETED
                    task.status = TaskStatus.COMPLETED
                    continue

                # 创建子任务
                child = self.spawn_subtask(parent=task, ...)
                stack.append((task, "wait_children"))
                stack.append((child, "execute"))

        elif phase == "wait_children":
            # 收集子任务结果
            if task.children:
                latest_child = task.children[-1]
                child_results = [{
                    "agent_name": latest_child.agent_name,
                    "output": latest_child.last_output,
                    ...
                }]

                # 同步子任务的work_product到父任务
                if hasattr(latest_child, 'work_product'):
                    task.state["work_product"] = latest_child.work_product
                    task.work_product = latest_child.work_product

            # 更新父任务state
            task.state = {
                **task.state,
                "subtask_results": child_results,
                "my_last_output": task.last_output,
                ...
            }

            # 继续执行父任务
            stack.append((task, "execute"))
```

**关键设计决策**：

1. **迭代式执行**：
   - 使用显式栈而不是递归
   - 避免栈溢出，支持无限嵌套深度

2. **三阶段执行**：
   - execute：执行Agent
   - wait_children：等待子任务完成
   - finalize：清理和记录

3. **权限控制**：
   - is_root_workflow=True：可以@其他Agent
   - is_root_workflow=False：不能@，自动转为TASK_COMPLETED

4. **work_product同步**：
   - 子任务的work_product会同步到父任务
   - 确保父任务能看到子任务的工作成果

### 3. AsyncAgentLoopExecutor

**文件位置**：`libs/langgraph/langgraph/agent_team/executor_async.py`

**职责**：
- 执行单个Agent的轮询循环
- 提取WORK_PRODUCT
- 解析Agent的动作（@agent, TASK_COMPLETED等）

**关键代码**：

```python
async def execute(self, state: dict, context: dict = None) -> dict:
    while self.iteration_count < self.config.max_iterations:
        self.iteration_count += 1

        # 执行agent
        output = await self._invoke_agent(state, context)
        self.last_raw_output = output

        # 提取WORK_PRODUCT
        work_product_match = re.search(
            r"WORK_PRODUCT:\s*(.+?)(?=\n(?:ACTION|TASK_COMPLETED|TASK_FAILED|$))",
            output,
            re.IGNORECASE | re.DOTALL
        )
        if work_product_match:
            extracted_work = work_product_match.group(1).strip()
            existing_work = state.get("work_product", "")

            # 判断是新内容还是续写
            if existing_work and len(extracted_work) < len(existing_work) * 0.5:
                state["work_product"] = existing_work + "\n\n" + extracted_work
            else:
                state["work_product"] = extracted_work

        # 解析动作
        action = self.parser.parse(output)

        if action.type == ActionType.COMPLETE:
            return {"status": "completed", ...}
        elif action.type == ActionType.CALL_AGENT:
            return {"status": "call_agent", "action": action, ...}
        # CONTINUE: 继续下一次迭代
```

**关键设计决策**：

1. **WORK_PRODUCT提取**：
   - 使用正则表达式提取
   - 支持续写检测（如果新内容比旧内容短很多，认为是续写）

2. **轮询循环**：
   - Agent可能需要多次迭代才能完成
   - 每次迭代都会调用Agent并解析输出

3. **动作解析**：
   - COMPLETE：任务完成
   - CALL_AGENT：需要@其他Agent
   - CONTINUE：继续迭代

### 4. ActionParser

**文件位置**：`libs/langgraph/langgraph/agent_team/parser.py`

**职责**：
- 解析Agent输出的动作
- 支持多种格式（结构化、JSON、自然语言）

**关键代码**：

```python
def parse(self, output: Any) -> AgentAction:
    text = self._extract_text(output)

    # 1. 检查TASK_COMPLETED
    if "TASK_COMPLETED" in text.upper():
        return AgentAction(type=ActionType.COMPLETE, ...)

    # 2. 检查TASK_FAILED
    if "TASK_FAILED" in text.upper():
        return AgentAction(type=ActionType.FAIL, ...)

    # 3. 检查ACTION: @agent
    action_match = self.ACTION_PATTERN.search(text)
    if action_match:
        action_text = action_match.group(1).strip()
        agent_match = self.AGENT_CALL_PATTERN.search(action_text)
        if agent_match:
            return AgentAction(
                type=ActionType.CALL_AGENT,
                target_agent=agent_match.group(1),
                ...
            )

    # 4. 默认：CONTINUE
    return AgentAction(type=ActionType.CONTINUE)
```

**关键设计决策**：

1. **优先级**：
   - TASK_COMPLETED > TASK_FAILED > ACTION > CONTINUE

2. **容错性**：
   - 支持大小写不敏感
   - 支持多种格式
   - 解析失败时返回CONTINUE而不是报错

### 5. TaskNode

**文件位置**：`libs/langgraph/langgraph/agent_team/protocol.py`

**职责**：
- 表示任务树中的一个节点
- 存储任务状态、结果、work_product等

**关键字段**：

```python
@dataclass
class TaskNode:
    task_id: str
    agent_name: str
    agent: Callable
    state: dict                      # 任务状态（持久化）
    work_product: str = None         # 工作成果
    last_output: str = None          # 最后一次输出
    total_invocation_count: int = 0  # 总调用次数
    iteration_count: int = 0         # 迭代次数
    is_root_workflow: bool = False   # 是否是线性工作流的一部分
    children: list[TaskNode] = []    # 子任务
    parent: TaskNode = None          # 父任务
```

**关键设计决策**：

1. **state持久化**：
   - state在整个任务生命周期中持久化
   - 包含work_product、subtask_results等

2. **work_product vs last_output**：
   - work_product：Agent标记的工作成果
   - last_output：Agent的完整输出（包括WORK_PRODUCT和ACTION）

3. **total_invocation_count**：
   - 记录任务被调用的总次数
   - 传递给Agent，让Agent知道这是第几次被调用

---

## 数据流转机制

### 1. 线性Stage之间的数据流转

```
Stage 1 (写手)
  ↓ work_product → total_result
  ↓ last_output → workflow_output
Stage 2 (审查员1)
  ↓ 接收 total_result（当前大纲）
  ↓ 接收 workflow_output（写手的输出）
  ↓ last_output → workflow_output
Stage 3 (审查员2)
  ↓ 接收 total_result（当前大纲，未变）
  ↓ 接收 workflow_output（审查员1的反馈）
```

**关键点**：
- total_result只有在Stage输出work_product时才更新
- workflow_output每个Stage都会更新
- 下一个Stage同时接收total_result和workflow_output

### 2. 父子任务之间的数据流转

```
父任务（写手）
  ↓ @审查员1
  ↓ caller_request = 父任务的last_output
子任务（审查员1）
  ↓ 接收 caller_request
  ↓ 执行并产出 last_output
  ↓ 返回 subtask_results
父任务（写手）
  ↓ 接收 subtask_results
  ↓ 如果子任务有work_product，同步到父任务
  ↓ 继续执行
```

**关键点**：
- 父→子：传递caller_request（父任务的请求）
- 子→父：传递subtask_results（子任务的反馈）
- 子任务的work_product会同步到父任务

### 3. Agent自身的数据流转

```
Agent第1次调用
  ↓ state中没有work_product
  ↓ 创作内容，输出WORK_PRODUCT
  ↓ Executor提取并保存到state["work_product"]
  ↓ 输出ACTION: @审查员
  ↓ 进入wait_children阶段
Agent第2次调用
  ↓ state中有work_product
  ↓ _build_user_message显示【你之前创作的XXX】
  ↓ Agent看到之前的工作，根据反馈修改
  ↓ 更新WORK_PRODUCT
```

**关键点**：
- work_product在state中持久化
- Agent通过【你之前创作的XXX】看到自己的工作
- 避免重复创作

---

## 关键修复说明

### 修复1：添加total_invocation_count

**问题**：
- executor的iteration_count每次executor创建时重置
- Agent无法知道自己被调用了多少次

**解决**：
```python
# 在TaskNode中添加
total_invocation_count: int = 0

# 在scheduler中递增
task.total_invocation_count += 1
task.state["total_invocation_count"] = task.total_invocation_count
```

### 修复2：work_product持久化和同步

**问题**：
- work_product没有在state中持久化
- 子任务的work_product没有同步到父任务

**解决**：
```python
# Executor提取后保存到state
state["work_product"] = extracted_work

# Scheduler同步子任务的work_product
if hasattr(latest_child, 'work_product'):
    task.state["work_product"] = latest_child.work_product
    task.work_product = latest_child.work_product
```

### 修复3：优化消息构建

**问题**：
- Agent看不到自己之前的工作
- 导致重复创作

**解决**：
```python
def _build_user_message(..., work_product, ...):
    # 优先显示work_product
    if work_product:
        message += "【你之前创作的XXX】\n"
        message += f"{work_product}\n\n"
        message += "注意：如果收到反馈，请在此基础上修改，不要重新创作。\n\n"
```

### 修复4：total_result vs workflow_output

**问题**：
- 最终输出是最后一个Stage的反馈，而不是成果

**解决**：
```python
# LinearWorkflowManager维护两个变量
total_result = None          # 总任务成果
last_stage_output = None     # 上一个Stage的输出

# 只有work_product更新total_result
if hasattr(root_task, 'work_product') and root_task.work_product:
    total_result = root_task.work_product

# 最终输出优先使用total_result
return {
    "status": "completed",
    "final_output": total_result if total_result else last_stage_output
}
```

### 修复5：sys import顺序

**问题**：
- 在使用sys之前没有import

**解决**：
```python
# 在使用sys之前import
import sys
sys.stderr.write(...)
```

### 修复6：增加max_tokens

**问题**：
- Agent输出被截断，ACTION标记丢失

**解决**：
```python
response = await asyncio.to_thread(
    self.client.messages.create,
    model=self.model,
    max_tokens=16000,  # 从8000增加到16000
    ...
)
```

---

## 性能优化

### 1. 并发控制

```python
# 限制最大并发任务数
max_concurrent_tasks=5

# 使用信号量控制
self.semaphore = asyncio.Semaphore(max_concurrent_tasks)
```

### 2. 超时控制

```python
# 单个Agent超时
ExecutionConfig(timeout=3600.0)

# 整个工作流超时
await workflow_manager.execute_workflow(..., timeout=3600.0)
```

### 3. 重试机制

```python
ExecutionConfig(
    retry_on_error=True,
    max_retries=3,
    backoff_base=2.0,
    min_backoff=1.0,
    max_backoff=60.0
)
```

### 4. 迭代限制

```python
ExecutionConfig(max_iterations=50)

# 在Prompt中也要限制
"不要无限循环请求反馈，最多3轮修改后必须完成"
```

---

## 总结

LangGraph Agent Team架构的核心优势：

1. **灵活性**：线性工作流 + 树状协作，适应各种复杂任务
2. **可扩展性**：迭代式执行，支持无限嵌套深度
3. **可靠性**：完善的错误处理、重试机制、超时控制
4. **易用性**：清晰的API，简单的Prompt设计
5. **正确性**：严格的权限控制，准确的数据流转

通过这个架构，你可以创建任何复杂的多Agent协作系统！
