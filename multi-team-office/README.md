# Multi-Team Office - 多团队协作像素办公室

## 项目概述

这是一个结合 CrewAI 多智能体协作框架和像素风格可视化的团队协作系统。

### 核心功能

1. **多团队管理**：支持创建多个独立团队，每个团队有独立的办公室（Room）
2. **智能体可视化**：每个 Agent 在办公室中有对应的像素小人
3. **任务协作**：团队成员之间可以交接工作、审查、提出修改意见
4. **记忆系统**：每个 Agent 记住自己的工作历史和团队配置
5. **迭代优化**：团队协作效率随着任务执行不断提升

### 目录结构

```
multi-team-office/
├── backend/                 # 后端服务
│   ├── app.py              # Flask 主应用
│   ├── crew_manager.py     # CrewAI 团队管理器
│   ├── team_memory.py      # 团队记忆系统
│   └── requirements.txt    # Python 依赖
├── frontend/               # 前端可视化
│   ├── index.html         # 主页面
│   ├── game.js            # Phaser 游戏逻辑
│   └── layout.js          # 布局配置
├── assets/                # 资源文件
│   ├── rooms/            # 办公室背景
│   └── characters/       # 角色素材
├── data/                 # 数据存储
│   ├── teams/           # 团队配置
│   └── memories/        # 记忆数据
└── scripts/             # 工具脚本
    └── create_team.py   # 创建团队脚本
```

### 技术栈

- **后端**：Flask + CrewAI
- **前端**：Phaser.js (像素游戏引擎)
- **存储**：JSON 文件 + SQLite (可选)
- **AI**：支持 OpenAI / 本地模型

## 快速开始

```bash
# 1. 安装依赖
cd multi-team-office
pip install -r backend/requirements.txt

# 2. 启动后端
cd backend
python app.py

# 3. 访问前端
打开浏览器访问 http://localhost:5000

# 4. 创建第一个团队
python scripts/create_team.py --name "开发团队" --agents 3
```

## 使用示例

### 创建团队并执行任务

```python
from scripts.create_team import create_team, assign_task

# 创建一个 3 人开发团队
team = create_team(
    name="AI开发团队",
    agents=[
        {"role": "架构师", "goal": "设计系统架构"},
        {"role": "开发者", "goal": "实现功能代码"},
        {"role": "测试员", "goal": "测试和质量保证"}
    ]
)

# 分配任务
result = assign_task(
    team_id=team.id,
    task="开发一个用户认证系统"
)
```

## 特性说明

### 1. 团队协作流程

- **任务分配**：Manager 自动分配任务给合适的 Agent
- **工作交接**：Agent 完成工作后交给下一个 Agent
- **审查反馈**：审查者可以提出修改意见，返工重做
- **结果归档**：所有产出自动归档到指定位置

### 2. 记忆系统

每个 Agent 维护：
- 个人工作历史
- 团队协作经验
- 任务执行模式
- 改进建议记录

### 3. 可视化展示

- 每个团队有独立的办公室房间
- Agent 根据工作状态在不同位置活动
- 实时显示任务进度和协作状态
- 支持多房间切换查看

## 配置说明

详见各模块的配置文件和文档。
