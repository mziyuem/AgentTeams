# 安装说明

## 问题：缺少 CrewAI 依赖

如果你看到错误：`No module named 'json_repair'` 或其他模块缺失，这是因为 CrewAI 有很多依赖需要安装。

## 解决方案

### 方式一：自动安装（推荐）

运行启动脚本，它会自动安装所有依赖：

```bash
cd F:\AgentTeams\multi-team-office
python start.py
```

选择 `y` 安装依赖，等待安装完成。

### 方式二：手动安装

```bash
cd F:\AgentTeams\multi-team-office\backend
pip install -r requirements.txt
```

**如果安装很慢，使用国内镜像：**

```bash
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

### 方式三：最小化安装（仅测试界面）

如果你只想测试 Web 界面和可视化，不需要实际执行 AI 任务：

```bash
pip install flask flask-cors pydantic python-dotenv
```

然后直接启动：

```bash
cd backend
python app.py
```

## 依赖说明

### 核心依赖（必需）
- `flask` - Web 服务器
- `flask-cors` - 跨域支持
- `pydantic` - 数据验证
- `python-dotenv` - 环境变量

### CrewAI 依赖（执行 AI 任务需要）
- `openai` - OpenAI API
- `json-repair` - JSON 修复
- `chromadb` - 向量数据库
- `instructor` - 结构化输出
- 等等...

## 安装时间

- **完整安装**: 约 5-10 分钟（取决于网络速度）
- **最小化安装**: 约 1-2 分钟

## 常见问题

### Q: 安装失败怎么办？

**A: 尝试以下方法：**

1. 升级 pip：
```bash
python -m pip install --upgrade pip
```

2. 使用国内镜像：
```bash
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

3. 分步安装：
```bash
# 先安装基础依赖
pip install flask flask-cors pydantic python-dotenv

# 再安装 CrewAI 依赖
pip install openai instructor json-repair
```

### Q: 可以不安装 CrewAI 依赖吗？

**A: 可以！** 系统会以演示模式运行：
- ✅ Web 界面正常
- ✅ 可视化正常
- ✅ 创建团队正常
- ❌ 不能执行实际 AI 任务

### Q: 需要配置 API Key 吗？

**A: 看情况：**
- 只测试界面：不需要
- 执行 AI 任务：需要 OpenAI API Key 或本地模型

## 推荐安装流程

### 第一次使用（完整体验）

```bash
# 1. 进入项目目录
cd F:\AgentTeams\multi-team-office

# 2. 运行启动脚本
python start.py

# 3. 选择 y 安装依赖
# 等待安装完成...

# 4. 选择 y 复制资源文件

# 5. 按回车启动服务器

# 6. 访问 http://localhost:5000
```

### 快速测试（仅界面）

```bash
# 1. 安装最小依赖
pip install flask flask-cors pydantic python-dotenv

# 2. 启动服务器
cd backend
python app.py

# 3. 访问 http://localhost:5000
```

## 下一步

安装完成后，查看：
- `QUICKSTART.md` - 快速开始
- `GET_STARTED.md` - 完整指南
- `USAGE.md` - 详细文档

## 需要帮助？

如果遇到问题：
1. 检查 Python 版本（需要 3.8+）
2. 检查网络连接
3. 尝试使用国内镜像
4. 查看错误信息并搜索解决方案
