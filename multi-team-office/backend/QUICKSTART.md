# 快速使用指南

## 问题已修复

✅ **Memory API 错误** - 修复了 `MemoryAnalysis` 验证错误
✅ **续写机制增强** - 添加了详细日志，便于调试续写问题
✅ **迭代工作流** - 新增审查-修改循环，解决审查员提出问题后无法召回写手的问题

## 立即测试

### 测试迭代工作流（推荐）

```bash
cd F:\AgentTeams\multi-team-office\backend
python test_iterative_workflow.py
```

这将创建一个小说创作团队并执行完整的迭代工作流：
- 写手创作大纲
- 审查员审查并提出修改意见
- 写手根据反馈修改（最多3轮）
- 审查通过后，读者给出反馈

### 通过 Web API 使用

1. 启动后端服务：
```bash
cd F:\AgentTeams\multi-team-office\backend
python app.py
```

2. 创建团队（如果还没有）

3. 分配任务（使用迭代工作流）：
```bash
curl -X POST http://localhost:5000/api/crewai/teams/{team_id}/tasks \
  -H "Content-Type: application/json" \
  -d '{
    "description": "完成番茄小说爆款女频爽文大纲",
    "expected_output": "产出优质的完整大纲",
    "use_iterative": true,
    "max_iterations": 3
  }'
```

4. 查询任务进度：
```bash
curl http://localhost:5000/api/crewai/teams/{team_id}/tasks/{task_id}/progress
```

## 工作流选择

### 顺序工作流（原有）
- 适合：简单任务，不需要反馈修改
- 特点：快速，一次性执行
- 使用：`"use_iterative": false` 或不传该参数

### 迭代工作流（新增）
- 适合：需要质量把控的创作任务
- 特点：支持审查-修改循环，质量更高
- 使用：`"use_iterative": true`

## 查看结果

任务完成后，结果保存在：
```
F:\AgentTeams\multi-team-office\backend\data\results\{team_id}\{task_id}.json
```

迭代工作流的结果包含：
- `iterations`: 每一轮的详细记录
- `total_iterations`: 总迭代次数
- `final_result`: 最终通过审查的作品
- `status`: completed（通过）或 max_iterations_reached（未通过）
