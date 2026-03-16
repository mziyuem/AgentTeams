"""
测试 CrewAI 是否能使用第三方 Anthropic API
"""
import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# 设置UTF-8编码
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# 加载环境变量
load_dotenv()

# 添加 crewAI 到路径
CREWAI_PATH = Path(__file__).parent.parent.parent / "crewAI-main" / "lib" / "crewai" / "src"
sys.path.insert(0, str(CREWAI_PATH))

print("=" * 60)
print("测试 CrewAI + 第三方 Anthropic API")
print("=" * 60)

# 检查环境变量
api_key = os.getenv("ANTHROPIC_API_KEY")
base_url = os.getenv("ANTHROPIC_BASE_URL")

print(f"API Key: {api_key[:20]}..." if api_key else "API Key: 未设置")
print(f"Base URL: {base_url}")
print("=" * 60)

try:
    from crewai import Agent, Task, Crew, Process
    print("[OK] CrewAI 导入成功")
except ImportError as e:
    print(f"[FAIL] CrewAI 导入失败: {e}")
    sys.exit(1)

# 创建测试 Agent
print("\n创建测试 Agent...")
try:
    # 使用字符串格式传递模型，LiteLLM会自动处理
    agent = Agent(
        role="测试助手",
        goal="回答简单问题",
        backstory="你是一个测试助手，用于验证API连接",
        verbose=True,
        llm="anthropic/claude-opus-4-6"
    )
    print("[OK] Agent 创建成功")
except Exception as e:
    print(f"[FAIL] Agent 创建失败: {e}")
    sys.exit(1)

# 创建测试任务
print("\n创建测试任务...")
try:
    task = Task(
        description="请用一句话介绍什么是人工智能",
        expected_output="一句话的简短介绍",
        agent=agent
    )
    print("[OK] Task 创建成功")
except Exception as e:
    print(f"[FAIL] Task 创建失败: {e}")
    sys.exit(1)

# 创建 Crew
print("\n创建 Crew...")
try:
    crew = Crew(
        agents=[agent],
        tasks=[task],
        process=Process.sequential,
        verbose=True
    )
    print("[OK] Crew 创建成功")
except Exception as e:
    print(f"[FAIL] Crew 创建失败: {e}")
    sys.exit(1)

# 执行任务
print("\n" + "=" * 60)
print("开始执行任务...")
print("=" * 60)
try:
    result = crew.kickoff()
    print("\n" + "=" * 60)
    print("[SUCCESS] 任务执行成功！")
    print("=" * 60)
    print(f"\n结果:\n{result}")
    print("\n" + "=" * 60)
    print("测试通过！CrewAI 可以正常使用第三方 API")
    print("=" * 60)
except Exception as e:
    print("\n" + "=" * 60)
    print(f"[FAIL] 任务执行失败: {e}")
    print("=" * 60)
    import traceback
    traceback.print_exc()
    sys.exit(1)
