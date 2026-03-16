"""
迭代式工作流 - 支持审查反馈和修改循环
"""
from typing import List, Dict, Any, Optional
from datetime import datetime
import json
from pathlib import Path


class IterativeWorkflow:
    """迭代式工作流管理器 - 支持审查-修改循环"""

    def __init__(self, crew_manager):
        """
        初始化迭代工作流

        Args:
            crew_manager: CrewAIManager 实例
        """
        self.crew_manager = crew_manager

    def execute_with_review_loop(self,
                                  team_id: str,
                                  task_id: str,
                                  task_description: str,
                                  expected_output: str,
                                  max_iterations: int = 3) -> Dict[str, Any]:
        """
        执行带审查循环的工作流

        工作流程：
        1. 写手创作
        2. 审查员审查
        3. 如果有问题，返回写手修改（最多 max_iterations 次）
        4. 通过后，读者反馈

        Args:
            team_id: 团队ID
            task_id: 任务ID
            task_description: 任务描述
            expected_output: 期望输出
            max_iterations: 最大迭代次数

        Returns:
            工作流执行结果
        """
        from crewai import Task, Crew, Process

        if team_id not in self.crew_manager.active_crews:
            return {"error": "团队不存在"}

        crew = self.crew_manager.active_crews[team_id]
        agents = crew.agents

        # 假设角色顺序：写手、审查员1、审查员2、读者
        if len(agents) < 4:
            return {"error": "团队至少需要4个角色：写手、审查员1、审查员2、读者"}

        writer = agents[0]
        reviewer1 = agents[1]
        reviewer2 = agents[2]
        reader = agents[3]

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
            "iterations": [],
            "final_result": None
        }
        self._save_result(task_result_file, task_result)

        iteration = 0
        writer_output = None
        review_passed = False

        completion_marker = "TASK_COMPLETED_MARKER"

        while iteration < max_iterations and not review_passed:
            iteration += 1
            print(f"\n{'='*60}")
            print(f"开始第 {iteration} 轮迭代")
            print(f"{'='*60}\n")

            iteration_data = {
                "iteration": iteration,
                "started_at": datetime.now().isoformat(),
                "steps": []
            }

            # Step 1: 写手创作（或修改）
            if iteration == 1:
                writer_task_desc = f"{task_description}\n\nIMPORTANT: When you finish all your work, write '{completion_marker}' at the end."
            else:
                # 后续迭代，提供审查意见
                prev_reviews = iteration_data.get("reviews", [])
                review_feedback = "\n\n".join([f"审查员反馈：\n{r}" for r in prev_reviews])
                writer_task_desc = f"根据审查员的反馈修改你的作品：\n\n{review_feedback}\n\n原始要求：{task_description}\n\nIMPORTANT: When you finish all your work, write '{completion_marker}' at the end."

            self.crew_manager.update_agent_state(team_id, writer.role, "working", f"创作中（第{iteration}轮）")

            writer_output = self._execute_agent_with_continuation(
                agent=writer,
                task_description=writer_task_desc,
                expected_output=expected_output,
                team_id=team_id,
                completion_marker=completion_marker
            )

            iteration_data["steps"].append({
                "agent": writer.role,
                "output": writer_output,
                "completed_at": datetime.now().isoformat()
            })

            self.crew_manager.update_agent_state(team_id, writer.role, "idle", "等待审查")
            self._save_result(task_result_file, task_result)

            # Step 2: 审查员1审查
            self.crew_manager.update_agent_state(team_id, reviewer1.role, "working", f"审查中（第{iteration}轮）")

            review1_task_desc = f"审查以下作品，指出问题并给出修改建议。如果没有问题，请明确说明'审查通过'并写上'{completion_marker}'。\n\n作品内容：\n{writer_output}\n\nIMPORTANT: When you finish, write '{completion_marker}' at the end."

            review1_output = self._execute_agent_with_continuation(
                agent=reviewer1,
                task_description=review1_task_desc,
                expected_output="审查意见",
                team_id=team_id,
                completion_marker=completion_marker
            )

            iteration_data["steps"].append({
                "agent": reviewer1.role,
                "output": review1_output,
                "completed_at": datetime.now().isoformat()
            })

            self.crew_manager.update_agent_state(team_id, reviewer1.role, "idle", "审查完成")
            self._save_result(task_result_file, task_result)

            # Step 3: 审查员2审查
            self.crew_manager.update_agent_state(team_id, reviewer2.role, "working", f"审查中（第{iteration}轮）")

            review2_task_desc = f"审查以下作品，指出问题并给出修改建议。如果没有问题，请明确说明'审查通过'并写上'{completion_marker}'。\n\n作品内容：\n{writer_output}\n\n审查员1的意见：\n{review1_output}\n\nIMPORTANT: When you finish, write '{completion_marker}' at the end."

            review2_output = self._execute_agent_with_continuation(
                agent=reviewer2,
                task_description=review2_task_desc,
                expected_output="审查意见",
                team_id=team_id,
                completion_marker=completion_marker
            )

            iteration_data["steps"].append({
                "agent": reviewer2.role,
                "output": review2_output,
                "completed_at": datetime.now().isoformat()
            })

            self.crew_manager.update_agent_state(team_id, reviewer2.role, "idle", "审查完成")

            # 检查是否通过审查
            review_passed = self._check_review_passed(review1_output, review2_output)
            iteration_data["review_passed"] = review_passed
            iteration_data["completed_at"] = datetime.now().isoformat()

            task_result["iterations"].append(iteration_data)
            self._save_result(task_result_file, task_result)

            if review_passed:
                print(f"\n✓ 第 {iteration} 轮审查通过！")
                break
            else:
                print(f"\n✗ 第 {iteration} 轮审查未通过，需要修改")
                if iteration < max_iterations:
                    print(f"准备进入第 {iteration + 1} 轮修改...")
                    # 保存审查意见供下一轮使用
                    iteration_data["reviews"] = [review1_output, review2_output]

        # Step 4: 读者反馈（仅在通过审查后）
        if review_passed:
            self.crew_manager.update_agent_state(team_id, reader.role, "working", "阅读反馈中")

            reader_task_desc = f"阅读以下最终作品并给出读者反馈：\n\n{writer_output}\n\nIMPORTANT: When you finish, write '{completion_marker}' at the end."

            reader_output = self._execute_agent_with_continuation(
                agent=reader,
                task_description=reader_task_desc,
                expected_output="读者反馈",
                team_id=team_id,
                completion_marker=completion_marker
            )

            task_result["iterations"][-1]["steps"].append({
                "agent": reader.role,
                "output": reader_output,
                "completed_at": datetime.now().isoformat()
            })

            self.crew_manager.update_agent_state(team_id, reader.role, "idle", "反馈完成")

            task_result["status"] = "completed"
            task_result["final_result"] = writer_output
        else:
            task_result["status"] = "max_iterations_reached"
            task_result["final_result"] = f"达到最大迭代次数（{max_iterations}），最后一版作品：\n{writer_output}"

        task_result["completed_at"] = datetime.now().isoformat()
        task_result["total_iterations"] = iteration
        self._save_result(task_result_file, task_result)

        return task_result

    def _execute_agent_with_continuation(self,
                                         agent,
                                         task_description: str,
                                         expected_output: str,
                                         team_id: str,
                                         completion_marker: str,
                                         max_continuations: int = 10) -> str:
        """
        执行单个 Agent 任务，支持自动续写

        Args:
            agent: Agent 对象
            task_description: 任务描述
            expected_output: 期望输出
            team_id: 团队ID
            completion_marker: 完成标记
            max_continuations: 最大续写次数

        Returns:
            完整的输出文本
        """
        from crewai import Task, Crew, Process

        # 初始任务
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

        result = crew.kickoff()
        output_text = str(result)

        print(f"\n[续写检查] {agent.role} 初始输出长度: {len(output_text)} 字符")

        # 续写循环
        continuation_count = 0
        while self._is_incomplete(output_text, completion_marker) and continuation_count < max_continuations:
            continuation_count += 1
            print(f"\n[续写] {agent.role} 输出不完整，开始第 {continuation_count} 次续写...")

            self.crew_manager.update_agent_state(team_id, agent.role, "working", f"续写中（第{continuation_count}次）")

            continuation_task = Task(
                description=f"Continue from where you left off. Your previous output ended with:\n\n...{output_text[-500:]}\n\nContinue writing until completely finished, then write '{completion_marker}' at the end.",
                expected_output="Complete continuation",
                agent=agent
            )

            continuation_crew = Crew(
                agents=[agent],
                tasks=[continuation_task],
                process=Process.sequential,
                verbose=True,
                memory=False
            )

            try:
                continuation_result = continuation_crew.kickoff()
                continuation_text = str(continuation_result)
                output_text = output_text + "\n\n" + continuation_text
                print(f"[续写] 第 {continuation_count} 次续写完成，当前总长度: {len(output_text)} 字符")
            except Exception as e:
                print(f"[续写] 第 {continuation_count} 次续写失败: {e}")
                break

        if continuation_count == 0:
            print(f"[续写检查] {agent.role} 输出完整，无需续写")
        else:
            print(f"[续写检查] {agent.role} 完成 {continuation_count} 次续写")

        return output_text

    def _is_incomplete(self, output: str, completion_marker: str) -> bool:
        """检查输出是否不完整"""
        if not output:
            return True

        markers = [completion_marker, "全部完成", "任务完成", "输出完成", "COMPLETE", "DONE"]
        for marker in markers:
            if marker in output:
                return False

        return True

    def _check_review_passed(self, review1: str, review2: str) -> bool:
        """检查审查是否通过"""
        pass_keywords = ["审查通过", "通过审查", "没有问题", "可以发布", "APPROVED", "PASS"]

        review1_lower = review1.lower()
        review2_lower = review2.lower()

        # 两个审查员都明确表示通过
        review1_passed = any(keyword in review1_lower or keyword in review1 for keyword in pass_keywords)
        review2_passed = any(keyword in review2_lower or keyword in review2 for keyword in pass_keywords)

        return review1_passed and review2_passed

    def _save_result(self, file_path: Path, result: Dict):
        """保存结果到文件"""
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
