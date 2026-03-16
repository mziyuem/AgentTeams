"""
测试迭代工作流
"""
from crewai_manager import CrewAIManager
from iterative_workflow import IterativeWorkflow
import uuid


def test_iterative_workflow():
    """测试迭代工作流"""

    # 初始化管理器
    crew_manager = CrewAIManager()
    iterative_workflow = IterativeWorkflow(crew_manager)

    # 创建测试团队
    print("创建测试团队...")
    team = crew_manager.create_team(
        name="小说创作团队（迭代测试）",
        agents_config=[
            {
                "role": "写手",
                "goal": "创作优质的小说大纲",
                "backstory": "你是一位经验丰富的网络小说作家，擅长创作新颖有趣的故事大纲。"
            },
            {
                "role": "审查员1",
                "goal": "严格审查大纲质量，指出问题",
                "backstory": "你是资深编辑，对小说大纲有严格的质量要求。你会仔细检查大纲的完整性、创新性和爽点密度。"
            },
            {
                "role": "审查员2",
                "goal": "从读者角度审查大纲",
                "backstory": "你是资深读者和评论家，能从读者视角发现大纲的问题。"
            },
            {
                "role": "读者",
                "goal": "给出读者反馈",
                "backstory": "你是热心读者，会给出真实的阅读感受和建议。"
            }
        ],
        process="sequential"
    )

    team_id = team["team_id"]
    print(f"团队创建成功: {team_id}")

    # 执行迭代工作流
    print("\n开始执行迭代工作流...")
    task_id = str(uuid.uuid4())

    result = iterative_workflow.execute_with_review_loop(
        team_id=team_id,
        task_id=task_id,
        task_description="创作一个番茄小说爆款女频爽文大纲，修仙背景，要求新颖不落俗套，有完整的故事结构和密集的爽点设计。",
        expected_output="完整的小说大纲，包括人物设定、故事大纲、爽点设计等",
        max_iterations=3
    )

    print("\n" + "="*60)
    print("工作流执行完成")
    print("="*60)
    print(f"状态: {result['status']}")
    print(f"总迭代次数: {result['total_iterations']}")
    print(f"任务ID: {result['task_id']}")

    if result['status'] == 'completed':
        print("\n✓ 审查通过！")
        print(f"\n最终结果预览（前500字符）：")
        print(result['final_result'][:500])
    else:
        print("\n✗ 达到最大迭代次数，未通过审查")

    print(f"\n详细结果已保存到: backend/data/results/{team_id}/{task_id}.json")


if __name__ == "__main__":
    test_iterative_workflow()
