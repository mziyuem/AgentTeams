"""
测试协作工作流 - 支持 @ 机制和树状协作
"""
from crewai_manager import CrewAIManager
from collaborative_workflow import CollaborativeWorkflow
import uuid


def test_collaborative_workflow():
    """测试协作工作流"""

    # 初始化管理器
    crew_manager = CrewAIManager()
    collaborative_workflow = CollaborativeWorkflow(crew_manager)

    # 创建测试团队
    print("创建测试团队...")
    team = crew_manager.create_team(
        name="小说创作团队（协作测试）",
        agents_config=[
            {
                "role": "写手",
                "goal": "创作优质的小说大纲",
                "backstory": "你是一位经验丰富的网络小说作家，擅长创作新颖有趣的故事大纲。如果需要帮助，可以使用 @角色名 召唤其他人协作。完成后请输出 TASK_COMPLETED_MARKER。"
            },
            {
                "role": "审查员1",
                "goal": "严格审查大纲质量，指出问题",
                "backstory": "你是资深编辑，对小说大纲有严格的质量要求。如果发现问题，使用 @写手 要求修改。审查通过后输出 TASK_COMPLETED_MARKER。"
            },
            {
                "role": "审查员2",
                "goal": "从读者角度审查大纲",
                "backstory": "你是资深读者和评论家，能从读者视角发现大纲的问题。如果有问题使用 @写手 或 @审查员1 讨论。通过后输出 TASK_COMPLETED_MARKER。"
            },
            {
                "role": "读者",
                "goal": "给出读者反馈",
                "backstory": "你是热心读者，会给出真实的阅读感受和建议。完成反馈后输出 TASK_COMPLETED_MARKER。"
            }
        ],
        process="sequential"
    )

    team_id = team["team_id"]
    print(f"团队创建成功: {team_id}")

    # 执行协作工作流
    print("\n开始执行协作工作流...")
    task_id = str(uuid.uuid4())

    result = collaborative_workflow.execute_collaborative_task(
        team_id=team_id,
        task_id=task_id,
        task_description="创作一个番茄小说爆款女频爽文大纲，修仙背景，要求新颖不落俗套，有完整的故事结构和密集的爽点设计。",
        expected_output="完整的小说大纲，包括人物设定、故事大纲、爽点设计等",
        max_depth=10
    )

    print("\n" + "="*80)
    print("协作工作流执行完成")
    print("="*80)
    print(f"状态: {result['status']}")
    print(f"任务ID: {result['task_id']}")

    # 统计协作情况
    total_collaborations = 0
    total_continuations = 0
    for log_entry in result['execution_log']:
        total_collaborations += log_entry.get('collaboration_count', 0)
        total_continuations += log_entry.get('continuation_count', 0)

    print(f"\n协作统计:")
    print(f"  - 总协作次数: {total_collaborations}")
    print(f"  - 总续写次数: {total_continuations}")

    print(f"\n详细结果已保存到: backend/data/results/{team_id}/{task_id}.json")

    # 显示执行日志摘要
    print(f"\n执行日志摘要:")
    for log_entry in result['execution_log']:
        agent = log_entry['agent']
        collab = log_entry.get('collaboration_count', 0)
        cont = log_entry.get('continuation_count', 0)
        print(f"  [{agent}] 协作{collab}次, 续写{cont}次")


def test_simple_collaboration():
    """测试简单的 @ 协作"""
    print("\n" + "="*80)
    print("测试简单协作场景")
    print("="*80)

    crew_manager = CrewAIManager()
    collaborative_workflow = CollaborativeWorkflow(crew_manager)

    # 创建简单团队
    team = crew_manager.create_team(
        name="简单协作测试",
        agents_config=[
            {
                "role": "策划",
                "goal": "制定计划",
                "backstory": "你负责制定计划。如果需要技术评估，使用 @技术 召唤技术人员。完成后输出 TASK_COMPLETED_MARKER。"
            },
            {
                "role": "技术",
                "goal": "提供技术评估",
                "backstory": "你负责技术评估。如果需要设计支持，使用 @设计 召唤设计师。完成后输出 TASK_COMPLETED_MARKER。"
            },
            {
                "role": "设计",
                "goal": "提供设计方案",
                "backstory": "你负责设计。完成后输出 TASK_COMPLETED_MARKER。"
            }
        ],
        process="sequential"
    )

    team_id = team["team_id"]
    task_id = str(uuid.uuid4())

    result = collaborative_workflow.execute_collaborative_task(
        team_id=team_id,
        task_id=task_id,
        task_description="设计一个移动应用的首页",
        expected_output="完整的首页设计方案",
        max_depth=5
    )

    print(f"\n简单协作测试完成: {result['status']}")


if __name__ == "__main__":
    # 测试完整的协作工作流
    test_collaborative_workflow()

    # 测试简单协作
    # test_simple_collaboration()
