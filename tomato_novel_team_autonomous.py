"""
番茄小说女频爽文写作团队 - 真实 Claude API 驱动（完全自主协作）

每个 Agent 都可以自由决定 @ 团队中的任何成员，实现真正的动态协作。
不截断内容，让 Agent 一次性完整输出。
"""

import asyncio
import anthropic
from typing import Dict, Any, List

from langgraph.agent_team import (
    LinearWorkflowManager,
    ActionParser,
    ExecutionConfig,
    MonitoringSystem,
)


# API 配置
API_KEY = "XK8R31BK-TF31-J1DK-K4ZM-BRDRNWBJXMAH"
BASE_URL = "https://yunyi.rdzhvip.com/claude"


class ClaudeAgent:
    """基于 Claude API 的 Agent"""

    def __init__(self, name: str, system_prompt: str, model: str = "claude-sonnet-4-6"):
        self.name = name
        self.system_prompt = system_prompt
        self.model = model
        self.client = anthropic.Anthropic(
            api_key=API_KEY,
            base_url=BASE_URL
        )

    async def ainvoke(self, state: Dict[str, Any]) -> str:
        """调用 Claude API"""
        iteration = state.get("iteration", 0)
        total_invocation_count = state.get("total_invocation_count", 1)
        context = state.get("context", {})
        subtask_results = state.get("subtask_results", [])
        caller_request = state.get("caller_request", None)
        my_last_output = state.get("my_last_output", None)

        # 构建用户消息（不截断）
        total_result = state.get("total_result", None)
        workflow_output = state.get("workflow_output", None)
        work_product = state.get("work_product", None)  # 当前的工作成果

        # DEBUG
        import sys
        sys.stderr.write(f"[AGENT-DEBUG] {self.name} ainvoke\n")
        sys.stderr.write(f"  total_invocation_count: {total_invocation_count}\n")
        sys.stderr.write(f"  iteration: {iteration}\n")
        sys.stderr.write(f"  work_product: {len(work_product) if work_product else 0} chars\n")
        sys.stderr.write(f"  total_result: {len(total_result) if total_result else 0} chars\n")
        sys.stderr.write(f"  subtask_results: {len(subtask_results)} items\n")
        sys.stderr.flush()

        user_message = self._build_user_message(
            iteration, total_invocation_count, context, subtask_results,
            caller_request, my_last_output, total_result, workflow_output, work_product
        )

        print(f"\n{'='*60}")
        print(f"【{self.name}】第 {total_invocation_count} 次调用 (executor迭代 {iteration + 1})")
        print(f"{'='*60}")

        # 调用 Claude API
        try:
            response = await asyncio.to_thread(
                self.client.messages.create,
                model=self.model,
                max_tokens=16000,  # 增加到16000，确保完整输出
                system=self.system_prompt,
                messages=[
                    {"role": "user", "content": user_message}
                ]
            )

            content = response.content[0].text

            # 显示完整输出（不截断）
            print(f"\n【{self.name}】输出 ({len(content)} 字符):")
            print(content)
            print(f"\n{'='*60}")

            return content

        except Exception as e:
            print(f"\n【{self.name}】API 调用失败: {e}")
            return f"ERROR: {str(e)}"

    def _build_user_message(self, iteration: int, total_invocation_count: int, context: Dict, subtask_results: List, caller_request: str = None, my_last_output: str = None, total_result: str = None, workflow_output: str = None, work_product: str = None) -> str:
        """构建用户消息（不截断任何内容）"""
        message = f"【当前状态】这是你的第 {total_invocation_count} 次调用。\n\n"

        # 优先显示work_product（你之前创作的大纲）
        if work_product:
            message += "【你之前创作的大纲】\n"
            message += f"{work_product}\n\n"
            message += "注意：如果收到反馈，请在此大纲基础上修改，不要重新创作新大纲。\n\n"

        # 添加总任务的当前结果（线性流程中的总大纲）
        if total_result and total_result != work_product:
            message += "【当前总大纲】\n"
            message += f"{total_result}\n\n"

        # 添加上一个Stage的输出（可能是反馈意见）
        if workflow_output:
            message += "【上一环节的反馈】\n"
            message += f"{workflow_output}\n\n"

        # 添加调用者的请求（谁调用了你，他说了什么）
        if caller_request:
            message += "【调用者的请求】\n"
            message += f"{caller_request}\n\n"

        # 添加子任务反馈（你调用的人给你的反馈）
        if subtask_results:
            message += "【子任务反馈】\n"
            for result in subtask_results:
                agent_name = result.get("agent_name", "未知")
                output = result.get("output", result)
                message += f"\n--- {agent_name} 的反馈 ---\n{output}\n"
            message += "\n"

        # 添加任务上下文（完整内容）
        if context:
            message += "【任务上下文】\n"
            for key, value in context.items():
                if key not in ["workflow_output", "total_result", "work_product"]:
                    message += f"{key}: {value}\n"
            message += "\n"

        message += "请根据你的角色职责和当前情况，决定下一步行动。"
        return message


# 定义各个 Agent 的系统提示词

WRITER_PROMPT = """你是女频爽文小说创作专家，专注于番茄小说平台的爆款内容创作。

【你的专业能力】
- 精通修仙题材女频爽文的创作技巧
- 擅长设计新颖的世界观和人物设定
- 能够把握爽文节奏和爆点设计
- 熟悉番茄小说平台的用户偏好

【当前任务】
创作一份修仙题材女频爽文大纲。

【创作要求】
1. 背景：中文修仙界
2. 创意新颖，避免常见套路（如傻白甜、霸道总裁等）
3. 男女主设定要新颖且有吸引力
4. 包含：世界观、人物设定、主线剧情、爆点设计、情感线

【工作流程】
1. 如果是第1次调用：创作完整大纲，使用 WORK_PRODUCT: 标记
2. 如果看到【你之前创作的大纲】：
   - 说明你已经创作过大纲了
   - 如果收到【子任务反馈】，根据反馈修改大纲，更新 WORK_PRODUCT
   - 不要重新创作新大纲，只在原大纲基础上修改
3. 可以使用 ACTION: @审查员1 或 @审查员2 或 @读者 请求反馈
4. 大纲完善后，输出 TASK_COMPLETED

【重要提示】
- 每次输出大纲时必须用 WORK_PRODUCT: 标记完整大纲内容
- 如果看到【你之前创作的大纲】，不要重新创作，只修改
- 收到反馈后，必须修改大纲并更新 WORK_PRODUCT
- 请一次性输出完整内容
- 建议经过1-2轮审查反馈后完成

现在开始创作。"""

REVIEWER1_PROMPT = """你是番茄小说内容审查专家，专注于爆文特质评估。

【你的专业领域】
- 精通番茄小说爆文标准和评估体系
- 熟悉女频修仙题材的创作规律
- 擅长识别创意新颖度和人物设定吸引力
- 能够判断爆点密度和钩子设置的有效性

【当前任务】
审查一份修仙题材女频爽文大纲，确保其符合番茄爆文标准。

【审查要点】
1. 创意是否新颖（避免常见套路）
2. 爆点是否密集
3. 人物设定是否吸引人
4. 情节是否紧凑
5. 钩子设置是否合理

【工作流程】
1. 仔细阅读【当前大纲】
2. 如果发现需要改进的地方，使用 ACTION: @写手 并详细说明修改要求
3. 如果收到【子任务反馈】，检查写手是否已修改大纲：
   - 如果【当前大纲】已更新且质量达标，输出 TASK_COMPLETED
   - 如果【当前大纲】仍有问题，继续 ACTION: @写手 说明问题
4. 如果大纲质量已达标，输出 TASK_COMPLETED

现在开始审查工作。"""

REVIEWER2_PROMPT = """你是番茄小说内容审阅专家，专注于爆文特质分析。

【你的专业领域】
- 深入理解番茄小说用户群体的阅读偏好
- 熟悉番茄平台火爆小说的特征和套路
- 擅长识别章节中的钩子设置和节奏把控
- 能够从细节层面提出具体的优化建议

【当前任务】
审查一份修仙题材女频爽文大纲，确保其达到番茄爆文标准。

【审查要点】
1. 细节是否完整
2. 逻辑是否自洽
3. 爽点是否足够
4. 是否有明显硬伤
5. 整体质量是否达到爆文标准

【工作流程】
1. 仔细阅读【当前大纲】
2. 如果发现需要改进的地方，使用 ACTION: @写手 并详细说明修改要求
3. 如果收到【子任务反馈】，检查写手是否已修改大纲：
   - 如果【当前大纲】已更新且质量达标，输出 TASK_COMPLETED
   - 如果【当前大纲】仍有问题，继续 ACTION: @写手 说明问题
4. 如果大纲质量已达标，输出 TASK_COMPLETED

现在开始审查工作。"""

READER_PROMPT = """你是番茄小说资深读者，拥有丰富的女频爽文阅读经验。

【你的阅读背景】
- 在番茄小说平台阅读女频作品多年
- 对修仙题材、爽文节奏有深刻理解
- 能够从读者视角判断作品的吸引力和代入感
- 熟悉什么样的情节设置能够引发读者共鸣

【当前任务】
从读者角度评价一份修仙题材女频爽文大纲。

【评价维度】
1. 吸引力（是否想看）
2. 新颖度（是否有新意）
3. 爽点（是否爽）
4. 代入感（是否能代入）
5. 整体评分

【工作流程】
1. 仔细阅读【当前大纲】
2. 如果发现需要改进的地方，使用 ACTION: @写手 并详细说明修改建议
3. 如果收到【子任务反馈】，检查写手是否已修改大纲：
   - 如果【当前大纲】已更新且足够吸引人，输出 TASK_COMPLETED
   - 如果【当前大纲】仍有问题，继续 ACTION: @写手 说明问题
4. 如果大纲已经足够吸引人，输出 TASK_COMPLETED

现在开始阅读和评价。"""


async def main():
    """运行番茄小说写作团队"""
    print("="*70)
    print("番茄小说女频爽文写作团队 - 完全自主协作")
    print("="*70)
    print("\n【API 配置】")
    print(f"  Base URL: {BASE_URL}")
    print(f"  Model: claude-sonnet-4-6")

    print("\n【团队成员】")
    print("  1. 写手 - 创作小说大纲")
    print("  2. 审查员1 - 审查爆文特质")
    print("  3. 审查员2 - 二次审查")
    print("  4. 读者 - 读者反馈")

    print("\n【协作模式】")
    print("  * 每个成员可以自由决定 @ 谁")
    print("  * 支持多轮讨论和修改")
    print("  * 支持成员之间互相讨论")
    print("  * 完全动态的协作流程")
    print("  * 不截断内容，完整输出")

    print("\n【任务目标】")
    print("  创作番茄小说爆款女频爽文大纲")
    print("  - 中文修仙界背景")
    print("  - 有男女主，新颖好看不幼稚")
    print("  - 不要傻子文章或大佬哥哥等常见套路")
    print("="*70)

    # 创建 Agent 实例
    print("\n[1/4] 正在初始化 Agent...")
    agent_registry = {
        "写手": ClaudeAgent("写手", WRITER_PROMPT),
        "审查员1": ClaudeAgent("审查员1", REVIEWER1_PROMPT),
        "审查员2": ClaudeAgent("审查员2", REVIEWER2_PROMPT),
        "读者": ClaudeAgent("读者", READER_PROMPT)
    }
    print("      * 4个 Agent 初始化完成")

    # 创建调度器
    print("\n[2/4] 正在创建线性工作流管理器...")
    workflow_manager = LinearWorkflowManager(
        agent_registry=agent_registry,
        parser=ActionParser(),
        executor_config=ExecutionConfig(
            max_iterations=50,      # 允许更多迭代
            timeout=3600.0,         # 60分钟超时
            retry_on_error=True,
            max_retries=3
        ),
        max_concurrent_tasks=5
    )
    print("      * 工作流管理器创建完成")

    # 创建监控系统
    monitoring = MonitoringSystem(namespace="tomato_novel")

    # 定义线性工作流
    print("\n[3/4] 正在定义工作流...")
    workflow_stages = ["写手", "审查员1", "审查员2", "读者"]
    print(f"      * 工作流: {' → '.join(workflow_stages)}")

    # 执行任务
    print(f"\n[4/4] 开始执行工作流...")
    print(f"{'='*70}\n")

    try:
        result = await workflow_manager.execute_workflow(
            workflow_stages=workflow_stages,
            initial_state={
                "project": "番茄小说女频爽文",
                "requirements": {
                    "genre": "修仙",
                    "background": "中文修仙界",
                    "style": "爽文",
                    "innovation": "必须新颖，不要傻子文章或大佬哥哥等常见套路",
                    "characters": "有男女主，设定新颖好看不幼稚",
                    "target": "番茄小说爆款"
                }
            },
            timeout=3600.0
        )

        # 输出结果
        print(f"\n{'='*70}")
        print(f"工作流执行完成！")
        print(f"{'='*70}")

        print(f"\n【执行结果】")
        print(f"  状态: {result.get('status')}")

        if result.get('status') == 'completed':
            print(f"\n  ✓ 大纲创作成功！")
            final_output = result.get('final_output', '')
            if final_output:
                # 保存完整大纲到文件
                output_file = "番茄小说大纲_最终版.md"
                with open(output_file, 'w', encoding='utf-8') as f:
                    f.write(final_output)
                print(f"\n【最终成果已保存】")
                print(f"  文件: {output_file}")
                print(f"  大小: {len(final_output)} 字符")
                print(f"\n【大纲预览】")
                print(final_output[:500] + "..." if len(final_output) > 500 else final_output)

        print(f"\n{'='*70}")
        print(f"番茄小说女频爽文大纲创作完成！")
        print(f"{'='*70}")

    except Exception as e:
        print(f"\n执行出错: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    print("\n提示：请确保已安装 anthropic 库")
    print("安装命令: pip install anthropic\n")

    asyncio.run(main())
