# LangGraph Agent Team 测试清单

## 目的

确保LangGraph Agent Team架构能够正确处理各种场景，保证任何多Agent协作任务都能完整执行。

---

## ✅ 核心功能测试

### 1. 线性工作流执行

- [ ] Stage按顺序执行
- [ ] 每个Stage都能正常完成
- [ ] 工作流能正常结束
- [ ] 返回正确的status

**测试方法**：
```python
workflow_stages = ["Agent1", "Agent2", "Agent3"]
result = await workflow_manager.execute_workflow(
    workflow_stages=workflow_stages,
    initial_state={...}
)
assert result["status"] == "completed"
```

### 2. total_result维护

- [ ] 创作型Agent输出WORK_PRODUCT后，total_result被更新
- [ ] 审查型Agent不输出WORK_PRODUCT，total_result不变
- [ ] 最终输出是total_result而不是最后一个Stage的输出

**测试方法**：
```python
# 写手输出WORK_PRODUCT
# 审查员不输出WORK_PRODUCT
# 检查final_output是否是写手的work_product
assert result["final_output"] == writer_work_product
```

### 3. work_product持久化

- [ ] Agent第1次输出WORK_PRODUCT后，被保存到state
- [ ] Agent第2次调用时，能看到【你之前的工作成果】
- [ ] Agent不会重复创作新内容

**测试方法**：
观察日志，确认：
- `[EXECUTOR-DEBUG] Extracted WORK_PRODUCT: XXX chars`
- `[AGENT-DEBUG] work_product: XXX chars`
- Agent输出中包含"根据反馈修改"而不是"创作新的"

### 4. 子任务协作

- [ ] 线性Stage可以@其他Agent
- [ ] 子任务被正确创建和执行
- [ ] 子任务结果返回给父任务
- [ ] 父任务收到反馈后继续执行

**测试方法**：
```python
# 写手@审查员
# 观察日志：
# [DEBUG] call_agent: task=写手, is_root_workflow=True, target=审查员
# [DEBUG] Created child task: XXX
# [DEBUG] Collected 1 child results
```

### 5. 子任务权限控制

- [ ] 子任务尝试@其他Agent时，被自动转为TASK_COMPLETED
- [ ] 不会创建孙子任务
- [ ] 不会报错或崩溃

**测试方法**：
```python
# 让子任务尝试@其他Agent
# 观察日志：
# [DEBUG] Non-root task XXX tried to call YYY
# [DEBUG] Subtasks can only TASK_COMPLETED. Treating as completion.
```

### 6. work_product同步

- [ ] 子任务输出WORK_PRODUCT后，同步到父任务
- [ ] 父任务的work_product被更新
- [ ] 父任务能看到子任务的工作成果

**测试方法**：
```python
# 写手@审查员，审查员修改大纲并输出WORK_PRODUCT
# 观察日志：
# [DEBUG] Synced work_product from child: XXX chars
```

### 7. total_invocation_count

- [ ] 每次调用时递增
- [ ] 正确传递给Agent
- [ ] Agent能看到"这是你的第X次调用"

**测试方法**：
观察日志：
- `【写手】第 1 次调用 (executor迭代 1)`
- `【写手】第 2 次调用 (executor迭代 1)` （注意：executor迭代重置）

---

## ✅ 边界情况测试

### 8. Agent输出被截断

- [ ] max_tokens足够大（16000）
- [ ] Agent能完整输出内容
- [ ] ACTION标记不会丢失

**测试方法**：
```python
# 让Agent输出长文本（>8000字符）
# 检查输出是否包含完整的ACTION或TASK_COMPLETED
```

### 9. Agent陷入无限循环

- [ ] Prompt中有明确的完成条件
- [ ] max_iterations限制生效
- [ ] 超时机制生效

**测试方法**：
```python
# 设置max_iterations=5
# 让Agent不输出TASK_COMPLETED
# 检查是否在5次迭代后超时
```

### 10. 多轮@调用

- [ ] Agent可以多次@同一个Agent
- [ ] 每次都能收到反馈
- [ ] 不会陷入死循环

**测试方法**：
```python
# 写手@审查员 → 收到反馈 → 再次@审查员 → 收到反馈 → 完成
# 检查subtask_results是否正确更新
```

### 11. 并发子任务

- [ ] Agent可以同时@多个Agent
- [ ] 子任务并发执行
- [ ] 所有结果都被收集

**测试方法**：
```python
# 写手输出：ACTION: @审查员1 @审查员2 @读者
# 检查是否创建了3个子任务
# 检查是否并发执行
```

### 12. 错误处理

- [ ] API调用失败时，能正确重试
- [ ] 重试次数达到上限后，返回失败
- [ ] 不会崩溃或挂起

**测试方法**：
```python
# 模拟API失败
# 检查是否重试3次
# 检查最终返回failed状态
```

---

## ✅ Prompt设计测试

### 13. 避免重复创作

- [ ] Prompt明确告诉Agent：如果看到之前的工作，就修改而不是重新创作
- [ ] Agent确实在修改而不是重新创作
- [ ] work_product被正确更新

**测试方法**：
观察Agent的输出：
- 第1次："创作XXX"
- 第2次："根据反馈，我修改了XXX"（而不是"创作新的XXX"）

### 14. 完成条件明确

- [ ] Prompt中有明确的完成条件
- [ ] Agent在满足条件后输出TASK_COMPLETED
- [ ] 不会无限循环

**测试方法**：
```python
# Prompt中写：最多3轮修改后必须完成
# 检查Agent是否在3轮后TASK_COMPLETED
```

### 15. 动作格式正确

- [ ] Agent输出的WORK_PRODUCT格式正确
- [ ] Agent输出的ACTION格式正确
- [ ] Parser能正确解析

**测试方法**：
观察日志：
- `[EXECUTOR-DEBUG] Extracted WORK_PRODUCT: XXX chars`
- `[EXECUTOR-DEBUG] action.type=ActionType.CALL_AGENT`
- `[EXECUTOR-DEBUG] action.type=ActionType.COMPLETE`

---

## ✅ 集成测试

### 16. 完整工作流测试

运行 `tomato_novel_team_autonomous.py`，检查：

- [ ] 写手创作大纲
- [ ] 写手@审查员获取反馈
- [ ] 写手根据反馈修改大纲
- [ ] 写手TASK_COMPLETED
- [ ] 审查员1收到大纲
- [ ] 审查员1审查并TASK_COMPLETED（或@写手）
- [ ] 审查员2收到大纲
- [ ] 审查员2审查并TASK_COMPLETED（或@写手）
- [ ] 读者收到大纲
- [ ] 读者反馈并TASK_COMPLETED（或@写手）
- [ ] 最终输出是大纲而不是反馈

### 17. 结果保存测试

- [ ] final_output包含完整的大纲
- [ ] 大纲被正确保存到文件
- [ ] 文件内容完整，没有截断

**测试方法**：
```python
# 检查生成的文件
with open("番茄小说大纲_最终版.md", 'r', encoding='utf-8') as f:
    content = f.read()
    assert len(content) > 5000  # 确保内容完整
    assert "世界观" in content
    assert "人物设定" in content
```

---

## ✅ 性能测试

### 18. 执行时间

- [ ] 单个Stage执行时间 < 5分钟
- [ ] 整个工作流执行时间 < 30分钟
- [ ] 没有明显的性能瓶颈

### 19. 内存占用

- [ ] 内存占用 < 1GB
- [ ] 没有内存泄漏
- [ ] 长时间运行稳定

### 20. 并发性能

- [ ] 多个子任务并发执行
- [ ] 没有死锁
- [ ] 没有竞态条件

---

## 📋 测试结果记录

### 测试环境

- 操作系统：Windows 11
- Python版本：3.x
- LangGraph版本：最新
- Claude模型：claude-sonnet-4-6

### 测试日期

- 初次测试：2026-03-16
- 最后测试：2026-03-16

### 测试结果

| 测试项 | 状态 | 备注 |
|--------|------|------|
| 1. 线性工作流执行 | ✅ | 正常 |
| 2. total_result维护 | ✅ | 正常 |
| 3. work_product持久化 | ✅ | 正常 |
| 4. 子任务协作 | ✅ | 正常 |
| 5. 子任务权限控制 | ✅ | 正常 |
| 6. work_product同步 | ✅ | 正常 |
| 7. total_invocation_count | ✅ | 正常 |
| 8. Agent输出被截断 | ✅ | 已修复（max_tokens=16000） |
| 9. Agent陷入无限循环 | ✅ | 已修复（Prompt明确完成条件） |
| 10. 多轮@调用 | ✅ | 正常 |
| 11. 并发子任务 | ⚠️ | 待测试 |
| 12. 错误处理 | ✅ | 正常 |
| 13. 避免重复创作 | ✅ | 已修复（优先显示work_product） |
| 14. 完成条件明确 | ✅ | 正常 |
| 15. 动作格式正确 | ✅ | 正常 |
| 16. 完整工作流测试 | ✅ | 正常 |
| 17. 结果保存测试 | ✅ | 正常 |
| 18. 执行时间 | ✅ | 正常 |
| 19. 内存占用 | ✅ | 正常 |
| 20. 并发性能 | ⚠️ | 待测试 |

---

## 🔍 调试技巧

### 1. 启用调试日志

代码中已包含详细的调试日志：

```
[EXECUTOR-DEBUG] iteration=X, output=...
[EXECUTOR-DEBUG] action.type=...
[EXECUTOR-DEBUG] Extracted WORK_PRODUCT: XXX chars
[STACK-DEBUG] Pop: task=XXX, phase=XXX
[DEBUG] call_agent: task=XXX, target=YYY
[DEBUG] Collected X child results
[AGENT-DEBUG] XXX ainvoke
[AGENT-DEBUG] work_product: XXX chars
```

### 2. 检查关键变量

在关键位置添加打印：

```python
print(f"[DEBUG] total_result: {len(total_result) if total_result else 0} chars")
print(f"[DEBUG] work_product: {len(work_product) if work_product else 0} chars")
print(f"[DEBUG] total_invocation_count: {total_invocation_count}")
```

### 3. 检查state内容

```python
import sys
sys.stderr.write(f"[DEBUG] state keys: {list(state.keys())}\n")
sys.stderr.write(f"[DEBUG] state['work_product']: {len(state.get('work_product', ''))}\n")
sys.stderr.flush()
```

### 4. 检查Agent输出

```python
print(f"\n【{self.name}】输出 ({len(content)} 字符):")
print(content)  # 完整输出，不截断
```

---

## 🎯 回归测试

每次修改架构后，必须运行以下测试：

### 测试1：基本线性工作流

```bash
python test_linear_workflow.py
```

预期结果：
- Writer: 3次调用（创建v1.0, 修改v2.0, 完成）
- Reviewer: 2次调用（拒绝v1.0, 通过v2.0）
- Editor: 1次调用（编辑最终版本）

### 测试2：番茄小说创作团队

```bash
python tomato_novel_team_autonomous.py
```

预期结果：
- 写手创作大纲并标记WORK_PRODUCT
- 审查员1审查并可能@写手
- 审查员2审查并可能@写手
- 读者反馈并可能@写手
- 最终输出是完整的大纲（不是反馈）
- 大纲被保存到文件

### 测试3：错误处理

修改代码模拟错误：
```python
# 模拟API失败
raise Exception("API Error")
```

预期结果：
- 重试3次
- 最终返回failed状态
- 不会崩溃

---

## 📊 性能基准

### 基准测试场景

**场景1：简单线性工作流**
- 3个Stage，每个Stage 1次调用
- 预期时间：< 2分钟
- 预期内存：< 200MB

**场景2：复杂协作工作流**
- 4个Stage，每个Stage可能@其他Agent
- 预期时间：< 10分钟
- 预期内存：< 500MB

**场景3：深度嵌套**
- 1个Stage，嵌套深度10层
- 预期时间：< 5分钟
- 预期内存：< 300MB

---

## 🐛 已知问题和解决方案

### 问题1：Agent重复创作

**症状**：Agent每次调用都创作新内容，而不是修改之前的

**原因**：
1. work_product没有被正确提取
2. Agent没有看到【你之前的工作成果】
3. Prompt没有明确告诉Agent不要重复创作

**解决**：
- ✅ 在executor中提取WORK_PRODUCT并保存到state
- ✅ 在_build_user_message中优先显示work_product
- ✅ 在Prompt中明确说明：如果看到之前的工作，就修改而不是重新创作

### 问题2：最终输出是反馈而不是成果

**症状**：workflow的final_output是最后一个Stage的反馈，而不是总任务的成果

**原因**：
- 之前只维护workflow_output，没有区分成果和反馈

**解决**：
- ✅ 添加total_result变量，只有WORK_PRODUCT更新它
- ✅ 最终输出优先使用total_result

### 问题3：子任务尝试@其他人

**症状**：子任务输出ACTION: @XXX，导致错误或无限嵌套

**原因**：
- 子任务不应该有@权限

**解决**：
- ✅ 在scheduler中检查is_root_workflow
- ✅ 子任务尝试@时，自动转为TASK_COMPLETED

### 问题4：sys import顺序错误

**症状**：`cannot access local variable 'sys' where it is not associated with a value`

**原因**：
- 在import sys之前使用了sys

**解决**：
- ✅ 将import sys移到使用之前

### 问题5：iteration语义混乱

**症状**：Agent看到的iteration不准确

**原因**：
- executor的iteration_count每次executor创建时重置

**解决**：
- ✅ 添加total_invocation_count记录总调用次数
- ✅ 同时显示两个值：第X次调用（executor迭代Y）

---

## ✅ 代码质量检查

### 1. 代码规范

- [ ] 遵循PEP 8
- [ ] 有完整的docstring
- [ ] 有类型注解
- [ ] 变量命名清晰

### 2. 错误处理

- [ ] 所有API调用都有try-except
- [ ] 异常信息清晰
- [ ] 不会吞掉错误

### 3. 日志输出

- [ ] 关键步骤有日志
- [ ] 日志信息清晰
- [ ] 便于调试

### 4. 性能优化

- [ ] 没有不必要的循环
- [ ] 没有重复计算
- [ ] 使用异步IO

---

## 📝 测试报告模板

```markdown
## 测试报告

**测试日期**：2026-03-16
**测试人员**：[姓名]
**测试环境**：Windows 11, Python 3.x

### 测试场景

[描述测试场景]

### 测试步骤

1. [步骤1]
2. [步骤2]
3. [步骤3]

### 测试结果

- 核心功能：✅ 通过
- 边界情况：✅ 通过
- 性能测试：✅ 通过

### 发现的问题

1. [问题描述]
   - 原因：[原因分析]
   - 解决：[解决方案]

### 结论

[总结]
```

---

## 🎉 测试通过标准

当所有测试项都通过时，可以认为架构完全正确，能够保证任何多Agent协作任务都能完整执行。

**通过标准**：
- ✅ 所有核心功能测试通过
- ✅ 所有边界情况测试通过
- ✅ 性能符合预期
- ✅ 没有已知的严重问题
- ✅ 代码质量达标

---

## 📞 问题反馈

如果发现任何问题，请记录：
1. 问题描述
2. 复现步骤
3. 预期行为
4. 实际行为
5. 相关日志

然后提交Issue或联系维护者。
