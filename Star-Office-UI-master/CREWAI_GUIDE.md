# Star-Office-UI + CrewAI 多团队协作系统

## 系统已启动

**访问地址**: http://localhost:19000

## 功能说明

### 1. 创建 AI 团队

1. 打开浏览器访问 http://localhost:19000
2. 点击右下角控制栏的 **"AI团队"** 按钮
3. 在弹出的面板中：
   - 输入团队名称（例如：开发团队）
   - 点击 **"+ 添加成员"** 添加团队成员
   - 为每个成员填写：
     - 角色：例如"产品经理"、"开发工程师"、"测试工程师"
     - 目标：例如"分析需求并制定方案"、"实现产品功能"
     - 背景故事（可选）：描述成员的经验和特长
4. 点击 **"创建团队"** 完成创建

### 2. 分配任务

1. 在 AI 团队面板中，找到 **"分配任务"** 区域
2. 从下拉菜单选择要执行任务的团队
3. 填写任务信息：
   - 任务描述：详细描述要完成的任务
   - 期望输出：说明期望得到什么样的结果
4. 点击 **"开始执行"** 按钮

### 3. 查看执行过程

- 任务开始后，系统会显示 "执行中，请稍候..."
- CrewAI 会调用真实的 AI 模型（Claude Opus 4.6）
- 团队成员会按顺序协作完成任务：
  - 第一个成员：分析任务并制定计划
  - 中间成员：执行具体工作
  - 最后成员：审查并输出最终结果
- 执行完成后会显示完整的结果

### 4. 查看 Agent 状态（可视化）

- 每个团队的 Agent 会显示在像素办公室中
- Agent 状态会实时更新：
  - **idle** (待命): 在休息区
  - **thinking** (思考): 在工作区，分析任务
  - **working** (工作): 在工作区，执行任务
  - **error** (错误): 显示错误标识

## 技术架构

### 后端
- **Flask**: Web 服务器
- **CrewAI**: 真实的多智能体协作框架
- **Anthropic Claude Opus 4.6**: AI 模型
- **数据存储**:
  - `data/teams/`: 团队配置
  - `data/states/`: Agent 实时状态
  - `data/memories/`: 团队记忆
  - `data/results/`: 任务执行结果

### 前端
- **Phaser 3**: 像素游戏引擎
- **Star-Office-UI**: 像素办公室可视化
- **原生 JavaScript**: 团队管理界面

### CrewAI 集成
```python
# 真实的 CrewAI Agent
agent = Agent(
    role="产品经理",
    goal="分析需求并制定方案",
    backstory="经验丰富的产品经理",
    llm="anthropic/claude-opus-4-6"  # 使用真实 AI
)

# 真实的 CrewAI Crew
crew = Crew(
    agents=[agent1, agent2, agent3],
    tasks=[task1, task2, task3],
    process=Process.sequential,
    memory=True  # 启用记忆
)

# 执行任务
result = crew.kickoff()
```

## 示例任务

### 示例 1: 产品设计
**团队成员**:
- 产品经理: 分析需求
- UI设计师: 设计界面
- 开发工程师: 评估可行性

**任务描述**: 设计一个在线购物网站的用户注册流程

**期望输出**: 完整的注册流程设计方案，包括页面流程图和功能说明

### 示例 2: 代码开发
**团队成员**:
- 架构师: 设计系统架构
- 开发工程师: 编写代码
- 测试工程师: 编写测试用例

**任务描述**: 实现一个用户认证系统

**期望输出**: 完整的代码实现和测试方案

### 示例 3: 内容创作
**团队成员**:
- 内容策划: 制定内容主题
- 文案编辑: 撰写文章
- 审核编辑: 审查和优化

**任务描述**: 撰写一篇关于 AI 技术发展的文章

**期望输出**: 2000字的专业文章

## 验证 CrewAI 真实性

### 方法 1: 查看后端日志
```bash
# 查看后端输出
tail -f C:\Users\马梓月~1\AppData\Local\Temp\claude\F--AgentTeams\tasks\bs00gw58q.output
```

你会看到：
- CrewAI 的执行日志
- Agent 之间的对话
- LLM API 调用
- 任务执行过程

### 方法 2: 查看代码
```bash
# 查看 CrewAI 管理器
cat F:\AgentTeams\Star-Office-UI-master\backend\crewai_manager.py
```

第 18 行：`from crewai import Agent, Task, Crew, Process`
第 148 行：使用真实的 Agent 类创建 Agent

### 方法 3: 查看任务结果
```bash
# 查看任务结果文件
ls F:\AgentTeams\Star-Office-UI-master\data\results\
```

每个任务的完整执行结果都保存在这里。

## 配置说明

### API 配置
文件: `F:\AgentTeams\Star-Office-UI-master\.env`
```
ANTHROPIC_API_KEY=XK8R31BK-TF31-J1DK-K4ZM-BRDRNWBJXMAH
ANTHROPIC_BASE_URL=https://yunyi.rdzhvip.com/claude
CREWAI_TELEMETRY=false
```

### 端口配置
- 后端端口: 19000
- 前端访问: http://localhost:19000

## 故障排除

### 问题 1: 无法创建团队
**原因**: CrewAI 未正确安装
**解决**:
```bash
cd F:\AgentTeams\crewAI-main\lib\crewai
pip install -e .
pip install anthropic
```

### 问题 2: 任务执行失败
**原因**: API Key 无效或网络问题
**解决**: 检查 `.env` 文件中的 API 配置

### 问题 3: 看不到 Agent
**原因**: 前端未正确加载状态
**解决**: 刷新页面，确保后端正常运行

## 下一步改进

1. **可视化增强**:
   - Agent 走动动画
   - 任务执行进度条
   - 实时日志显示

2. **功能扩展**:
   - 任务历史记录
   - 团队性能分析
   - 多房间布局

3. **协作优化**:
   - 任务依赖关系
   - Agent 技能匹配
   - 动态团队调整

## 总结

现在你有一个完整的 AI 多团队协作系统：
- ✅ 使用真实的 CrewAI 框架
- ✅ 集成 Claude Opus 4.6 AI 模型
- ✅ 像素办公室可视化
- ✅ 完整的团队管理功能
- ✅ 任务分配和执行
- ✅ 记忆和学习系统

访问 http://localhost:19000 开始使用！
