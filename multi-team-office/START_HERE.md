# 🎉 项目完成！现在开始安装

## 📦 你现在需要做的

### 步骤 1: 安装依赖

打开命令行，运行：

```bash
cd F:\AgentTeams\multi-team-office
python start.py
```

当提示 "是否安装/更新依赖?" 时，输入 `y` 并回车。

**这会安装所有需要的包，大约需要 5-10 分钟。**

### 步骤 2: 等待安装完成

你会看到类似这样的输出：
```
📦 安装依赖包...
这可能需要几分钟时间，请耐心等待...
Collecting flask>=3.0.0
...
✓ 依赖安装完成
```

### 步骤 3: 复制资源文件

当提示 "是否复制资源文件?" 时，输入 `y` 并回车。

这会复制你的 Person 和 Room 素材到项目中。

### 步骤 4: 启动服务器

按回车键启动服务器，然后访问：

**http://localhost:5000**

---

## 🚀 快速安装（如果上面的方法太慢）

如果安装很慢，使用国内镜像：

```bash
cd F:\AgentTeams\multi-team-office\backend
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

然后启动：

```bash
python app.py
```

---

## 💡 只想测试界面？

如果你只想看看界面，不需要执行 AI 任务：

```bash
# 只安装基础依赖（很快）
pip install flask flask-cors pydantic python-dotenv

# 启动服务器
cd backend
python app.py
```

---

## 📚 安装完成后

查看这些文档：

1. **QUICKSTART.md** - 5分钟快速上手
2. **GET_STARTED.md** - 完整使用指南
3. **INSTALL.md** - 详细安装说明（如果遇到问题）

---

## ❓ 遇到问题？

### 问题：安装失败

**解决：**
```bash
# 升级 pip
python -m pip install --upgrade pip

# 使用国内镜像
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

### 问题：端口被占用

**解决：** 修改 `backend/app.py` 最后一行：
```python
app.run(host='0.0.0.0', port=5001, debug=True)  # 改成 5001
```

### 问题：CrewAI 导入失败

**解决：** 系统会自动以演示模式运行，你仍然可以：
- ✅ 查看 Web 界面
- ✅ 创建团队
- ✅ 测试可视化
- ❌ 不能执行实际 AI 任务（需要配置 API）

---

## 🎯 现在就开始

```bash
cd F:\AgentTeams\multi-team-office
python start.py
```

**就这么简单！** 🚀

安装完成后，你就可以：
1. 创建多个团队
2. 分配任务
3. 在像素办公室中看到 AI 团队协作

祝你使用愉快！
