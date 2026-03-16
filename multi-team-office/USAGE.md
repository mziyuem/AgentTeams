# 使用指南

## 快速开始

### 1. 一键启动（推荐）

```bash
cd multi-team-office
python start.py
```

这个脚本会自动：
- 检查 Python 版本
- 安装依赖
- 创建必要的目录
- 复制资源文件
- 启动服务器

### 2. 手动启动

```bash
# 安装依赖
cd backend
pip install -r requirements.txt

# 启动服务器
python app.py
```

然后访问 http://localhost:5000

## 创建团队

### 方式一：通过 Web 界面

1. 打开 http://localhost:5000
2. 点击"创建新团队"按钮
3. 填写团队信息和成员配置
4. 点击"创建"

### 方式二：使用命令行脚本

```bash
cd scripts

# 使用预定义模板
python create_team.py --template dev        # 软件开发团队
python create_team.py --template research   # AI研究团队
python create_team.py --template content    # 内容创作团队
python create_team.py --template marketing  # 市场营销团队

# 交互式创建
python create_team.py --interactive

# 列出所有团队
python create_team.py --list
```

## 分配任务

### 通过命令行

```bash
# 给团队分配任务
python create_team.py --team-id <团队ID> --task "开发一个用户认证系统" --expected-output "完整的认证系统代码和文档"
```

### 通过 API

```bash
curl -X POST http://localhost:5000/api/teams/<team_id>/tasks \
  -H "Content-Type: application/json" \
  -d '{
    "description": "开发一个用户认证系统",
    "expected_output": "完整的认证系统代码和文档"
  }'
```

## API 文档

### 团队管理

#### 获取所有团队
```
GET /api/teams
```

#### 创建团队
```
POST /api/teams
Content-Type: application/json

{
  "name": "团队名称",
  "agents": [
    {
      "role": "产品经理",
      "goal": "分析需求并制定方案",
      "backstory": "你是一位经验丰富的产品经理...",
      "allow_delegation": true
    }
  ],
  "process": "sequential"
}
```

#### 获取团队详情
```
GET /api/teams/<team_id>
```

#### 获取团队状态
```
GET /api/teams/<team_id>/status
```

### 任务管理

#### 分配任务
```
POST /api/teams/<team_id>/tasks
Content-Type: application/json

{
  "description": "任务描述",
  "expected_output": "期望输出"
}
```

### 可视化

#### 获取所有房间
```
GET /api/visualization/rooms
```

#### 获取所有 Agent 状态
```
GET /api/visualization/agents
```

## 团队协作流程

### Sequential（顺序执行）

任务按顺序在团队成员之间传递：

1. 第一个成员：分析任务并制定计划
2. 中间成员：执行具体工作
3. 最后成员：审查并输出最终结果

### Hierarchical（层级管理）

由 Manager 自动分配任务给合适的成员，成员之间可以相互委托。

## 记忆系统

每个团队都有独立的记忆系统，记录：

- 完成的任务历史
- 每个 Agent 的工作经验
- 团队协作模式
- 性能指标

记忆数据存储在 `data/memories/<team_id>.json`

## 可视化说明

### Agent 状态颜色

- 🟢 绿色：空闲 (idle)
- 🟣 紫色：工作中 (working)
- 🟠 橙色：思考中 (thinking)
- 🔵 蓝色：审查中 (reviewing)
- 🔴 红色：错误 (error)

### 房间布局

- 每个团队有独立的办公室房间
- Agent 根据位置索引分布在房间中
- 点击 Agent 可以查看详细信息

## 故障排除

### 端口被占用

如果 5000 端口被占用，修改 `backend/app.py` 中的端口号：

```python
app.run(host='0.0.0.0', port=5001, debug=True)
```

### CrewAI 导入失败

确保 crewAI-main 在正确的位置：

```
AgentTeams/
├── crewAI-main/
└── multi-team-office/
```

### 资源文件未加载

运行 `python start.py` 并选择复制资源文件，或手动复制：

```bash
cp -r ../Person assets/characters/
cp -r ../Room assets/rooms/
```

## 高级配置

### 自定义 Agent 工具

在创建团队时，可以为 Agent 添加工具：

```python
agents_config = [
    {
        "role": "研究员",
        "goal": "搜索最新信息",
        "backstory": "...",
        "tools": [SerperDevTool(), WebScraperTool()]
    }
]
```

### 启用 LLM 配置

在 `backend/.env` 中配置：

```
OPENAI_API_KEY=your_api_key
OPENAI_MODEL=gpt-4
```

或使用本地模型：

```
OPENAI_API_BASE=http://localhost:11434/v1
OPENAI_MODEL=llama2
```

## 示例场景

### 场景 1：软件开发

```bash
# 创建开发团队
python create_team.py --template dev

# 分配开发任务
python create_team.py --team-id <team_id> \
  --task "开发一个 RESTful API，包含用户认证、数据 CRUD 操作" \
  --expected-output "完整的 API 代码、文档和测试用例"
```

### 场景 2：内容创作

```bash
# 创建内容团队
python create_team.py --template content

# 分配创作任务
python create_team.py --team-id <team_id> \
  --task "撰写一篇关于 AI 技术发展的深度文章" \
  --expected-output "3000字的专业文章，包含数据支撑和案例分析"
```

### 场景 3：市场分析

```bash
# 创建营销团队
python create_team.py --template marketing

# 分配分析任务
python create_team.py --team-id <team_id> \
  --task "分析竞争对手的营销策略并提出改进建议" \
  --expected-output "详细的竞品分析报告和营销方案"
```

## 贡献

欢迎提交 Issue 和 Pull Request！

## 许可证

MIT License
