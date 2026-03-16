# 问题修复总结

## 发现的问题

### 1. 写手输出不完整且没有触发续写
- **现象**: 写手的输出在第12行被截断，没有包含 `TASK_COMPLETED_MARKER`
- **原因**: callback 机制可能不稳定，或者续写逻辑中的异常被静默处理
- **修复**:
  - 添加了详细的日志输出，追踪续写检查过程
  - 在续写失败时打印完整的异常堆栈

### 2. 审查员提出问题后没有召回写手修改
- **现象**: 审查员指出大纲不完整需要修改，但工作流直接进入下一个角色
- **原因**: 当前是纯顺序工作流（Sequential），没有反馈循环机制
- **修复**: 创建了新的 `IterativeWorkflow` 类，实现审查-修改循环

### 3. Memory API 验证错误
- **现象**: `MemoryAnalysis` 验证失败，LLM 返回了 schema 之外的字段
- **原因**: 代码混淆了 CrewAI 的 `Memory` 对象和自定义的 `TeamMemory` 类
- **修复**: 修改代码使用正确的 `TeamMemory` 实例

## 修复的文件

### 1. `crewai_manager.py`
- 修复了 Memory 调用错误（第575-591行）
- 添加了续写检查的详细日志（第477-480行）
- 添加了续写失败时的异常堆栈打印（第515-517行）

### 2. `iterative_workflow.py` (新文件)
实现了迭代式工作流，支持：
- 写手创作 → 审查员审查 → 如有问题返回写手修改
- 最多支持 N 轮迭代（默认3轮）
- 每个 Agent 的输出都支持自动续写
- 审查通过后才进入读者反馈环节

### 3. `app.py`
- 集成了 `IterativeWorkflow`
- 修改了任务分配 API，支持选择工作流类型：
  - `use_iterative=false`: 使用原有的顺序工作流
  - `use_iterative=true`: 使用新的迭代工作流（带审查-修改循环）
- 添加了任务进度查询 API

### 4. `test_iterative_workflow.py` (新文件)
测试脚本，用于验证迭代工作流的功能

## 使用方法

### 方式1: 通过 API 使用迭代工作流

```bash
curl -X POST http://localhost:5000/api/crewai/teams/{team_id}/tasks \
  -H "Content-Type: application/json" \
  -d '{
    "description": "创作小说大纲",
    "expected_output": "完整大纲",
    "use_iterative": true,
    "max_iterations": 3
  }'
```

### 方式2: 直接运行测试脚本

```bash
cd F:\AgentTeams\multi-team-office\backend
python test_iterative_workflow.py
```

## 工作流对比

### 原有顺序工作流
```
写手 → 审查员1 → 审查员2 → 读者
(一次性执行，无反馈)
```

### 新的迭代工作流
```
第1轮: 写手创作 → 审查员1审查 → 审查员2审查 → 检查是否通过
  ↓ (未通过)
第2轮: 写手修改 → 审查员1审查 → 审查员2审查 → 检查是否通过
  ↓ (未通过)
第3轮: 写手修改 → 审查员1审查 → 审查员2审查 → 检查是否通过
  ↓ (通过)
读者反馈
```

## 注意事项

1. 迭代工作流需要团队至少有4个角色：写手、审查员1、审查员2、读者
2. 审查员需要在审查通过时明确说明"审查通过"等关键词
3. 每个 Agent 完成工作后应该输出 `TASK_COMPLETED_MARKER` 标记
4. 迭代工作流会消耗更多 API 调用，建议合理设置 `max_iterations`
