"""
真正的团队协作工作流
支持 @机制、轮询续写、树状协作
"""
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
import json
import re
from pathlib import Path
from crewai import Task, Crew, Process


class CollaborativeWorkflow:
    """协作工作流管理器 - 支持动态 @ 机制和树状协作"""

    def __init__(self, crew_manager):
        self.crew_manager = crew_manager
        self.completion_marker = "TASK_COMPLETED_MARKER"
        self.mention_pattern = re.compile(r'@(\S+)')  # 匹配 @角色名

    def execute_collaborative_task(self,
                                   team_id: str,
                                   task_id: str,
                                   task_description: str,
                                   expected_output: str,
                                   max_depth: int = 10) -> Dict[str, Any]:
        """
        执行协作任务

        Args:
            team_id: 团队ID
            task_id: 任务ID
            task_description: 任务描述
            expected_output: 期望输出
            max_depth: 最大协作深度（防止无限递归）

        Returns:
            任务执行结果
        """
        if team_id not in self.crew_manager.active_crews:
            return {"error": "团队不存在"}

        crew = self.crew_manager.active_crews[team_id]
        agents = crew.agents

        if not agents:
            return {"error": "团队没有 Agent"}

        # 创建任务结果目录
        team_results_dir = self.crew_manager.results_dir / team_id
        team_results_dir.mkdir(exist_ok=True)
        task_result_file = team_results_dir / f"{task_id}.json"

        # 初始化任务结果
        task_result = {
            "task_id": task_id,
            "team_id": team_id,
            "description": task_description,
            "expected_output": expected_output,
            "status": "in_progress",
            "started_at": datetime.now().isoformat(),
            "execution_log": [],  # 详细的执行日志
            "collaboration_tree": [],  # 协作树结构
            "final_result": None
        }
        self._save_result(task_result_file, task_result)

        # 构建 Agent 映射
        agent_map = {agent.role: agent for agent in agents}

        print(f"\n{'='*80}")
        print(f"开始协作任务执行")
        print(f"团队: {team_id}")
        print(f"任务: {task_description[:100]}...")
        print(f"{'='*80}\n")

        # 线性执行主流程，但每个 Agent 可以触发树状协作
        for i, agent in enumerate(agents):
            step_num = i + 1
            print(f"\n{'='*80}")
            print(f"主流程 Step {step_num}/{len(agents)}: {agent.role}")
            print(f"{'='*80}\n")

            # 获取前面所有 Agent 的输出作为上下文
            context = self._build_context(task_result["execution_log"])

            # 执行 Agent 任务（支持 @ 机制和轮询续写）
            agent_result = self._execute_agent_with_collaboration(
                agent=agent,
                agent_map=agent_map,
                task_description=task_description,
                expected_output=expected_output,
                context=context,
                team_id=team_id,
                task_result=task_result,
                task_result_file=task_result_file,
                depth=0,
                max_depth=max_depth,
                parent_agent=None
            )

            # 记录到主流程日志
            task_result["execution_log"].append({
                "step": step_num,
                "agent": agent.role,
                "output": agent_result["final_output"],
                "collaboration_count": agent_result["collaboration_count"],
                "continuation_count": agent_result["continuation_count"],
                "completed_at": datetime.now().isoformat()
            })

            self._save_result(task_result_file, task_result)

        # 所有主流程 Agent 完成
        task_result["status"] = "completed"
        task_result["completed_at"] = datetime.now().isoformat()
        task_result["final_result"] = task_result["execution_log"][-1]["output"]
        self._save_result(task_result_file, task_result)

        print(f"\n{'='*80}")
        print(f"协作任务完成")
        print(f"{'='*80}\n")

        return task_result

    def _execute_agent_with_collaboration(self,
                                         agent,
                                         agent_map: Dict[str, Any],
                                         task_description: str,
                                         expected_output: str,
                                         context: str,
                                         team_id: str,
                                         task_result: Dict,
                                         task_result_file: Path,
                                         depth: int,
                                         max_depth: int,
                                         parent_agent: Optional[str]) -> Dict[str, Any]:
        """
        执行单个 Agent 的任务，支持 @ 机制和轮询续写

        Returns:
            {
                "final_output": str,  # 最终输出
                "collaboration_count": int,  # 协作次数
                "continuation_count": int,  # 续写次数
                "collaboration_tree": list  # 协作树
            }
        """
        if depth >= max_depth:
            print(f"[警告] {agent.role} 达到最大协作深度 {max_depth}，停止递归")
            return {
                "final_output": f"[达到最大协作深度]",
                "collaboration_count": 0,
                "continuation_count": 0,
                "collaboration_tree": []
            }

        agent_role = agent.role
        collaboration_count = 0
        continuation_count = 0
        collaboration_tree = []

        # 构建任务描述
        if parent_agent:
            full_task_desc = f"你被 @{parent_agent} 召唤来协作。\n\n{task_description}\n\n上下文：\n{context}\n\n完成后请输出 '{self.completion_marker}' 或使用 @角色名 召唤其他人协作。"
        else:
            full_task_desc = f"{task_description}\n\n上下文：\n{context}\n\n完成后请输出 '{self.completion_marker}' 或使用 @角色名 召唤其他人协作。"

        self.crew_manager.update_agent_state(team_id, agent_role, "working", f"执行任务（深度{depth}）")

        # 第一次执行
        output = self._execute_single_call(agent, full_task_desc, expected_output)
        continuation_count += 1

        print(f"\n[{agent_role}] 初始输出长度: {len(output)} 字符")

        # 主循环：处理续写和 @ 机制
        iteration = 0
        max_iterations = 50  # 防止无限循环

        while iteration < max_iterations:
            iteration += 1

            # 检查是否完成
            if self._has_completion_marker(output):
                print(f"[{agent_role}] ✓ 检测到完成标记，任务完成")
                break

            # 检查是否有 @ 召唤
            mentions = self._extract_mentions(output)

            if mentions:
                # 有 @ 召唤，处理协作
                print(f"[{agent_role}] 检测到 @ 召唤: {mentions}")

                for mentioned_role in mentions:
                    if mentioned_role not in agent_map:
                        print(f"[{agent_role}] 警告: @{mentioned_role} 不存在，跳过")
                        continue

                    collaboration_count += 1
                    mentioned_agent = agent_map[mentioned_role]

                    print(f"\n{'  '*depth}↳ [{agent_role}] 召唤 @{mentioned_role} 协作")

                    # 递归执行被召唤的 Agent
                    collab_result = self._execute_agent_with_collaboration(
                        agent=mentioned_agent,
                        agent_map=agent_map,
                        task_description=f"协助 {agent_role} 完成任务。{agent_role} 的要求：\n{output}",
                        expected_output=expected_output,
                        context=output,
                        team_id=team_id,
                        task_result=task_result,
                        task_result_file=task_result_file,
                        depth=depth + 1,
                        max_depth=max_depth,
                        parent_agent=agent_role
                    )

                    collaboration_tree.append({
                        "mentioned_agent": mentioned_role,
                        "depth": depth + 1,
                        "result": collab_result
                    })

                    # 将协作结果反馈给当前 Agent
                    feedback = collab_result["final_output"]
                    print(f"\n{'  '*depth}↲ [{mentioned_role}] 完成协作，返回给 {agent_role}")

                    feedback_task_desc = f"@{mentioned_role} 已完成你的要求，以下是反馈：\n\n{feedback}\n\n请根据反馈继续你的工作。完成后输出 '{self.completion_marker}' 或继续 @其他人。"

                    self.crew_manager.update_agent_state(team_id, agent_role, "working", f"处理协作反馈（深度{depth}）")

                    output = self._execute_single_call(agent, feedback_task_desc, expected_output)
                    continuation_count += 1

                    print(f"[{agent_role}] 处理反馈后输出长度: {len(output)} 字符")

            else:
                # 没有 @ 召唤，但也没有完成标记，需要续写
                print(f"[{agent_role}] 输出不完整且无 @ 召唤，请求续写（第{continuation_count}次）")

                self.crew_manager.update_agent_state(team_id, agent_role, "working", f"续写中（第{continuation_count}次）")

                continuation_task_desc = f"继续完成你的工作。你之前的输出：\n\n...{output[-500:]}\n\n请继续写，完成后输出 '{self.completion_marker}' 或 @其他人协作。"

                new_output = self._execute_single_call(agent, continuation_task_desc, expected_output)
                output = output + "\n\n" + new_output
                continuation_count += 1

                print(f"[{agent_role}] 续写完成，当前总长度: {len(output)} 字符")

        if iteration >= max_iterations:
            print(f"[{agent_role}] ⚠ 达到最大迭代次数 {max_iterations}，强制结束")

        self.crew_manager.update_agent_state(team_id, agent_role, "idle", f"完成（协作{collaboration_count}次，续写{continuation_count}次）")

        return {
            "final_output": output,
            "collaboration_count": collaboration_count,
            "continuation_count": continuation_count,
            "collaboration_tree": collaboration_tree
        }

    def _execute_single_call(self, agent, task_description: str, expected_output: str) -> str:
        """执行单次 Agent 调用"""
        task = Task(
            description=task_description,
            expected_output=expected_output,
            agent=agent
        )

        crew = Crew(
            agents=[agent],
            tasks=[task],
            process=Process.sequential,
            verbose=True,
            memory=False
        )

        try:
            result = crew.kickoff()
            return str(result)
        except Exception as e:
            print(f"[错误] Agent 执行失败: {e}")
            import traceback
            traceback.print_exc()
            return f"[执行失败: {str(e)}]"

    def _has_completion_marker(self, output: str) -> bool:
        """检查输出是否包含完成标记"""
        markers = [self.completion_marker, "全部完成", "任务完成", "COMPLETE", "DONE"]
        return any(marker in output for marker in markers)

    def _extract_mentions(self, output: str) -> List[str]:
        """提取输出中的 @ 召唤"""
        matches = self.mention_pattern.findall(output)
        # 去重并保持顺序
        seen = set()
        result = []
        for match in matches:
            if match not in seen:
                seen.add(match)
                result.append(match)
        return result

    def _build_context(self, execution_log: List[Dict]) -> str:
        """构建上下文（前面所有 Agent 的输出）"""
        if not execution_log:
            return ""

        context_parts = []
        for log_entry in execution_log[-3:]:  # 只取最近3个
            agent = log_entry["agent"]
            output = log_entry["output"]
            context_parts.append(f"[{agent}]:\n{output[:500]}...")

        return "\n\n".join(context_parts)

    def _save_result(self, file_path: Path, result: Dict):
        """保存结果到文件"""
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
