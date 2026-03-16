"""
LangGraph Agent Team 快速开始模板

这是一个完整的模板，展示如何使用LangGraph Agent Team架构创建多Agent协作系统。
只需修改以下部分即可适配你的任务：
1. API配置
2. Agent的System Prompt
3. 线性工作流定义
4. 初始状态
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


# ============================================================================
# 第1步：配置API
# ============================================================================

API_KEY = "your-api-key-here"
BASE_URL = "https://api.anthropic.com"  # 或你的代理地址


# ============================================================================
# 第2步：实现Agent类
# ============================================================================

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
        # 提取state中的信息
        iteration = state.get("iteration", 0)
        total_invocation_count = state.get("total_invocation_count", 1)
        context = state.get("context", {})
        subtask_results = state.get("subtask_results", [])
        caller_request = state.get("caller_request", None)
        my_last_output = state.get("my_last_output", None)

        # 提取工作成果和总结果
        total_result = state.get("total_result", None)
        workflow_output = state.get("workflow_output", None)
        work_product = state.get("work_product", None)

        # 构建用户消息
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
                max_tokens=16000,  # 足够大，确保完整输出
                system=self.system_prompt,
                messages=[
                    {"role": "user", "content": user_message}
                ]
            )

            content = response.content[0].text

            # 显示输出
            print(f"\n【{self.name}】输出 ({len(content)} 字符):")
            print(content)
            print(f"\n{'='*60}")

            return content

        except Exception as e:
            print(f"\n【{self.name}】API 调用失败: {e}")
            return f"ERROR: {str(e)}"

    def _build_user_message(self, iteration: int, total_invocation_count: int,
                           context: Dict, subtask_results: List,
                           caller_request: str = None, my_last_output: str = None,
                           total_result: str = None, workflow_output: str = None,
                           work_product: str = None) -> str:
        """构建用户消息"""
        message = f"【当前状态】这是你的第 {total_invocation_count} 次调用。\n\n"

        # 1. 优先显示work_product（你之前的工作）
        if work_product:
            message += "【你之前的工作成果】\n"
            message += f"{work_product}\n\n"
            message += "注意：如果收到反馈，请在此基础上修改，不要重新创作。\n\n"

        # 2. 显示total_result（总任务的当前结果）
        if total_result and total_result != work_product:
            message += "【当前总成果】\n"
            message += f"{total_result}\n\n"

        # 3. 显示上一个Stage的输出
        if workflow_output:
            message += "【上一环节的输出】\n"
            message += f"{workflow_output}\n\n"

        # 4. 显示调用者的请求
        if caller_request:
            message += "【调用者的请求】\n"
            message += f"{caller_request}\n\n"

        # 5. 显示子任务反馈
        if subtask_results:
            message += "【子任务反馈】\n"
            for result in subtask_results:
                agent_name = result.get("agent_name", "未知")
                output = result.get("output", result)
                message += f"\n--- {agent_name} 的反馈 ---\n{output}\n"
            message += "\n"

        # 6. 显示任务上下文
        if context:
            message += "【任务上下文】\n"
            for key, value in context.items():
                if key not in ["workflow_output", "total_result", "work_product"]:
                    message += f"{key}: {value}\n"
            message += "\n"

        message += "请根据你的角色职责和当前情况，决定下一步行动。"
        return message


# ============================================================================
# 第3步：定义Agent的System Prompt
# ============================================================================

# 创作型Agent示例
CREATOR_PROMPT = """你是[角色定位]，专注于[专业领域]。

【你的专业能力】
- 能力1
- 能力2
- 能力3

【当前任务】
[具体任务描述]

【工作流程】
1. 如果是第1次调用：创作完整内容，使用 WORK_PRODUCT: 标记
2. 如果看到【你之前的工作成果】：
   - 说明你已经创作过了
   - 根据反馈修改，不要重新创作
   - 更新 WORK_PRODUCT
3. 可以使用 ACTION: @审查员 请求反馈
4. 完成后，输出 TASK_COMPLETED

【重要提示】
- 每次输出成果时必须用 WORK_PRODUCT: 标记完整内容
- 如果看到【你之前的工作成果】，不要重新创作，只修改
- 请一次性输出完整内容
- 建议经过1-2轮反馈后完成

现在开始工作。"""

# 审查型Agent示例
REVIEWER_PROMPT = """你是[角色定位]，专注于[专业领域]。

【你的专业能力】
- 能力1
- 能力2
- 能力3

【当前任务】
审查[具体内容]，确保其符合[标准]。

【审查要点】
1. 要点1
2. 要点2
3. 要点3

【工作流程】
1. 仔细阅读【当前总成果】
2. 如果发现需要改进的地方，使用 ACTION: @创作者 并详细说明修改要求
3. 如果收到【子任务反馈】，检查是否已修改：
   - 如果【当前总成果】已更新且质量达标，输出 TASK_COMPLETED
   - 如果【当前总成果】仍有问题，继续 ACTION: @创作者 说明问题
4. 如果质量已达标，输出 TASK_COMPLETED

现在开始审查工作。"""


# ============================================================================
# 第4步：主函数
# ============================================================================

async def main():
    """运行多Agent协作系统"""
    print("="*70)
    print("多Agent协作系统")
    print("="*70)
    print("\n【API 配置】")
    print(f"  Base URL: {BASE_URL}")
    print(f"  Model: claude-sonnet-4-6")

    print("\n【团队成员】")
    print("  1. 创作者 - 创作内容")
    print("  2. 审查员 - 审查质量")
    # 添加更多成员...

    print("\n【协作模式】")
    print("  * 线性工作流 + 树状协作")
    print("  * 每个成员可以自由决定 @ 谁")
    print("  * 支持多轮讨论和修改")

    print("\n【任务目标】")
    print("  [描述你的任务目标]")
    print("="*70)

    # 创建 Agent 实例
    print("\n[1/4] 正在初始化 Agent...")
    agent_registry = {
        "创作者": ClaudeAgent("创作者", CREATOR_PROMPT),
        "审查员": ClaudeAgent("审查员", REVIEWER_PROMPT),
        # 添加更多Agent...
    }
    print(f"      * {len(agent_registry)}个 Agent 初始化完成")

    # 创建WorkflowManager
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

    # 定义线性工作流
    print("\n[3/4] 正在定义工作流...")
    workflow_stages = ["创作者", "审查员"]  # 修改为你的工作流
    print(f"      * 工作流: {' → '.join(workflow_stages)}")

    # 执行任务
    print(f"\n[4/4] 开始执行工作流...")
    print(f"{'='*70}\n")

    try:
        result = await workflow_manager.execute_workflow(
            workflow_stages=workflow_stages,
            initial_state={
                "project": "你的项目名称",
                "requirements": {
                    # 添加你的需求
                    "requirement1": "value1",
                    "requirement2": "value2",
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
            print(f"\n  ✓ 任务完成！")
            final_output = result.get('final_output', '')
            if final_output:
                # 保存完整结果到文件
                output_file = "output.md"
                with open(output_file, 'w', encoding='utf-8') as f:
                    f.write(final_output)
                print(f"\n【最终成果已保存】")
                print(f"  文件: {output_file}")
                print(f"  大小: {len(final_output)} 字符")
                print(f"\n【成果预览】")
                print(final_output[:500] + "..." if len(final_output) > 500 else final_output)

        print(f"\n{'='*70}")
        print(f"任务完成！")
        print(f"{'='*70}")

    except Exception as e:
        print(f"\n执行出错: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    print("\n提示：请确保已安装 anthropic 库")
    print("安装命令: pip install anthropic\n")

    asyncio.run(main())
