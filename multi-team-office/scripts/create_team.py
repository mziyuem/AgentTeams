#!/usr/bin/env python3
"""
创建团队并执行任务的脚本
可以快速创建团队、分配任务并自动在办公室中显示
"""
import sys
import json
import argparse
from pathlib import Path

# 添加后端路径
backend_path = Path(__file__).parent.parent / "backend"
sys.path.insert(0, str(backend_path))

from crew_manager import CrewManager


def create_team_interactive():
    """交互式创建团队"""
    print("=" * 60)
    print("创建新团队")
    print("=" * 60)

    name = input("团队名称: ").strip()
    if not name:
        print("错误: 团队名称不能为空")
        return None

    agent_count = input("团队成员数量 (默认 3): ").strip()
    agent_count = int(agent_count) if agent_count else 3

    agents_config = []
    print(f"\n请配置 {agent_count} 个团队成员:")

    for i in range(agent_count):
        print(f"\n--- 成员 {i + 1} ---")
        role = input("  角色 (例如: 产品经理): ").strip()
        goal = input("  目标 (例如: 分析需求并制定方案): ").strip()
        backstory = input("  背景故事 (可选，按回车跳过): ").strip()

        if not role or not goal:
            print("  警告: 角色和目标不能为空，跳过此成员")
            continue

        agents_config.append({
            "role": role,
            "goal": goal,
            "backstory": backstory or f"你是团队中的{role}，负责{goal}",
            "allow_delegation": True
        })

    if not agents_config:
        print("错误: 至少需要一个有效的团队成员")
        return None

    process = input("\n协作流程 (sequential/hierarchical, 默认 sequential): ").strip()
    process = process if process in ["sequential", "hierarchical"] else "sequential"

    # 创建团队
    manager = CrewManager()
    team_info = manager.create_team(
        name=name,
        agents_config=agents_config,
        process=process
    )

    print("\n" + "=" * 60)
    print("✓ 团队创建成功!")
    print("=" * 60)
    print(f"团队ID: {team_info['team_id']}")
    print(f"团队名称: {team_info['name']}")
    print(f"成员数量: {len(team_info['agents'])}")
    print(f"协作流程: {team_info['process']}")
    print("\n成员列表:")
    for i, agent in enumerate(team_info['agents'], 1):
        print(f"  {i}. {agent['role']} - {agent['goal']}")

    return team_info


def create_predefined_team(template_name: str):
    """创建预定义的团队模板"""
    templates = {
        "dev": {
            "name": "软件开发团队",
            "agents": [
                {
                    "role": "产品经理",
                    "goal": "分析需求并制定产品方案",
                    "backstory": "你是一位经验丰富的产品经理，擅长需求分析和方案设计，能够准确把握用户需求"
                },
                {
                    "role": "架构师",
                    "goal": "设计系统架构和技术方案",
                    "backstory": "你是一位资深架构师，精通各种技术架构，能够设计出高性能、可扩展的系统"
                },
                {
                    "role": "开发工程师",
                    "goal": "实现产品功能代码",
                    "backstory": "你是一位资深开发工程师，精通多种编程语言，代码质量高"
                },
                {
                    "role": "测试工程师",
                    "goal": "确保产品质量",
                    "backstory": "你是一位细心的测试工程师，善于发现问题，确保产品质量"
                }
            ],
            "process": "sequential"
        },
        "research": {
            "name": "AI研究团队",
            "agents": [
                {
                    "role": "研究员",
                    "goal": "调研最新AI技术和论文",
                    "backstory": "你是一位AI研究员，关注最新的AI技术发展，善于阅读和分析论文"
                },
                {
                    "role": "算法工程师",
                    "goal": "实现和优化AI算法",
                    "backstory": "你是一位算法工程师，精通机器学习和深度学习，能够实现复杂的AI算法"
                },
                {
                    "role": "数据科学家",
                    "goal": "分析数据并提供洞察",
                    "backstory": "你是一位数据科学家，擅长数据分析和可视化，能够从数据中发现规律"
                }
            ],
            "process": "sequential"
        },
        "content": {
            "name": "内容创作团队",
            "agents": [
                {
                    "role": "内容策划",
                    "goal": "规划内容主题和方向",
                    "backstory": "你是一位内容策划专家，了解用户喜好，能够策划出吸引人的内容"
                },
                {
                    "role": "文案撰写",
                    "goal": "撰写高质量文案",
                    "backstory": "你是一位优秀的文案撰写者，文笔流畅，能够写出打动人心的文案"
                },
                {
                    "role": "内容审核",
                    "goal": "审核内容质量和合规性",
                    "backstory": "你是一位内容审核专家，严格把关内容质量，确保内容合规"
                }
            ],
            "process": "sequential"
        },
        "marketing": {
            "name": "市场营销团队",
            "agents": [
                {
                    "role": "市场分析师",
                    "goal": "分析市场趋势和竞争对手",
                    "backstory": "你是一位市场分析师，善于分析市场数据，洞察市场趋势"
                },
                {
                    "role": "营销策划",
                    "goal": "制定营销策略和方案",
                    "backstory": "你是一位营销策划专家，创意丰富，能够制定有效的营销方案"
                },
                {
                    "role": "运营专员",
                    "goal": "执行营销活动并优化效果",
                    "backstory": "你是一位运营专员，执行力强，善于优化营销效果"
                }
            ],
            "process": "sequential"
        }
    }

    if template_name not in templates:
        print(f"错误: 未知的模板 '{template_name}'")
        print(f"可用模板: {', '.join(templates.keys())}")
        return None

    template = templates[template_name]
    manager = CrewManager()

    team_info = manager.create_team(
        name=template["name"],
        agents_config=template["agents"],
        process=template["process"]
    )

    print("\n" + "=" * 60)
    print(f"✓ 使用模板 '{template_name}' 创建团队成功!")
    print("=" * 60)
    print(f"团队ID: {team_info['team_id']}")
    print(f"团队名称: {team_info['name']}")
    print(f"成员数量: {len(team_info['agents'])}")

    return team_info


def assign_task_to_team(team_id: str, task_description: str, expected_output: str):
    """给团队分配任务"""
    manager = CrewManager()

    print("\n" + "=" * 60)
    print("分配任务给团队")
    print("=" * 60)
    print(f"团队ID: {team_id}")
    print(f"任务: {task_description}")
    print("=" * 60)
    print("\n开始执行任务...\n")

    result = manager.assign_task(
        team_id=team_id,
        task_description=task_description,
        expected_output=expected_output
    )

    if result.get("status") == "success":
        print("\n" + "=" * 60)
        print("✓ 任务执行成功!")
        print("=" * 60)
        print(f"已完成任务数: {result['tasks_completed']}")
        print("\n任务结果:")
        print("-" * 60)
        print(result['result'])
        print("-" * 60)
    else:
        print("\n" + "=" * 60)
        print("✗ 任务执行失败")
        print("=" * 60)
        print(f"错误: {result.get('error', '未知错误')}")

    return result


def list_all_teams():
    """列出所有团队"""
    manager = CrewManager()
    teams = manager.list_teams()

    print("\n" + "=" * 60)
    print("所有团队列表")
    print("=" * 60)

    if not teams:
        print("暂无团队")
        return

    for i, team in enumerate(teams, 1):
        print(f"\n{i}. {team['name']}")
        print(f"   ID: {team['team_id']}")
        print(f"   创建时间: {team['created_at']}")
        print(f"   成员数: {len(team['agents'])}")
        print(f"   流程: {team['process']}")
        print(f"   成员: {', '.join([a['role'] for a in team['agents']])}")


def main():
    parser = argparse.ArgumentParser(description="创建团队并执行任务")
    parser.add_argument("--template", "-t", help="使用预定义模板 (dev/research/content/marketing)")
    parser.add_argument("--interactive", "-i", action="store_true", help="交互式创建团队")
    parser.add_argument("--list", "-l", action="store_true", help="列出所有团队")
    parser.add_argument("--task", help="给团队分配任务 (需要配合 --team-id)")
    parser.add_argument("--team-id", help="团队ID")
    parser.add_argument("--expected-output", help="任务期望输出")

    args = parser.parse_args()

    if args.list:
        list_all_teams()
        return

    if args.task:
        if not args.team_id:
            print("错误: 分配任务需要指定 --team-id")
            return

        expected_output = args.expected_output or "完整的任务执行结果"
        assign_task_to_team(args.team_id, args.task, expected_output)
        return

    if args.template:
        team_info = create_predefined_team(args.template)
        if team_info:
            print(f"\n提示: 可以使用以下命令给团队分配任务:")
            print(f"python create_team.py --team-id {team_info['team_id']} --task \"你的任务描述\"")
        return

    if args.interactive:
        team_info = create_team_interactive()
        if team_info:
            print(f"\n提示: 可以使用以下命令给团队分配任务:")
            print(f"python create_team.py --team-id {team_info['team_id']} --task \"你的任务描述\"")
        return

    # 默认显示帮助
    parser.print_help()
    print("\n示例:")
    print("  # 使用模板创建团队")
    print("  python create_team.py --template dev")
    print("\n  # 交互式创建团队")
    print("  python create_team.py --interactive")
    print("\n  # 列出所有团队")
    print("  python create_team.py --list")
    print("\n  # 给团队分配任务")
    print("  python create_team.py --team-id <team_id> --task \"开发一个用户认证系统\"")


if __name__ == "__main__":
    main()
