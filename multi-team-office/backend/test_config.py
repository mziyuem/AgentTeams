#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试配置是否正常工作
"""
import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# 设置输出编码
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# 加载环境变量
load_dotenv()

print("=" * 70)
print("测试配置")
print("=" * 70)

# 测试 1: 环境变量
print("\n[1] 测试环境变量...")
# 测试 1: 环境变量
print("\n[1] 测试环境变量...")
api_key = os.getenv('ANTHROPIC_API_KEY')
base_url = os.getenv('ANTHROPIC_BASE_URL')
print(f"   OK ANTHROPIC_API_KEY: {api_key[:20]}..." if api_key else "   FAIL ANTHROPIC_API_KEY 未设置")
print(f"   OK ANTHROPIC_BASE_URL: {base_url}" if base_url else "   FAIL ANTHROPIC_BASE_URL 未设置")

# 测试 2: sentence-transformers
print("\n[2] 测试 sentence-transformers...")
try:
    from sentence_transformers import SentenceTransformer
    print("   OK sentence-transformers 已安装")

    # 测试加载模型
    print("   正在加载 embeddings 模型（首次运行会下载，约 80MB）...")
    model = SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')

    # 测试 embedding
    test_text = "这是一个测试"
    embedding = model.encode(test_text)
    print(f"   OK Embeddings 模型工作正常（维度: {len(embedding)}）")
except Exception as e:
    print(f"   FAIL sentence-transformers 错误: {e}")

# 测试 3: CrewAI 导入
print("\n[3] 测试 CrewAI...")
try:
    from crewai import Agent, Task, Crew, Process, LLM
    print("   OK CrewAI 导入成功")
except Exception as e:
    print(f"   FAIL CrewAI 导入失败: {e}")

# 测试 4: 团队文件
print("\n[4] 测试团队文件...")
teams_dir = Path(__file__).parent / "data" / "teams"
if teams_dir.exists():
    team_files = list(teams_dir.glob("*.json"))
    print(f"   OK 找到 {len(team_files)} 个团队文件")
    for f in team_files[:3]:
        print(f"      - {f.name}")
    if len(team_files) > 3:
        print(f"      ... 还有 {len(team_files) - 3} 个")
else:
    print(f"   FAIL 团队目录不存在: {teams_dir}")

# 测试 5: API 连接
print("\n[5] 测试 API 连接...")
try:
    import requests
    response = requests.get(base_url, timeout=5)
    print(f"   OK API 端点可访问 (状态码: {response.status_code})")
except Exception as e:
    print(f"   FAIL API 连接失败: {e}")

# 测试 6: LiteLLM with Anthropic
print("\n[6] 测试 LiteLLM + Anthropic...")
try:
    from crewai import LLM
    llm = LLM(model="anthropic/claude-3-haiku-20240307")
    print("   OK LLM 初始化成功")

    # 简单测试调用
    print("   正在测试 API 调用...")
    from litellm import completion
    response = completion(
        model="anthropic/claude-3-haiku-20240307",
        messages=[{"role": "user", "content": "回复'测试成功'"}],
        max_tokens=50,
        api_key=api_key,
        base_url=base_url
    )
    result = response.choices[0].message.content
    print(f"   OK API 调用成功: {result}")
except Exception as e:
    print(f"   FAIL LLM 测试失败: {e}")

print("\n" + "=" * 70)
print("测试完成！")
print("=" * 70)
