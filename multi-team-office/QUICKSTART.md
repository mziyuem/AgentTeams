# 快速开始指南

## 🚀 5分钟快速启动

### Windows 用户

1. 双击 `start.bat`
2. 按照提示操作
3. 访问 http://localhost:5000

### Linux/Mac 用户

```bash
chmod +x start.sh
./start.sh
```

## 📝 第一次使用

### 1. 创建你的第一个团队

**方式 A: 使用 Web 界面**
- 打开 http://localhost:5000
- 点击"创建新团队"
- 填写信息并创建

**方式 B: 使用命令行**
```bash
cd scripts
python create_team.py --template dev
```

### 2. 查看团队

```bash
python create_team.py --list
```

### 3. 分配任务

```bash
python create_team.py --team-id <你的团队ID> \
  --task "开发一个待办事项应用" \
  --expected-output "完整的应用代码"
```

## 🎯 预定义团队模板

### 软件开发团队 (dev)
- 产品经理
- 架构师
- 开发工程师
- 测试工程师

```bash
python create_team.py --template dev
```

### AI研究团队 (research)
- 研究员
- 算法工程师
- 数据科学家

```bash
python create_team.py --template research
```

### 内容创作团队 (content)
- 内容策划
- 文案撰写
- 内容审核

```bash
python create_team.py --template content
```

### 市场营销团队 (marketing)
- 市场分析师
- 营销策划
- 运营专员

```bash
python create_team.py --template marketing
```

## 💡 使用技巧

### 1. 自定义团队成员

创建团队时，可以详细配置每个成员：

```python
{
    "role": "高级架构师",
    "goal": "设计高性能、可扩展的系统架构",
    "backstory": "你有10年架构经验，精通微服务、分布式系统...",
    "allow_delegation": True,
    "tools": []  # 可以添加工具
}
```

### 2. 查看团队状态

通过 API 查看实时状态：
```bash
curl http://localhost:5000/api/teams/<team_id>/status
```

### 3. 查看协作统计

每次任务完成后，会显示：
- 任务交接次数
- 审查次数
- 返工次数
- 审查通过率

### 4. 利用记忆系统

团队会记住：
- 历史任务
- 工作经验
- 协作模式
- 性能指标

越用越好！

## 🔧 配置 LLM

### 使用 OpenAI

1. 复制配置文件：
```bash
cp backend/.env.example backend/.env
```

2. 编辑 `.env`：
```
OPENAI_API_KEY=sk-your-key-here
OPENAI_MODEL=gpt-4
```

### 使用本地模型 (Ollama)

1. 安装 Ollama: https://ollama.ai
2. 启动模型：
```bash
ollama run llama2
```

3. 配置 `.env`：
```
OPENAI_API_BASE=http://localhost:11434/v1
OPENAI_MODEL=llama2
```

## 🎨 可视化说明

### Agent 状态
- 🟢 空闲
- 🟣 工作中
- 🟠 思考中
- 🔵 审查中
- 🔴 错误

### 点击 Agent
点击办公室中的小人可以查看：
- 角色和目标
- 完成的任务数
- 当前状态
- 所属团队

## 📊 示例任务

### 开发任务
```bash
python create_team.py --team-id <id> \
  --task "开发一个 RESTful API，包含用户认证、CRUD 操作" \
  --expected-output "完整的 API 代码、文档和测试"
```

### 研究任务
```bash
python create_team.py --team-id <id> \
  --task "研究最新的大语言模型技术，总结关键进展" \
  --expected-output "详细的技术报告，包含论文引用"
```

### 内容任务
```bash
python create_team.py --team-id <id> \
  --task "撰写一篇关于 AI 伦理的深度文章" \
  --expected-output "3000字专业文章，有数据支撑"
```

### 营销任务
```bash
python create_team.py --team-id <id> \
  --task "分析竞品营销策略并提出改进方案" \
  --expected-output "竞品分析报告和营销方案"
```

## 🐛 常见问题

### Q: 端口被占用怎么办？
A: 修改 `backend/app.py` 中的端口号：
```python
app.run(host='0.0.0.0', port=5001, debug=True)
```

### Q: CrewAI 导入失败？
A: 确保 `crewAI-main` 在正确位置：
```
AgentTeams/
├── crewAI-main/
└── multi-team-office/
```

### Q: 素材没有显示？
A: 运行 `python start.py` 并选择复制资源文件

### Q: 任务执行没有实际输出？
A: 需要配置 LLM API（OpenAI 或本地模型）

## 📚 更多资源

- 完整文档: `USAGE.md`
- 项目总结: `PROJECT_SUMMARY.md`
- 示例代码: `examples/complete_example.py`

## 🎉 开始使用

现在你已经准备好了！

1. 启动系统: `python start.py`
2. 创建团队: `python scripts/create_team.py --template dev`
3. 分配任务并观察协作过程
4. 在像素办公室中看到你的 AI 团队工作

祝你使用愉快！🚀
