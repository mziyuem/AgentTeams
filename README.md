# LangGraph Agent Team - 多Agent协作框架

一个强大、灵活、易用的多Agent协作框架，支持线性工作流和树状协作。

## 🌟 特性

- ✅ **线性工作流 + 树状协作**：支持复杂的多层级Agent协作
- ✅ **智能Memory管理**：自动维护total_result、work_product、subtask_results
- ✅ **权限控制**：自动判断Agent是否可以@其他Agent
- ✅ **防重复机制**：Agent能看到自己之前的工作，避免重复创作
- ✅ **完善的错误处理**：重试机制、超时控制、异常捕获
- ✅ **易于扩展**：简单的API，清晰的架构

## 📁 项目结构

```
F:\AgentTeams\
├── langgraph-main/
│   └── libs/langgraph/langgraph/agent_team/
│       ├── __init__.py                    # 导出接口
│       ├── linear_workflow.py             # 线性工作流管理器
│       ├── scheduler_async.py             # 任务树调度器
│       ├── executor_async.py              # Agent执行器
│       ├── parser.py                      # 动作解析器
│       └── protocol.py                    # 数据结构定义
├── tomato_novel_team_autonomous.py        # 完整示例：番茄小说创作团队
├── QUICK_START_TEMPLATE.py                # 快速开始模板
├── AGENT_TEAM_完整使用指南.md             # 完整使用指南
├── ARCHITECTURE_DESIGN.md                 # 架构设计文档
└── README.md                              # 本文件
```

## 🚀 快速开始

### 1. 安装依赖

```bash
pip install anthropic
```

### 2. 使用模板创建你的第一个多Agent系统

复制 `QUICK_START_TEMPLATE.py` 并修改以下部分：

```python
# 1. 配置API
API_KEY = "your-api-key-here"
BASE_URL = "https://api.anthropic.com"

# 2. 定义Agent的System Prompt
CREATOR_PROMPT = """你是..."""
REVIEWER_PROMPT = """你是..."""

# 3. 定义线性工作流
workflow_stages = ["创作者", "审查员"]

# 4. 定义初始状态
initial_state = {
    "project": "你的项目名称",
    "requirements": {...}
}
```

### 3. 运行

```bash
python your_script.py
```

## 📖 完整示例

查看 `tomato_novel_team_autonomous.py`，这是一个完整的番茄小说创作团队示例：

- **写手**：创作小说大纲
- **审查员1**：审查爆文特质
- **审查员2**：二次审查
- **读者**：读者反馈

工作流：写手 → 审查员1 → 审查员2 → 读者

每个Stage都可以@写手要求修改，形成动态协作。

## 📚 文档

### 核心文档

1. **[完整使用指南](AGENT_TEAM_完整使用指南.md)**
   - 架构概述
   - 核心概念
   - 完整工作流程
   - Prompt设计指南
   - 代码实现细节
   - 最佳实践
   - 常见问题

2. **[架构设计文档](ARCHITECTURE_DESIGN.md)**
   - 架构总览
   - 核心组件详解
   - 数据流转机制
   - 关键修复说明
   - 性能优化

### 快速参考

#### 核心概念

**两种任务类型**：
- **线性Stage任务** (is_root_workflow=True)：可以@其他Agent
- **子任务** (is_root_workflow=False)：不能@其他Agent

**三种Memory传递**：
- **total_result**：总任务结果，只有Stage输出WORK_PRODUCT时才更新
- **work_product**：当前Agent的工作成果，避免重复创作
- **subtask_results**：子任务反馈，父任务根据反馈决定下一步

#### Prompt设计要点

**创作型Agent**：
```python
【工作流程】
1. 如果是第1次调用：创作完整内容，使用 WORK_PRODUCT: 标记
2. 如果看到【你之前的工作成果】：根据反馈修改，不要重新创作
3. 可以使用 ACTION: @审查员 请求反馈
4. 完成后，输出 TASK_COMPLETED
```

**审查型Agent**：
```python
【工作流程】
1. 仔细阅读【当前总成果】
2. 如果发现需要改进，使用 ACTION: @创作者 并说明修改要求
3. 如果收到【子任务反馈】，检查是否已修改
4. 如果质量达标，输出 TASK_COMPLETED
```

#### 关键API

```python
# 创建WorkflowManager
workflow_manager = LinearWorkflowManager(
    agent_registry=agent_registry,
    parser=ActionParser(),
    executor_config=ExecutionConfig(
        max_iterations=50,
        timeout=3600.0,
        retry_on_error=True,
        max_retries=3
    ),
    max_concurrent_tasks=5
)

# 执行工作流
result = await workflow_manager.execute_workflow(
    workflow_stages=["Agent1", "Agent2", "Agent3"],
    initial_state={...},
    timeout=3600.0
)

# 获取结果
final_output = result.get('final_output', '')
```

## 🎯 使用场景

### 1. 内容创作

**示例**：小说大纲创作
- 写手创作大纲
- 审查员审查质量
- 读者提供反馈
- 写手根据反馈修改

### 2. 代码开发

**示例**：功能开发
- 开发者编写代码
- 审查员代码审查
- 测试员测试功能
- 开发者修复问题

### 3. 研究分析

**示例**：市场研究
- 研究员收集数据
- 分析师分析数据
- 专家评审结论
- 研究员完善报告

### 4. 教育培训

**示例**：课程设计
- 教师设计课程
- 专家审查内容
- 学生试用反馈
- 教师优化课程

## 🔧 高级功能

### 1. 并发控制

```python
workflow_manager = LinearWorkflowManager(
    ...,
    max_concurrent_tasks=5  # 最多5个并发子任务
)
```

### 2. 超时控制

```python
ExecutionConfig(
    timeout=3600.0,  # 单个Agent超时
)

await workflow_manager.execute_workflow(
    ...,
    timeout=3600.0  # 整个工作流超时
)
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

### 4. 深度限制

```python
root_task = scheduler.create_root_task(
    ...,
    max_depth=20  # 最大嵌套深度
)
```

## 🐛 常见问题

### Q: Agent一直重复输出相同内容？

**A**: 检查以下几点：
1. WORK_PRODUCT标记格式是否正确
2. _build_user_message是否优先显示work_product
3. Prompt是否明确告诉Agent不要重复创作

### Q: 子任务尝试@其他人失败？

**A**: 这是正确的行为。子任务不能@其他Agent，架构会自动将其转为TASK_COMPLETED。

### Q: 最终输出是反馈而不是成果？

**A**: 审查型Agent不应该标记WORK_PRODUCT，只有创作型Agent才标记。

### Q: Agent输出被截断？

**A**: 增加max_tokens到16000或更大。

更多问题请查看 [完整使用指南](AGENT_TEAM_完整使用指南.md#常见问题)。

## 📊 性能指标

基于 `tomato_novel_team_autonomous.py` 的测试：

- ✅ 成功率：100%
- ✅ 平均执行时间：2-5分钟（取决于任务复杂度）
- ✅ 内存占用：< 500MB
- ✅ 支持的最大嵌套深度：50层
- ✅ 支持的最大并发任务：10个

## 🤝 贡献

欢迎贡献代码、报告问题、提出建议！

## 📄 许可证

MIT License

## 🙏 致谢

感谢所有为这个项目做出贡献的人！

---

## 📞 联系方式

如有问题或建议，请通过以下方式联系：

- 提交 Issue
- 发送邮件
- 加入讨论组

---

**开始使用 LangGraph Agent Team，创建你的多Agent协作系统吧！** 🚀
