# CrewAI 系统测试指南

## 1. 验证 CrewAI 已正确安装

系统已安装真实的 CrewAI：
- 从源码安装：`F:\AgentTeams\crewAI-main\lib\crewai`
- 使用真实的类：Agent, Task, Crew, Process
- 已安装 anthropic 包支持

## 2. 创建团队（通过 Web 界面）

1. 访问：http://localhost:5000
2. 点击"创建新团队"按钮
3. 填写团队信息：
   - 团队名称：例如"开发团队"
   - 添加成员（至少2个）：
     - 成员1：角色=产品经理，目标=分析需求并制定方案
     - 成员2：角色=开发工程师，目标=实现产品功能
4. 点击"创建团队"

## 3. 查看团队（验证 CrewAI 创建成功）

创建成功后：
- 左侧会显示团队列表
- 点击团队名称，右侧会显示：
  - 房间背景图（来自 assets/rooms）
  - Agent 角色图标（来自 assets/characters）
  - 每个 Agent 的名称和状态

## 4. 分配任务（执行真实 AI 任务）

### 方法1：通过 Web 界面（需要添加任务表单）

目前 Web 界面还没有任务分配表单，使用方法2。

### 方法2：通过 API 测试

```bash
# 获取团队列表，找到 team_id
curl http://localhost:5000/api/teams

# 分配任务（替换 TEAM_ID）
curl -X POST http://localhost:5000/api/teams/TEAM_ID/tasks \
  -H "Content-Type: application/json" \
  -d '{
    "description": "设计一个在线购物网站的用户注册流程",
    "expected_output": "完整的用户注册流程设计方案，包括页面流程图和功能说明"
  }'
```

### 方法3：使用 Python 脚本

```python
import requests

# 获取团队ID
teams = requests.get('http://localhost:5000/api/teams').json()
team_id = teams['teams'][0]['team_id']

# 分配任务
result = requests.post(
    f'http://localhost:5000/api/teams/{team_id}/tasks',
    json={
        'description': '设计一个在线购物网站的用户注册流程',
        'expected_output': '完整的用户注册流程设计方案'
    }
).json()

print(result)
```

## 5. 验证这是真实的 CrewAI

### 检查点1：查看后端日志
当分配任务时，你会看到：
- CrewAI 的执行日志
- Agent 之间的对话
- 任务执行过程
- LLM API 调用

### 检查点2：查看代码
```python
# backend/crew_manager.py 第141-148行
agent = Agent(
    role=config['role'],
    goal=config['goal'],
    backstory=backstory,
    verbose=verbose,
    allow_delegation=config.get('allow_delegation', True),
    tools=config.get('tools', []),
    llm="anthropic/claude-opus-4-6"  # 使用真实 LLM
)
```

### 检查点3：查看导入
```python
# backend/crew_manager.py 第18行
from crewai import Agent, Task, Crew, Process
```

这些是真实的 CrewAI 类，不是简化版本。

## 6. 任务执行流程

当你分配任务后，CrewAI 会：

1. **创建任务链**：根据 Agent 数量自动分解任务
   - 第一个 Agent：分析和规划
   - 中间 Agents：执行具体工作
   - 最后一个 Agent：审查和总结

2. **顺序执行**：
   - Agent 1 完成 → Agent 2 开始
   - Agent 2 完成 → Agent 3 开始
   - 每个 Agent 可以看到前面的工作成果

3. **记忆系统**：
   - 每次任务完成后保存到 `data/memories/`
   - Agent 会记住自己的工作历史
   - 下次任务会利用历史经验

4. **可视化更新**：
   - Agent 状态会实时更新（idle → working → thinking）
   - 任务完成数会增加
   - 可以在界面上看到变化

## 7. 当前系统配置

- **LLM**: Anthropic Claude Opus 4.6
- **API**: 第三方兼容接口（yunyi.rdzhvip.com）
- **API Key**: 已配置在 `.env` 文件
- **Process**: Sequential（顺序执行）
- **Memory**: 启用（CrewAI 内置 + 自定义记忆系统）

## 8. 下一步改进

需要在 Web 界面添加：
1. 任务分配表单
2. 任务执行进度显示
3. 实时日志查看
4. Agent 状态动画
5. 任务历史记录查看
