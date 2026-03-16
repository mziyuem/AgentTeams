# LangGraph Agent Team 完整使用指南

## 目录
1. [架构概述](#架构概述)
2. [核心概念](#核心概念)
3. [完整工作流程](#完整工作流程)
4. [Prompt设计指南](#prompt设计指南)
5. [代码实现细节](#代码实现细节)
6. [最佳实践](#最佳实践)
7. [常见问题](#常见问题)

---

## 架构概述

### 整体架构图

```
LinearWorkflowManager (线性工作流管理器)
    ↓
Stage 1 → Stage 2 → Stage 3 → Stage 4
    ↓         ↓         ↓         ↓
  (可以@)   (可以@)   (可以@)   (可以@)
    ↓         ↓         ↓         ↓
 子任务树   子任务树   子任务树   子任务树
 
```

### 核心组件

1. **LinearWorkflowManager**: 管理线性工作流，维护total_result
2. **AsyncTaskTreeScheduler**: 管理任务树，处理@调用
3. **AsyncAgentLoopExecutor**: 执行单个Agent的轮询循环
4. **ActionParser**: 解析Agent输出的动作（@agent, TASK_COMPLETED等）
5. **TaskNode**: 任务节点，包含state、work_product等

---

## 核心概念

### 1. 两种任务类型

#### 线性Stage任务 (is_root_workflow=True)
- 是线性工作流的一部分
- **可以@其他Agent**创建子任务
- 输出的work_product会更新total_result
- 示例：写手、审查员1、审查员2、读者

#### 子任务 (is_root_workflow=False)
- 被@调用的任务
- **不能@其他Agent**（会被自动转为TASK_COMPLETED）
- 只能返回反馈给父任务
- 示例：写手被审查员@调用时

### 2. 三种Memory传递

#### total_result（总任务结果）
- 维护在LinearWorkflowManager中
- 只有Stage输出WORK_PRODUCT时才更新
- 传递给下一个Stage
- **用途**：保存任务的最终成果（如大纲）

#### work_product（当前Agent的工作成果）
- Agent用`WORK_PRODUCT: <内容>`标记
- Executor自动提取并保存到state
- 传递给同一Agent的下次调用
- **用途**：Agent看到自己之前的工作，避免重复创作

#### subtask_results（子任务反馈）
- 子任务完成后返回给父任务
- 只包含最新一个子任务的结果
- **用途**：父任务根据反馈决定下一步

### 3. 调用计数

#### total_invocation_count
- TaskNode级别，记录task被调用的总次数
- 每次进入execute阶段递增
- 传递给Agent，让Agent知道这是第几次被调用

#### iteration
- Executor级别，每次executor创建时重置
- 表示当前这轮执行的第几次迭代
- 用于内部循环控制

---

## 完整工作流程

### Step 1: 定义任务目标

明确你的任务是什么，最终要产出什么结果。

**示例**：创作番茄小说爆款女频爽文大纲

### Step 2: 设计线性工作流

将任务分解为线性的Stage，每个Stage负责一个环节。

**原则**：
- Stage之间是顺序执行的
- 每个Stage可以内部@其他人协作
- 最终输出是total_result（不是最后一个Stage的输出）

**示例**：
```python
workflow_stages = ["写手", "审查员1", "审查员2", "读者"]
```

### Step 3: 设计Agent角色

为每个Agent定义清晰的职责和能力。

**必须包含的要素**：
1. 专业能力描述
2. 当前任务说明
3. 工作流程指引
4. 动作格式说明

### Step 4: 编写System Prompt

#### 4.1 基本结构

```python
AGENT_PROMPT = """你是[角色定位]，专注于[专业领域]。

【你的专业能力】
- 能力1
- 能力2
- 能力3

【当前任务】
[具体任务描述]

【工作流程】
1. 如果是第1次调用：[首次行为]
2. 如果看到【你之前创作的XXX】：
   - 说明你已经做过了
   - 根据反馈修改，不要重新创作
3. 可以使用 ACTION: @其他Agent 请求协助
4. 完成后，输出 TASK_COMPLETED

【重要提示】
- 每次输出成果时必须用 WORK_PRODUCT: 标记
- 如果看到【你之前的工作】，不要重新做，只修改
- 请一次性输出完整内容

现在开始工作。"""
```

#### 4.2 关键点

**✅ 必须做的**：
1. 明确告诉Agent如何标记WORK_PRODUCT
2. 明确告诉Agent如何@其他人（ACTION: @agent_name）
3. 明确告诉Agent何时TASK_COMPLETED
4. 明确告诉Agent：如果看到之前的工作，就修改而不是重新创作

**❌ 不要做的**：
1. 不要写死权限（如"你是子任务，不能@"）- 架构会自动判断
2. 不要让Agent解释或澄清身份
3. 不要使用"假装"、"扮演"等词，直接描述职责
4. 不要让Agent输出过多的元信息

#### 4.3 针对不同角色的Prompt差异

**创作型Agent（如写手）**：
```python
【工作流程】
1. 如果是第1次调用：创作完整内容，使用 WORK_PRODUCT: 标记
2. 如果看到【你之前创作的XXX】：
   - 说明你已经创作过了
   - 根据反馈修改，不要重新创作
   - 更新 WORK_PRODUCT
3. 可以使用 ACTION: @审查员 请求反馈
4. 完成后，输出 TASK_COMPLETED
```

**审查型Agent（如审查员）**：
```python
【工作流程】
1. 仔细阅读【当前大纲】
2. 如果发现需要改进的地方，使用 ACTION: @写手 并详细说明修改要求
3. 如果收到【子任务反馈】，检查是否已修改：
   - 如果【当前大纲】已更新且质量达标，输出 TASK_COMPLETED
   - 如果【当前大纲】仍有问题，继续 ACTION: @写手 说明问题
4. 如果质量已达标，输出 TASK_COMPLETED
```

### Step 5: 实现Agent类

#### 5.1 基本结构

```python
class ClaudeAgent:
    def __init__(self, name: str, system_prompt: str, model: str = "claude-sonnet-4-6"):
        self.name = name
        self.system_prompt = system_prompt
        self.model = model
        self.client = anthropic.Anthropic(api_key=API_KEY, base_url=BASE_URL)

    async def ainvoke(self, state: Dict[str, Any]) -> str:
        # 1. 提取state中的信息
        iteration = state.get("iteration", 0)
        total_invocation_count = state.get("total_invocation_count", 1)
        work_product = state.get("work_product", None)
        total_result = state.get("total_result", None)
        subtask_results = state.get("subtask_results", [])

        # 2. 构建用户消息
        user_message = self._build_user_message(...)

        # 3. 调用LLM
        response = await asyncio.to_thread(
            self.client.messages.create,
            model=self.model,
            max_tokens=16000,  # 足够大，确保完整输出
            system=self.system_prompt,
            messages=[{"role": "user", "content": user_message}]
        )

        return response.content[0].text
```

#### 5.2 构建用户消息

**关键原则**：优先级从高到低

```python
def _build_user_message(self, iteration, total_invocation_count, context,
                        subtask_results, caller_request, my_last_output,
                        total_result, workflow_output, work_product):
    message = f"【当前状态】这是你的第 {total_invocation_count} 次调用。\n\n"

    # 1. 优先显示work_product（你之前的工作）
    if work_product:
        message += "【你之前创作的XXX】\n"
        message += f"{work_product}\n\n"
        message += "注意：如果收到反馈，请在此基础上修改，不要重新创作。\n\n"

    # 2. 显示total_result（总任务的当前结果）
    if total_result and total_result != work_product:
        message += "【当前总XXX】\n"
        message += f"{total_result}\n\n"

    # 3. 显示上一个Stage的输出（可能是反馈）
    if workflow_output:
        message += "【上一环节的反馈】\n"
        message += f"{workflow_output}\n\n"

    # 4. 显示子任务反馈
    if subtask_results:
        message += "【子任务反馈】\n"
        for result in subtask_results:
            agent_name = result.get("agent_name", "未知")
            output = result.get("output", result)
            message += f"\n--- {agent_name} 的反馈 ---\n{output}\n"
        message += "\n"

    # 5. 显示任务上下文
    if context:
        message += "【任务上下文】\n"
        for key, value in context.items():
            if key not in ["workflow_output", "total_result", "work_product"]:
                message += f"{key}: {value}\n"
        message += "\n"

    message += "请根据你的角色职责和当前情况，决定下一步行动。"
    return message
```

### Step 6: 创建WorkflowManager

```python
# 1. 创建Agent实例
agent_registry = {
    "写手": ClaudeAgent("写手", WRITER_PROMPT),
    "审查员1": ClaudeAgent("审查员1", REVIEWER1_PROMPT),
    "审查员2": ClaudeAgent("审查员2", REVIEWER2_PROMPT),
    "读者": ClaudeAgent("读者", READER_PROMPT)
}

# 2. 创建WorkflowManager
workflow_manager = LinearWorkflowManager(
    agent_registry=agent_registry,
    parser=ActionParser(),
    executor_config=ExecutionConfig(
        max_iterations=50,      # 每个Agent最多迭代50次
        timeout=3600.0,         # 单个Agent超时时间
        retry_on_error=True,
        max_retries=3
    ),
    max_concurrent_tasks=5      # 最多5个并发子任务
)

# 3. 定义线性工作流
workflow_stages = ["写手", "审查员1", "审查员2", "读者"]

# 4. 执行工作流
result = await workflow_manager.execute_workflow(
    workflow_stages=workflow_stages,
    initial_state={
        "project": "番茄小说女频爽文",
        "requirements": {
            "genre": "修仙",
            "background": "中文修仙界",
            "style": "爽文",
            "innovation": "必须新颖，不要常见套路",
            "characters": "有男女主，设定新颖好看不幼稚",
            "target": "番茄小说爆款"
        }
    },
    timeout=3600.0
)

# 5. 保存结果
if result.get('status') == 'completed':
    final_output = result.get('final_output', '')
    with open("output.md", 'w', encoding='utf-8') as f:
        f.write(final_output)
```

---

## Prompt设计指南

### 原则1：明确性

**✅ 好的示例**：
```
【工作流程】
1. 如果是第1次调用：创作完整大纲，使用 WORK_PRODUCT: 标记
2. 如果看到【你之前创作的大纲】：根据反馈修改，不要重新创作
```

**❌ 坏的示例**：
```
【工作流程】
1. 创作大纲
2. 根据需要修改
```

### 原则2：避免身份混淆

**✅ 好的示例**：
```
你是番茄小说内容审查专家，专注于爆文特质评估。
```

**❌ 坏的示例**：
```
【重要】这是一个真实的多Agent协作系统，你是其中的"审查员"角色。
请假装你是一个番茄小说审查专家...
```

### 原则3：动作格式清晰

**✅ 好的示例**：
```
【你可以做的动作】
1. 请求修改：ACTION: @写手，然后说明需要修改的地方
2. 通过审查：如果质量达标，输出 TASK_COMPLETED
```

**❌ 坏的示例**：
```
你可以@其他人或者完成任务
```

### 原则4：避免重复工作

**✅ 好的示例**：
```
2. 如果看到【你之前创作的大纲】：
   - 说明你已经创作过了
   - 根据反馈修改，不要重新创作
   - 更新 WORK_PRODUCT
```

**❌ 坏的示例**：
```
2. 收到反馈后，修改大纲
```

### 原则5：完成条件明确

**✅ 好的示例**：
```
【完成条件】
当满足以下条件时，输出 TASK_COMPLETED：
1. 大纲已经创作完成
2. 已经收到至少一次审查反馈
3. 根据反馈进行了必要的修改
不要无限循环请求反馈，最多3轮修改后必须完成
```

**❌ 坏的示例**：
```
完成后输出 TASK_COMPLETED
```

---

## 代码实现细节

### 1. WORK_PRODUCT提取机制

**位置**：`executor_async.py`

```python
# 提取WORK_PRODUCT
work_product_match = re.search(
    r"WORK_PRODUCT:\s*(.+?)(?=\n(?:ACTION|TASK_COMPLETED|TASK_FAILED|$))",
    output,
    re.IGNORECASE | re.DOTALL
)
if work_product_match:
    extracted_work = work_product_match.group(1).strip()

    # 判断是新内容还是续写
    existing_work = state.get("work_product", "")
    if existing_work and len(extracted_work) < len(existing_work) * 0.5:
        # 续写，拼接
        state["work_product"] = existing_work + "\n\n" + extracted_work
    else:
        # 新内容，替换
        state["work_product"] = extracted_work
```

### 2. total_result更新机制

**位置**：`linear_workflow.py`

```python
# 只有当Stage输出work_product时，才更新total_result
if hasattr(root_task, 'work_product') and root_task.work_product:
    total_result = root_task.work_product
    print(f"[Stage {agent_name}] Updated total_result: {len(total_result)} chars")
else:
    print(f"[Stage {agent_name}] No work_product, total_result unchanged")
```

### 3. 子任务work_product同步

**位置**：`scheduler_async.py`

```python
# 如果子任务更新了work_product，同步到父任务
if hasattr(latest_child, 'work_product') and latest_child.work_product:
    task.state["work_product"] = latest_child.work_product
    task.work_product = latest_child.work_product
    print(f"[DEBUG] Synced work_product from child: {len(latest_child.work_product)} chars")
```

### 4. 权限控制机制

**位置**：`scheduler_async.py`

```python
# 只有root_workflow任务可以创建子任务
if not task.is_root_workflow:
    print(f"[DEBUG] Non-root task {task.agent_name} tried to call {action.target_agent}")
    print(f"[DEBUG] Subtasks can only TASK_COMPLETED. Treating as completion.")
    # 自动转为完成
    task.status = TaskStatus.COMPLETED
    task.result = {
        "status": "completed",
        "result": task.last_output if hasattr(task, 'last_output') else None,
        "iterations": result.get("iterations", 0)
    }
    stack.append((task, "finalize"))
    continue
```

### 5. 调用计数机制

**位置**：`scheduler_async.py`

```python
# 每次进入execute阶段，递增total_invocation_count
task.total_invocation_count += 1
task.state["total_invocation_count"] = task.total_invocation_count
```

---

## 最佳实践

### 1. 线性工作流设计

**原则**：
- 每个Stage应该有明确的输入和输出
- Stage之间应该是顺序依赖的
- 最后一个Stage不一定产出最终结果（total_result由所有Stage的work_product决定）

**示例**：
```
写手（创作） → 审查员1（审查） → 审查员2（二审） → 读者（反馈）
   ↓              ↓                ↓                ↓
work_product   可能@写手         可能@写手         可能@写手
更新total      不更新total       不更新total       不更新total
```

### 2. Agent职责划分

**创作型Agent**：
- 负责产出内容
- 必须标记WORK_PRODUCT
- 可以@审查型Agent获取反馈

**审查型Agent**：
- 负责评估内容
- 不产出WORK_PRODUCT（或产出反馈性质的内容）
- 可以@创作型Agent要求修改

**协调型Agent**：
- 负责分配任务
- 可以@多个Agent
- 汇总结果

### 3. max_tokens设置

**建议值**：
- 短文本任务（如审查意见）：4000-8000
- 长文本任务（如大纲创作）：16000
- 超长文本任务：考虑分段输出

**注意**：
- max_tokens过小会导致输出截断，ACTION标记丢失
- max_tokens过大会增加成本和延迟

### 4. 迭代次数控制

**ExecutionConfig设置**：
```python
ExecutionConfig(
    max_iterations=50,      # 单个Agent最多迭代50次
    timeout=3600.0,         # 单个Agent超时1小时
    retry_on_error=True,    # 出错时重试
    max_retries=3           # 最多重试3次
)
```

**Prompt中的控制**：
```
不要无限循环请求反馈，最多3轮修改后必须完成
```

### 5. 错误处理

**在Agent中**：
```python
try:
    response = await asyncio.to_thread(
        self.client.messages.create,
        model=self.model,
        max_tokens=16000,
        system=self.system_prompt,
        messages=[{"role": "user", "content": user_message}]
    )
    return response.content[0].text
except Exception as e:
    print(f"\n【{self.name}】API 调用失败: {e}")
    return f"ERROR: {str(e)}"
```

**在WorkflowManager中**：
```python
try:
    result = await workflow_manager.execute_workflow(...)
except Exception as e:
    print(f"\n执行出错: {e}")
    import traceback
    traceback.print_exc()
```

---

## 常见问题

### Q1: Agent一直重复输出相同内容？

**原因**：
1. work_product没有被正确提取
2. Agent没有看到【你之前的工作】
3. Prompt没有明确告诉Agent不要重复创作

**解决**：
1. 检查WORK_PRODUCT标记格式是否正确
2. 检查_build_user_message是否优先显示work_product
3. 在Prompt中明确说明：如果看到之前的工作，就修改而不是重新创作

### Q2: 子任务尝试@其他人失败？

**原因**：
- 子任务的is_root_workflow=False，不允许创建子任务

**解决**：
- 这是正确的行为，架构会自动将其转为TASK_COMPLETED
- 在Prompt中不要写死权限，让架构自动判断

### Q3: 最终输出是反馈而不是成果？

**原因**：
- 审查型Agent输出了WORK_PRODUCT，更新了total_result

**解决**：
- 审查型Agent不应该标记WORK_PRODUCT
- 只有创作型Agent才标记WORK_PRODUCT

### Q4: Agent输出被截断？

**原因**：
- max_tokens设置太小

**解决**：
- 增加max_tokens到16000
- 或者在Prompt中要求Agent分段输出

### Q5: 工作流执行时间过长？

**原因**：
1. Agent陷入无限循环
2. 子任务嵌套过深
3. API响应慢

**解决**：
1. 在Prompt中设置明确的完成条件和最大轮次
2. 限制max_depth
3. 设置合理的timeout

### Q6: total_result没有更新？

**原因**：
1. Agent没有输出WORK_PRODUCT
2. WORK_PRODUCT格式不正确
3. Executor没有正确提取

**解决**：
1. 检查Agent输出是否包含`WORK_PRODUCT:`
2. 检查正则表达式是否匹配
3. 查看调试日志确认提取情况

---

## 完整示例代码

参考 `F:\AgentTeams\tomato_novel_team_autonomous.py`

关键要点：
1. ✅ 定义清晰的线性工作流
2. ✅ 为每个Agent编写专业的System Prompt
3. ✅ 在_build_user_message中优先显示work_product
4. ✅ 设置足够大的max_tokens
5. ✅ 在Prompt中明确完成条件
6. ✅ 保存最终的total_result到文件

---

## 总结

使用LangGraph Agent Team架构创建多Agent协作系统的完整流程：

1. **设计阶段**：
   - 明确任务目标和最终产出
   - 设计线性工作流（Stage划分）
   - 定义每个Agent的角色和职责

2. **实现阶段**：
   - 编写System Prompt（遵循设计指南）
   - 实现Agent类（ainvoke + _build_user_message）
   - 创建WorkflowManager和执行工作流

3. **测试阶段**：
   - 检查work_product是否正确提取和传递
   - 检查total_result是否正确更新
   - 检查Agent是否避免重复工作

4. **优化阶段**：
   - 调整max_tokens和timeout
   - 优化Prompt的完成条件
   - 添加错误处理和日志

遵循这个指南，你可以创建任何复杂的多Agent协作系统！
