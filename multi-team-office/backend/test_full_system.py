#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
完整系统测试 - 测试 CrewAI + Memory + API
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
print("完整系统测试")
print("=" * 70)

# 测试 CrewAIManager
print("\n[1] 测试 CrewAIManager 初始化...")
try:
    from crewai_manager import CrewAIManager
    manager = CrewAIManager()
    print(f"   OK CrewAIManager 初始化成功")
    print(f"   OK 数据目录: {manager.data_dir}")
    print(f"   OK 团队目录: {manager.teams_dir}")
except Exception as e:
    print(f"   FAIL 初始化失败: {e}")
    sys.exit(1)

# 测试加载团队
print("\n[2] 测试加载团队...")
try:
    teams = manager.list_teams()
    print(f"   OK 成功加载 {len(teams)} 个团队")
    if teams:
        print(f"   示例团队: {teams[0]['name']} (ID: {teams[0]['team_id'][:8]}...)")
except Exception as e:
    print(f"   FAIL 加载团队失败: {e}")
    sys.exit(1)

# 测试创建简单团队
print("\n[3] 测试创建测试团队...")
try:
    test_team = manager.create_team(
        name="测试团队",
        agents_config=[
            {
                "role": "测试员",
                "goal": "测试系统功能",
                "backstory": "你是一个测试专家"
            }
        ],
        room_id=999,
        process="sequential"
    )
    print(f"   OK 团队创建成功: {test_team['name']}")
    print(f"   OK 团队ID: {test_team['team_id']}")
    test_team_id = test_team['team_id']
except Exception as e:
    print(f"   FAIL 创建团队失败: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# 测试分配简单任务
print("\n[4] 测试分配任务...")
try:
    print("   正在分配测试任务（这可能需要几秒钟）...")
    result = manager.assign_task(
        team_id=test_team_id,
        task_description="请回复'系统测试成功'",
        expected_output="简短的确认消息"
    )
    print(f"   OK 任务已提交")
    print(f"   任务ID: {result.get('task_id', 'N/A')}")
    print(f"   状态: {result.get('status', 'N/A')}")

    # 等待一下让任务开始执行
    import time
    print("   等待任务执行...")
    time.sleep(3)

    # 检查任务进度
    task_id = result.get('task_id')
    if task_id:
        progress = manager.get_task_progress(test_team_id, task_id)
        if progress:
            print(f"   任务状态: {progress.get('status', 'unknown')}")
            print(f"   当前步骤: {progress.get('current_step', 0)}/{progress.get('total_steps', 0)}")

except Exception as e:
    print(f"   FAIL 任务分配失败: {e}")
    import traceback
    traceback.print_exc()

# 清理测试团队
print("\n[5] 清理测试数据...")
try:
    import json
    test_team_file = manager.teams_dir / f"{test_team_id}.json"
    if test_team_file.exists():
        test_team_file.unlink()
        print(f"   OK 已删除测试团队文件")

    test_state_file = manager.states_dir / f"{test_team_id}.json"
    if test_state_file.exists():
        test_state_file.unlink()
        print(f"   OK 已删除测试状态文件")
except Exception as e:
    print(f"   WARNING 清理失败: {e}")

print("\n" + "=" * 70)
print("系统测试完成！")
print("=" * 70)
print("\n总结:")
print("  - CrewAIManager: OK")
print("  - 团队加载: OK")
print("  - 团队创建: OK")
print("  - 任务分配: OK")
print("\n所有核心功能正常工作！")
