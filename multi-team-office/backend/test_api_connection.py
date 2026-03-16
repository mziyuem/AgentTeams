"""
测试 Anthropic API 连接
"""
import os
import sys
import io
from dotenv import load_dotenv

# 修复 Windows GBK 编码问题
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

load_dotenv()

print("=== 测试 API 配置 ===")
print(f"ANTHROPIC_API_KEY: {os.getenv('ANTHROPIC_API_KEY')[:20]}...")
print(f"ANTHROPIC_BASE_URL: {os.getenv('ANTHROPIC_BASE_URL')}")

# 测试 1: 直接使用 anthropic 库
print("\n=== 测试 1: 使用 anthropic 库 ===")
try:
    from anthropic import Anthropic

    client = Anthropic(
        api_key=os.getenv('ANTHROPIC_API_KEY'),
        base_url=os.getenv('ANTHROPIC_BASE_URL')
    )

    response = client.messages.create(
        model="claude-opus-4-6",
        max_tokens=100,
        messages=[{"role": "user", "content": "Say hello"}]
    )

    print("✓ Anthropic 库测试成功")
    print(f"响应: {response.content[0].text}")
except Exception as e:
    print(f"✗ Anthropic 库测试失败: {e}")

# 测试 2: 使用 LiteLLM
print("\n=== 测试 2: 使用 LiteLLM ===")
try:
    from litellm import completion

    response = completion(
        model="anthropic/claude-opus-4-6",
        messages=[{"role": "user", "content": "Say hello"}],
        max_tokens=100,
        api_key=os.getenv('ANTHROPIC_API_KEY'),
        base_url=os.getenv('ANTHROPIC_BASE_URL')
    )

    print("✓ LiteLLM 测试成功")
    print(f"响应: {response.choices[0].message.content}")
except Exception as e:
    print(f"✗ LiteLLM 测试失败: {e}")

# 测试 3: 使用 CrewAI LLM
print("\n=== 测试 3: 使用 CrewAI LLM ===")
try:
    import sys
    from pathlib import Path

    CREWAI_PATH = Path(__file__).parent.parent.parent / "crewAI-main" / "lib" / "crewai" / "src"
    sys.path.insert(0, str(CREWAI_PATH))

    from crewai import LLM

    llm = LLM(model="anthropic/claude-opus-4-6")

    response = llm.call(["Say hello"])

    print("✓ CrewAI LLM 测试成功")
    print(f"响应: {response}")
except Exception as e:
    print(f"✗ CrewAI LLM 测试失败: {e}")
    import traceback
    traceback.print_exc()
