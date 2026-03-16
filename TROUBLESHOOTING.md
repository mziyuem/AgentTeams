# LangGraph Agent Team 故障排查指南

## 目录
1. [常见问题快速诊断](#常见问题快速诊断)
2. [详细排查步骤](#详细排查步骤)
3. [日志分析](#日志分析)
4. [修复方案](#修复方案)

---

## 常见问题快速诊断

### 问题1：Agent一直重复输出相同内容

**症状**：
```
【写手】第 1 次调用 (executor迭代 2)
输出：创作XXX大纲...

【写手】第 1 次调用 (executor迭代 3)
输出：创作XXX大纲...（内容相同）

【写手】第 1 次调用 (executor迭代 4)
输出：创作XXX大纲...（内容相同）
```

**快速诊断**：
1. 检查日志中是否有 `[EXECUTOR-DEBUG] Extracted WORK_PRODUCT: XXX chars`
2. 检查日志中是否有 `[AGENT-DEBUG] work_product: XXX chars`
3. 检查Agent输出中是否包含 `WORK_PRODUCT:`

**可能原因**：
- ❌ Agent没有标记WORK_PRODUCT
- ❌ WORK_PRODUCT格式不正确
- ❌ Executor没有正确提取
- ❌ work_product没有传递给Agent

**解决方案**：
```python
# 1. 检查Agent输出格式
WORK_PRODUCT:
<完整内容>

ACTION: @审查员  # 或 TASK_COMPLETED

# 2. 检查Prompt是否包含
"每次输出成果时必须用 WORK_PRODUCT: 标记完整内容"

# 3. 检查_build_user_message是否显示work_product
if work_product:
    message += "【你之前的工作成果】\n"
    message += f"{work_product}\n\n"
```

---

### 问题2：Agent重复创作新内容（不是修改）

**症状**：
```
第1次：创作《标题A》
第2次：创作《标题B》（完全不同的内容）
第3次：创作《标题C》（又是新的内容）
```

**快速诊断**：
1. 检查 `[AGENT-DEBUG] work_product: XXX chars` 是否为0
2. 检查Agent输出中是否提到"之前的工作"

**可能原因**：
- ❌ work_product没有传递给Agent
- ❌ Prompt没有告诉Agent不要重复创作
- ❌ Agent没有理解"修改"的含义

**解决方案**：
```python
# 1. 在Prompt中明确说明
【工作流程】
2. 如果看到【你之前的工作成果】：
   - 说明你已经创作过了
   - 根据反馈修改，不要重新创作
   - 更新 WORK_PRODUCT

# 2. 在_build_user_message中添加提示
if work_product:
    message += "注意：如果收到反馈，请在此基础上修改，不要重新创作。\n\n"
```

---

### 问题3：最终输出是反馈而不是成果

**症状**：
```
【最终成果】
审查意见：XXX需要改进...
（而不是实际的大纲内容）
```

**快速诊断**：
1. 检查最后一个Stage是否是审查型Agent
2. 检查审查型Agent是否输出了WORK_PRODUCT

**可能原因**：
- ❌ 审查型Agent标记了WORK_PRODUCT
- ❌ total_result被审查型Agent的输出覆盖

**解决方案**：
```python
# 审查型Agent的Prompt中不要提WORK_PRODUCT
# 只有创作型Agent才标记WORK_PRODUCT

# 审查型Agent只输出反馈，然后TASK_COMPLETED
```

---

### 问题4：子任务尝试@其他人失败

**症状**：
```
[DEBUG] Non-root task 审查员 tried to call 写手
[DEBUG] Subtasks can only TASK_COMPLETED. Treating as completion.
```

**快速诊断**：
1. 检查是否是子任务（被@调用的）
2. 检查is_root_workflow是否为False

**可能原因**：
- ✅ 这是正确的行为！子任务不能@其他Agent

**解决方案**：
- 不需要修复，这是架构的设计
- 如果需要多轮协作，应该在线性Stage中进行，而不是在子任务中

---

### 问题5：Agent输出被截断

**症状**：
```
【写手】输出 (2890 字符):
...内容...
ACTION: @审查员1 @审查员2

【写手】第 X 次调用
输出：...内容...
（没有ACTION标记）
```

**快速诊断**：
1. 检查输出字符数是否接近max_tokens
2. 检查输出是否包含完整的ACTION或TASK_COMPLETED

**可能原因**：
- ❌ max_tokens设置太小
- ❌ Agent输出内容太长

**解决方案**：
```python
# 增加max_tokens
response = await asyncio.to_thread(
    self.client.messages.create,
    model=self.model,
    max_tokens=16000,  # 从8000增加到16000
    ...
)
```

---

### 问题6：工作流卡住不动

**症状**：
```
【写手】第 X 次调用
输出：...

（然后没有任何输出，程序卡住）
```

**快速诊断**：
1. 检查是否有异常但被吞掉了
2. 检查是否在等待某个永远不会完成的操作

**可能原因**：
- ❌ API调用超时但没有正确处理
- ❌ 死锁
- ❌ 异步任务没有正确await

**解决方案**：
```python
# 1. 设置超时
result = await asyncio.wait_for(
    executor.execute(...),
    timeout=task.timeout
)

# 2. 添加异常处理
try:
    result = await ...
except asyncio.TimeoutError:
    return {"status": "timeout", ...}
except Exception as e:
    return {"status": "failed", "reason": str(e)}
```

---

### 问题7：Stage执行后直接跳到下一个Stage

**症状**：
```
Stage 1: 写手
  输出：大纲 + ACTION: @审查员
  （没有等待审查员）
Stage 2: 审查员1
```

**快速诊断**：
1. 检查parser是否正确识别了ACTION
2. 检查日志中是否有 `[DEBUG] call_agent: ...`

**可能原因**：
- ❌ ACTION格式不正确
- ❌ Parser没有识别出@调用
- ❌ 输出被截断，ACTION标记丢失

**解决方案**：
```python
# 1. 检查ACTION格式
ACTION: @审查员  # 正确
ACTION:@审查员   # 也可以
@审查员          # 不会被识别

# 2. 增加max_tokens确保输出完整
```

---

## 详细排查步骤

### 步骤1：检查日志输出

启用所有调试日志，运行程序，收集完整日志。

**关键日志标记**：
```
[EXECUTOR-DEBUG] - Executor层的调试信息
[STACK-DEBUG] - Scheduler栈操作
[DEBUG] - Scheduler一般调试信息
[AGENT-DEBUG] - Agent层的调试信息
```

### 步骤2：分析执行流程

根据日志，绘制执行流程图：

```
Stage 1: 写手
  ├─ 第1次调用 (executor迭代1)
  │   └─ 输出：大纲 + ACTION: @审查员
  ├─ 创建子任务：审查员
  │   └─ 审查员执行并返回反馈
  ├─ 第2次调用 (executor迭代1)
  │   └─ 收到反馈，修改大纲
  └─ TASK_COMPLETED
```

### 步骤3：检查关键变量

在关键位置检查变量值：

```python
# 在LinearWorkflowManager中
print(f"[DEBUG] total_result: {len(total_result) if total_result else 0}")
print(f"[DEBUG] last_stage_output: {len(last_stage_output) if last_stage_output else 0}")

# 在Scheduler中
print(f"[DEBUG] task.work_product: {len(task.work_product) if hasattr(task, 'work_product') and task.work_product else 0}")
print(f"[DEBUG] task.state['work_product']: {len(task.state.get('work_product', ''))}")

# 在Agent中
print(f"[DEBUG] work_product: {len(work_product) if work_product else 0}")
print(f"[DEBUG] total_result: {len(total_result) if total_result else 0}")
```

### 步骤4：验证数据流转

检查数据是否正确流转：

```
1. Agent输出WORK_PRODUCT
   ↓
2. Executor提取并保存到state["work_product"]
   ↓ 检查：[EXECUTOR-DEBUG] Extracted WORK_PRODUCT: XXX chars
3. Scheduler同步到task.work_product
   ↓ 检查：task.work_product是否有值
4. LinearWorkflowManager更新total_result
   ↓ 检查：[Stage XXX] Updated total_result: XXX chars
5. 下一个Stage接收total_result
   ↓ 检查：[Passing to XXX] total_result: XXX chars
6. Agent看到【当前总成果】
   ↓ 检查：Agent输出中是否提到"当前大纲"
```

### 步骤5：检查Prompt设计

确认Prompt包含所有必要元素：

- [ ] 角色定位清晰
- [ ] 任务描述明确
- [ ] 工作流程详细
- [ ] 动作格式说明
- [ ] 完成条件明确
- [ ] 避免重复创作的提示

---

## 日志分析

### 正常执行的日志模式

```
[STACK-DEBUG] Pop: task=写手, phase=execute, stack_size=0
[AGENT-DEBUG] 写手 ainvoke
  total_invocation_count: 1
  work_product: 0 chars
【写手】第 1 次调用 (executor迭代 1)
【写手】输出 (5000 字符):
WORK_PRODUCT:
<完整大纲>
ACTION: @审查员
[EXECUTOR-DEBUG] Extracted WORK_PRODUCT: 4800 chars
[EXECUTOR-DEBUG] action.type=ActionType.CALL_AGENT
[DEBUG] call_agent: task=写手, is_root_workflow=True, target=审查员
[DEBUG] Created child task: XXX.1
[STACK-DEBUG] Pop: task=审查员, phase=execute, stack_size=1
[AGENT-DEBUG] 审查员 ainvoke
  caller_request: 5000 chars
【审查员】第 1 次调用 (executor迭代 1)
【审查员】输出 (500 字符):
审查意见：XXX
TASK_COMPLETED
[EXECUTOR-DEBUG] action.type=ActionType.COMPLETE
[STACK-DEBUG] Pop: task=审查员, phase=finalize
[STACK-DEBUG] Pop: task=写手, phase=wait_children
[DEBUG] Collected 1 child results
[STACK-DEBUG] Pop: task=写手, phase=execute
[AGENT-DEBUG] 写手 ainvoke
  total_invocation_count: 2
  work_product: 4800 chars
  subtask_results: 1 items
【写手】第 2 次调用 (executor迭代 1)
【写手】输出 (5200 字符):
根据反馈，我修改了XXX
WORK_PRODUCT:
<修改后的大纲>
TASK_COMPLETED
[EXECUTOR-DEBUG] Extracted WORK_PRODUCT: 5000 chars
[EXECUTOR-DEBUG] action.type=ActionType.COMPLETE
[Stage 写手] Updated total_result: 5000 chars
```

### 异常执行的日志模式

#### 模式1：重复创作

```
【写手】第 1 次调用 (executor迭代 2)
输出：创作《标题A》...

【写手】第 1 次调用 (executor迭代 3)
输出：创作《标题B》...  ← 问题：创作了新内容

【写手】第 1 次调用 (executor迭代 4)
输出：创作《标题C》...  ← 问题：又创作了新内容
```

**诊断**：
- 检查 `[AGENT-DEBUG] work_product: 0 chars` ← 说明work_product没有传递
- 或者Agent输出中没有提到"之前的工作"

#### 模式2：输出截断

```
【写手】第 1 次调用 (executor迭代 2)
输出：...内容...
（没有ACTION或TASK_COMPLETED）

[EXECUTOR-DEBUG] action.type=ActionType.CONTINUE  ← 问题：被识别为CONTINUE

【写手】第 1 次调用 (executor迭代 3)
输出：...内容...
（继续输出，但仍然没有ACTION）
```

**诊断**：
- 输出字符数接近max_tokens
- 输出中没有ACTION或TASK_COMPLETED标记

#### 模式3：子任务权限错误

```
[DEBUG] call_agent: task=审查员, is_root_workflow=False, target=写手
[DEBUG] Non-root task 审查员 tried to call 写手
[DEBUG] Subtasks can only TASK_COMPLETED. Treating as completion.
```

**诊断**：
- 这是正常的权限控制
- 如果不希望这样，应该将审查员设为线性Stage而不是子任务

---

## 详细排查步骤

### 场景1：Agent不按预期工作

#### 步骤1：检查Agent收到的输入

在Agent的ainvoke中添加：

```python
print(f"\n[DEBUG] Agent收到的state:")
print(f"  total_invocation_count: {total_invocation_count}")
print(f"  work_product: {len(work_product) if work_product else 0} chars")
print(f"  total_result: {len(total_result) if total_result else 0} chars")
print(f"  subtask_results: {len(subtask_results)} items")

print(f"\n[DEBUG] 构建的user_message:")
print(user_message[:500])
```

#### 步骤2：检查Agent的输出

```python
print(f"\n[DEBUG] Agent的完整输出:")
print(content)

# 检查是否包含关键标记
if "WORK_PRODUCT:" in content:
    print("[DEBUG] ✓ 包含WORK_PRODUCT标记")
if "ACTION:" in content:
    print("[DEBUG] ✓ 包含ACTION标记")
if "TASK_COMPLETED" in content:
    print("[DEBUG] ✓ 包含TASK_COMPLETED标记")
```

#### 步骤3：检查Executor的提取

在executor_async.py中检查：

```python
print(f"[DEBUG] 原始输出长度: {len(output)}")
print(f"[DEBUG] WORK_PRODUCT匹配: {work_product_match is not None}")
if work_product_match:
    print(f"[DEBUG] 提取的内容长度: {len(extracted_work)}")
```

#### 步骤4：检查Scheduler的同步

在scheduler_async.py中检查：

```python
print(f"[DEBUG] task.work_product: {hasattr(task, 'work_product')}")
if hasattr(task, 'work_product'):
    print(f"[DEBUG] work_product长度: {len(task.work_product)}")
print(f"[DEBUG] state['work_product']: {'work_product' in task.state}")
if 'work_product' in task.state:
    print(f"[DEBUG] state work_product长度: {len(task.state['work_product'])}")
```

#### 步骤5：检查LinearWorkflowManager的更新

在linear_workflow.py中检查：

```python
print(f"[DEBUG] root_task.work_product存在: {hasattr(root_task, 'work_product')}")
if hasattr(root_task, 'work_product') and root_task.work_product:
    print(f"[DEBUG] 更新total_result: {len(root_task.work_product)} chars")
```

---

### 场景2：工作流执行失败

#### 步骤1：检查错误信息

```python
if result.get('status') != 'completed':
    print(f"[ERROR] 工作流失败")
    print(f"  状态: {result.get('status')}")
    print(f"  原因: {result.get('reason')}")
    print(f"  失败的Stage: {result.get('failed_stage')}")
```

#### 步骤2：检查异常堆栈

```python
except Exception as e:
    print(f"\n执行出错: {e}")
    import traceback
    traceback.print_exc()
```

#### 步骤3：检查超时

```python
# 检查是否超时
if result.get('status') == 'timeout':
    print(f"[ERROR] 超时")
    print(f"  迭代次数: {result.get('iterations')}")
    print(f"  超时时间: {timeout}秒")
```

---

## 修复方案

### 修复1：Agent重复创作

**问题定位**：
- work_product没有传递给Agent

**修复代码**：

```python
# 在_build_user_message中
def _build_user_message(..., work_product, ...):
    message = f"【当前状态】这是你的第 {total_invocation_count} 次调用。\n\n"

    # 优先显示work_product
    if work_product:
        message += "【你之前的工作成果】\n"
        message += f"{work_product}\n\n"
        message += "注意：如果收到反馈，请在此基础上修改，不要重新创作。\n\n"
```

**修复Prompt**：

```python
PROMPT = """
【工作流程】
1. 如果是第1次调用：创作完整内容，使用 WORK_PRODUCT: 标记
2. 如果看到【你之前的工作成果】：
   - 说明你已经创作过了
   - 根据反馈修改，不要重新创作
   - 更新 WORK_PRODUCT
"""
```

### 修复2：最终输出错误

**问题定位**：
- total_result被非创作型Agent更新

**修复代码**：

```python
# 在LinearWorkflowManager中
# 只有当Stage输出work_product时，才更新total_result
if hasattr(root_task, 'work_product') and root_task.work_product:
    total_result = root_task.work_product
    print(f"[Stage {agent_name}] Updated total_result: {len(total_result)} chars")
else:
    print(f"[Stage {agent_name}] No work_product, total_result unchanged")
```

**修复Prompt**：

```python
# 审查型Agent的Prompt中不要提WORK_PRODUCT
# 只输出反馈，然后TASK_COMPLETED
```

### 修复3：输出截断

**问题定位**：
- max_tokens太小

**修复代码**：

```python
response = await asyncio.to_thread(
    self.client.messages.create,
    model=self.model,
    max_tokens=16000,  # 增加到16000
    ...
)
```

### 修复4：sys import错误

**问题定位**：
- 在import之前使用了sys

**修复代码**：

```python
# 在使用sys之前import
import sys
sys.stderr.write(...)
```

### 修复5：work_product同步

**问题定位**：
- 子任务的work_product没有同步到父任务

**修复代码**：

```python
# 在wait_children阶段
if hasattr(latest_child, 'work_product') and latest_child.work_product:
    task.state["work_product"] = latest_child.work_product
    task.work_product = latest_child.work_product
    print(f"[DEBUG] Synced work_product from child: {len(latest_child.work_product)} chars")
```

---

## 预防措施

### 1. Prompt设计检查清单

在编写Prompt前，确认：

- [ ] 角色定位清晰（不要让Agent觉得在"假装"）
- [ ] 任务描述明确
- [ ] 工作流程详细（包括第1次和后续调用的不同行为）
- [ ] 动作格式说明（WORK_PRODUCT、ACTION、TASK_COMPLETED）
- [ ] 完成条件明确（避免无限循环）
- [ ] 避免重复创作的提示

### 2. 代码实现检查清单

在实现Agent类前，确认：

- [ ] ainvoke正确提取state中的所有字段
- [ ] _build_user_message优先显示work_product
- [ ] max_tokens足够大（建议16000）
- [ ] 有完整的错误处理
- [ ] 有调试日志输出

### 3. 工作流设计检查清单

在设计工作流前，确认：

- [ ] 明确任务目标和最终产出
- [ ] Stage划分合理（每个Stage有明确职责）
- [ ] 创作型Agent和审查型Agent区分清楚
- [ ] 只有创作型Agent标记WORK_PRODUCT
- [ ] 最后一个Stage不一定产出最终结果

---

## 调试工具

### 1. 启用详细日志

```python
import sys

# 在关键位置添加
sys.stderr.write(f"[DEBUG] 变量名: {值}\n")
sys.stderr.flush()
```

### 2. 保存中间结果

```python
# 在每个Stage完成后保存
with open(f"stage_{stage_idx}_{agent_name}.txt", 'w', encoding='utf-8') as f:
    f.write(f"work_product: {root_task.work_product}\n")
    f.write(f"last_output: {root_task.last_output}\n")
```

### 3. 可视化任务树

```python
def print_task_tree(task, indent=0):
    print("  " * indent + f"- {task.agent_name} (status={task.status})")
    for child in task.children:
        print_task_tree(child, indent + 1)

print_task_tree(scheduler.task_tree)
```

---

## 总结

遵循这个故障排查指南，你可以快速定位和解决任何问题，确保LangGraph Agent Team架构稳定可靠地运行！

**关键原则**：
1. 先看日志，理解执行流程
2. 检查关键变量，确认数据流转
3. 验证Prompt设计，确保Agent理解任务
4. 逐步排查，不要盲目修改
5. 修复后回归测试，确保没有引入新问题
