#!/usr/bin/env python3
"""
完整示例：创建团队并执行任务
演示所有功能的使用
"""
import sys
from pathlib import Path

# 添加后端路径
backend_path = Path(__file__).parent.parent / "backend"
sys.path.insert(0, str(backend_path))

from enhanced_crew_manager import EnhancedCrewManager
from collaboration import CollaborationManager


def example_1_basic_team():
    """示例 1: 创建基础团队并执行简单任务"""
    print("\n" + "="*70)
    print("示例 1: 创建基础开发团队")
    print("="*70)

    manager = EnhancedCrewManager()

    # 创建团队
    team = manager.create_team(
        name="基础开发团队",
        agents_config=[
            {
                "role": "全栈工程师",
                "goal": "独立完成开发任务",
                "backstory": "你是一位经验丰富的全栈工程师，能够独立完成前后端开发"
            }
        ],
        enable_collaboration=False
    )

    print(f"\n✓ 团队创建成功")
    print(f"  团队ID: {team['team_id']}")
    print(f"  团队名称: {team['name']}")
    print(f"  成员: {team['agents'][0]['role']}")

    return team


def example_2_collaborative_team():
    """示例 2: 创建协作团队"""
    print("\n" + "="*70)
    print("示例 2: 创建协作开发团队（3人）")
    print("="*70)

    manager = EnhancedCrewManager()

    team = manager.create_team(
        name="协作开发团队",
        agents_config=[
            {
                "role": "产品经理",
                "goal": "分析需求并制定产品方案",
                "backstory": "你是一位经验丰富的产品经理，擅长需求分析和方案设计。你注重细节，善于沟通。"
            },
            {
                "role": "开发工程师",
                "goal": "实现高质量的产品功能",
                "backstory": "你是一位资深开发工程师，精通多种编程语言和框架。你追求代码质量和性能。"
            },
            {
                "role": "测试工程师",
                "goal": "确保产品质量和稳定性",
                "backstory": "你是一位细心的测试工程师，善于发现问题。你有丰富的测试经验和质量意识。"
            }
        ],
        process="sequential",
        enable_collaboration=True
    )

    print(f"\n✓ 团队创建成功")
    print(f"  团队ID: {team['team_id']}")
    print(f"  团队名称: {team['name']}")
    print(f"  成员数: {len(team['agents'])}")
    print(f"  协作流程: {team['process']}")
    print(f"\n  成员列表:")
    for i, agent in enumerate(team['agents'], 1):
        print(f"    {i}. {agent['role']} - {agent['goal']}")

    return team


def example_3_task_execution():
    """示例 3: 执行任务并展示协作"""
    print("\n" + "="*70)
    print("示例 3: 执行任务并展示协作过程")
    print("="*70)

    manager = EnhancedCrewManager()

    # 创建团队
    team = manager.create_team(
        name="任务执行演示团队",
        agents_config=[
            {
                "role": "需求分析师",
                "goal": "分析和整理用户需求",
                "backstory": "你擅长与客户沟通，能够准确理解和整理需求"
            },
            {
                "role": "架构师",
                "goal": "设计系统架构",
                "backstory": "你精通系统设计，能够设计出高性能、可扩展的架构"
            },
            {
                "role": "开发者",
                "goal": "实现功能代码",
                "backstory": "你是资深开发者，代码质量高，注重最佳实践"
            },
            {
                "role": "审查员",
                "goal": "审查代码和文档质量",
                "backstory": "你严格把关质量，善于发现问题并提出改进建议"
            }
        ],
        enable_collaboration=True
    )

    print(f"\n✓ 团队创建成功: {team['name']}")
    print(f"  团队ID: {team['team_id']}")

    # 执行任务
    print("\n" + "-"*70)
    print("开始执行任务...")
    print("-"*70)

    result = manager.assign_task_with_pipeline(
        team_id=team['team_id'],
        task_description="开发一个用户认证系统，包含注册、登录、密码重置功能",
        expected_output="完整的用户认证系统设计文档和实现代码"
    )

    if result['status'] == 'success':
        print("\n✓ 任务执行成功!")
        print(f"\n最终结果:")
        print("-"*70)
        print(result['result'])
        print("-"*70)

        if 'collaboration_stats' in result:
            stats = result['collaboration_stats']
            print(f"\n协作统计:")
            print(f"  任务交接次数: {stats.get('total_handoffs', 0)}")
            print(f"  审查次数: {stats.get('total_reviews', 0)}")
            print(f"  返工次数: {stats.get('total_reworks', 0)}")
            print(f"  审查通过率: {stats.get('approval_rate', 0)}%")

    return team, result


def example_4_collaboration_features():
    """示例 4: 演示协作功能"""
    print("\n" + "="*70)
    print("示例 4: 演示协作功能（交接、审查、返工）")
    print("="*70)

    team_id = "demo_team"
    collab = CollaborationManager(team_id)

    # 1. 任务交接
    print("\n1. 任务交接")
    print("-"*70)
    handoff = collab.handoff_task(
        from_agent="产品经理",
        to_agent="开发工程师",
        task_info={
            "description": "实现用户登录功能",
            "output": "需求文档和原型图已完成",
            "notes": "请注意密码加密和会话管理"
        }
    )
    print(f"✓ 任务已从 {handoff['from_agent']} 交接给 {handoff['to_agent']}")
    print(f"  交接ID: {handoff['id']}")
    print(f"  状态: {handoff['status']}")

    # 2. 工作审查
    print("\n2. 工作审查")
    print("-"*70)
    review = collab.review_work(
        reviewer="测试工程师",
        reviewee="开发工程师",
        work_info={
            "feature": "用户登录",
            "files": ["login.py", "auth.py"]
        },
        approved=False,
        feedback="密码加密方式需要改进，建议使用 bcrypt 而不是 MD5"
    )
    print(f"✓ {review['reviewer']} 审查了 {review['reviewee']} 的工作")
    print(f"  审查结果: {'通过' if review['approved'] else '不通过'}")
    print(f"  反馈意见: {review['feedback']}")

    # 3. 请求返工
    print("\n3. 请求返工")
    print("-"*70)
    rework = collab.request_rework(
        agent="开发工程师",
        original_work={
            "files": ["login.py"],
            "issue": "密码加密方式不安全"
        },
        feedback="请使用 bcrypt 库进行密码加密，并添加盐值",
        priority="high"
    )
    print(f"✓ 已向 {rework['agent']} 请求返工")
    print(f"  返工ID: {rework['id']}")
    print(f"  优先级: {rework['priority']}")
    print(f"  状态: {rework['status']}")

    # 4. 完成返工
    print("\n4. 完成返工")
    print("-"*70)
    completed = collab.complete_rework(
        rework_id=rework['id'],
        new_output="已使用 bcrypt 加密密码，添加了随机盐值，并更新了单元测试"
    )
    print(f"✓ 返工已完成")
    print(f"  完成时间: {completed['completed_at']}")
    print(f"  新输出: {completed['new_output']}")

    # 5. 获取协作统计
    print("\n5. 协作统计")
    print("-"*70)
    stats = collab.get_collaboration_stats()
    print(f"总交接次数: {stats['total_handoffs']}")
    print(f"总审查次数: {stats['total_reviews']}")
    print(f"总返工次数: {stats['total_reworks']}")
    print(f"审查通过率: {stats['approval_rate']}%")
    print(f"返工完成率: {stats['rework_completion_rate']}%")

    if stats['collaboration_patterns']:
        print(f"\n协作模式:")
        for pattern, data in stats['collaboration_patterns'].items():
            print(f"  {pattern}: {data['total_interactions']} 次交互")


def example_5_memory_system():
    """示例 5: 演示记忆系统"""
    print("\n" + "="*70)
    print("示例 5: 演示记忆系统")
    print("="*70)

    manager = EnhancedCrewManager()

    # 创建团队
    team = manager.create_team(
        name="记忆演示团队",
        agents_config=[
            {
                "role": "数据分析师",
                "goal": "分析数据并提供洞察",
                "backstory": "你擅长数据分析和可视化"
            }
        ]
    )

    team_id = team['team_id']
    memory = manager.team_memories[team_id]

    # 添加一些经验
    print("\n添加工作经验...")
    for i in range(3):
        memory.update_agent_memory(
            "数据分析师",
            {
                "task": f"分析任务 {i+1}",
                "summary": f"完成了第 {i+1} 个数据分析任务",
                "skill": "数据可视化" if i == 0 else "统计分析"
            }
        )

    # 获取 Agent 上下文
    print("\n获取 Agent 历史上下文:")
    print("-"*70)
    context = memory.get_agent_context("数据分析师")
    print(context)

    # 查看记忆数据
    print("\n记忆数据:")
    print("-"*70)
    agent_mem = memory.memory["agent_memories"]["数据分析师"]
    print(f"完成任务数: {agent_mem['tasks_done']}")
    print(f"掌握技能: {', '.join(agent_mem['skills_learned'])}")
    print(f"经验记录数: {len(agent_mem['experiences'])}")


def main():
    """运行所有示例"""
    print("\n" + "="*70)
    print("🏢 多团队协作办公室系统 - 完整示例")
    print("="*70)

    examples = [
        ("基础团队", example_1_basic_team),
        ("协作团队", example_2_collaborative_team),
        ("任务执行", example_3_task_execution),
        ("协作功能", example_4_collaboration_features),
        ("记忆系统", example_5_memory_system)
    ]

    print("\n可用示例:")
    for i, (name, _) in enumerate(examples, 1):
        print(f"  {i}. {name}")
    print(f"  0. 运行所有示例")

    choice = input("\n请选择要运行的示例 (0-5): ").strip()

    if choice == "0":
        for name, func in examples:
            try:
                func()
                input("\n按回车继续下一个示例...")
            except Exception as e:
                print(f"\n❌ 示例执行失败: {e}")
                import traceback
                traceback.print_exc()
    elif choice.isdigit() and 1 <= int(choice) <= len(examples):
        name, func = examples[int(choice) - 1]
        try:
            func()
        except Exception as e:
            print(f"\n❌ 示例执行失败: {e}")
            import traceback
            traceback.print_exc()
    else:
        print("无效的选择")

    print("\n" + "="*70)
    print("示例运行完成！")
    print("="*70)


if __name__ == "__main__":
    main()
