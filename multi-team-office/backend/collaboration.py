"""
团队协作增强功能
实现任务交接、审查反馈、返工等协作机制
"""
from typing import Dict, List, Optional, Any
from datetime import datetime
import json
from pathlib import Path


class CollaborationManager:
    """协作管理器 - 处理团队成员之间的协作"""

    def __init__(self, team_id: str, data_dir: str = "data"):
        self.team_id = team_id
        self.data_dir = Path(data_dir)
        self.collab_file = self.data_dir / "collaboration" / f"{team_id}.json"
        self.collab_file.parent.mkdir(parents=True, exist_ok=True)
        self.collaboration_data = self._load_collaboration_data()

    def _load_collaboration_data(self) -> Dict:
        """加载协作数据"""
        if self.collab_file.exists():
            with open(self.collab_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {
            "team_id": self.team_id,
            "handoffs": [],  # 任务交接记录
            "reviews": [],   # 审查记录
            "reworks": [],   # 返工记录
            "collaboration_patterns": {}  # 协作模式分析
        }

    def _save_collaboration_data(self):
        """保存协作数据"""
        with open(self.collab_file, 'w', encoding='utf-8') as f:
            json.dump(self.collaboration_data, f, ensure_ascii=False, indent=2)

    def handoff_task(self, from_agent: str, to_agent: str, task_info: Dict) -> Dict:
        """
        任务交接

        Args:
            from_agent: 交接方 Agent 角色
            to_agent: 接收方 Agent 角色
            task_info: 任务信息，包含 description, output, notes

        Returns:
            交接记录
        """
        handoff_record = {
            "id": f"handoff_{len(self.collaboration_data['handoffs'])}",
            "timestamp": datetime.now().isoformat(),
            "from_agent": from_agent,
            "to_agent": to_agent,
            "task": task_info,
            "status": "pending"
        }

        self.collaboration_data["handoffs"].append(handoff_record)
        self._save_collaboration_data()

        # 更新协作模式
        self._update_collaboration_pattern(from_agent, to_agent, "handoff")

        return handoff_record

    def review_work(self, reviewer: str, reviewee: str, work_info: Dict,
                    approved: bool, feedback: Optional[str] = None) -> Dict:
        """
        审查工作

        Args:
            reviewer: 审查者角色
            reviewee: 被审查者角色
            work_info: 工作信息
            approved: 是否通过
            feedback: 反馈意见

        Returns:
            审查记录
        """
        review_record = {
            "id": f"review_{len(self.collaboration_data['reviews'])}",
            "timestamp": datetime.now().isoformat(),
            "reviewer": reviewer,
            "reviewee": reviewee,
            "work": work_info,
            "approved": approved,
            "feedback": feedback,
            "requires_rework": not approved
        }

        self.collaboration_data["reviews"].append(review_record)
        self._save_collaboration_data()

        # 更新协作模式
        self._update_collaboration_pattern(reviewer, reviewee, "review")

        return review_record

    def request_rework(self, agent: str, original_work: Dict,
                       feedback: str, priority: str = "normal") -> Dict:
        """
        请求返工

        Args:
            agent: 负责返工的 Agent
            original_work: 原始工作内容
            feedback: 修改意见
            priority: 优先级 (low/normal/high)

        Returns:
            返工记录
        """
        rework_record = {
            "id": f"rework_{len(self.collaboration_data['reworks'])}",
            "timestamp": datetime.now().isoformat(),
            "agent": agent,
            "original_work": original_work,
            "feedback": feedback,
            "priority": priority,
            "status": "pending",
            "completed_at": None
        }

        self.collaboration_data["reworks"].append(rework_record)
        self._save_collaboration_data()

        return rework_record

    def complete_rework(self, rework_id: str, new_output: str) -> Dict:
        """
        完成返工

        Args:
            rework_id: 返工记录ID
            new_output: 新的输出结果

        Returns:
            更新后的返工记录
        """
        for rework in self.collaboration_data["reworks"]:
            if rework["id"] == rework_id:
                rework["status"] = "completed"
                rework["completed_at"] = datetime.now().isoformat()
                rework["new_output"] = new_output
                self._save_collaboration_data()
                return rework

        return {"error": "返工记录不存在"}

    def _update_collaboration_pattern(self, agent1: str, agent2: str,
                                     interaction_type: str):
        """更新协作模式统计"""
        key = f"{agent1}->{agent2}"
        if key not in self.collaboration_data["collaboration_patterns"]:
            self.collaboration_data["collaboration_patterns"][key] = {
                "handoffs": 0,
                "reviews": 0,
                "total_interactions": 0
            }

        pattern = self.collaboration_data["collaboration_patterns"][key]
        if interaction_type == "handoff":
            pattern["handoffs"] += 1
        elif interaction_type == "review":
            pattern["reviews"] += 1

        pattern["total_interactions"] += 1
        self._save_collaboration_data()

    def get_collaboration_stats(self) -> Dict:
        """获取协作统计信息"""
        total_handoffs = len(self.collaboration_data["handoffs"])
        total_reviews = len(self.collaboration_data["reviews"])
        total_reworks = len(self.collaboration_data["reworks"])

        # 计算审查通过率
        approved_reviews = sum(1 for r in self.collaboration_data["reviews"] if r["approved"])
        approval_rate = (approved_reviews / total_reviews * 100) if total_reviews > 0 else 0

        # 计算返工完成率
        completed_reworks = sum(1 for r in self.collaboration_data["reworks"] if r["status"] == "completed")
        rework_completion_rate = (completed_reworks / total_reworks * 100) if total_reworks > 0 else 0

        return {
            "total_handoffs": total_handoffs,
            "total_reviews": total_reviews,
            "total_reworks": total_reworks,
            "approval_rate": round(approval_rate, 2),
            "rework_completion_rate": round(rework_completion_rate, 2),
            "collaboration_patterns": self.collaboration_data["collaboration_patterns"]
        }

    def get_pending_tasks(self, agent: str) -> List[Dict]:
        """获取 Agent 的待处理任务"""
        pending = []

        # 待接收的交接任务
        for handoff in self.collaboration_data["handoffs"]:
            if handoff["to_agent"] == agent and handoff["status"] == "pending":
                pending.append({
                    "type": "handoff",
                    "data": handoff
                })

        # 待返工的任务
        for rework in self.collaboration_data["reworks"]:
            if rework["agent"] == agent and rework["status"] == "pending":
                pending.append({
                    "type": "rework",
                    "data": rework
                })

        return pending


class TaskPipeline:
    """任务流水线 - 管理任务在团队中的流转"""

    def __init__(self, team_id: str, agents: List[str]):
        self.team_id = team_id
        self.agents = agents
        self.collaboration_manager = CollaborationManager(team_id)
        self.pipeline_stages = self._define_pipeline_stages()

    def _define_pipeline_stages(self) -> List[Dict]:
        """定义流水线阶段"""
        if len(self.agents) == 1:
            return [
                {"stage": "execution", "agent": self.agents[0], "review_required": False}
            ]

        stages = []

        # 第一阶段：规划
        stages.append({
            "stage": "planning",
            "agent": self.agents[0],
            "review_required": False
        })

        # 中间阶段：执行
        for i in range(1, len(self.agents) - 1):
            stages.append({
                "stage": f"execution_{i}",
                "agent": self.agents[i],
                "review_required": True,
                "reviewer": self.agents[i + 1] if i + 1 < len(self.agents) else self.agents[-1]
            })

        # 最后阶段：审查和总结
        if len(self.agents) > 1:
            stages.append({
                "stage": "review_and_finalize",
                "agent": self.agents[-1],
                "review_required": False
            })

        return stages

    def execute_pipeline(self, task_description: str,
                        task_executor_func) -> Dict:
        """
        执行流水线

        Args:
            task_description: 任务描述
            task_executor_func: 实际执行任务的函数

        Returns:
            流水线执行结果
        """
        results = []
        current_output = None

        for stage_idx, stage in enumerate(self.pipeline_stages):
            agent = stage["agent"]
            stage_name = stage["stage"]

            print(f"\n{'='*60}")
            print(f"阶段 {stage_idx + 1}/{len(self.pipeline_stages)}: {stage_name}")
            print(f"负责人: {agent}")
            print(f"{'='*60}\n")

            # 构建阶段任务描述
            if stage_name == "planning":
                stage_task = f"分析以下任务并制定执行计划：\n{task_description}"
            elif stage_name.startswith("execution"):
                stage_task = f"根据计划执行你负责的部分：\n{task_description}"
                if current_output:
                    stage_task += f"\n\n前一阶段的输出：\n{current_output}"
            else:  # review_and_finalize
                stage_task = f"审查团队工作成果，提出改进建议并输出最终结果：\n{task_description}"
                if current_output:
                    stage_task += f"\n\n团队工作成果：\n{current_output}"

            # 执行任务
            stage_result = task_executor_func(agent, stage_task)
            current_output = stage_result.get("output", "")

            # 如果需要审查
            if stage.get("review_required") and stage_idx < len(self.pipeline_stages) - 1:
                reviewer = stage["reviewer"]
                print(f"\n审查者 {reviewer} 正在审查 {agent} 的工作...")

                # 简单的审查逻辑（实际应该调用 LLM）
                review_result = self.collaboration_manager.review_work(
                    reviewer=reviewer,
                    reviewee=agent,
                    work_info={"stage": stage_name, "output": current_output},
                    approved=True,  # 简化处理，实际应该根据审查结果
                    feedback="工作质量良好，可以继续"
                )

                if not review_result["approved"]:
                    # 需要返工
                    print(f"需要返工: {review_result['feedback']}")
                    rework = self.collaboration_manager.request_rework(
                        agent=agent,
                        original_work={"output": current_output},
                        feedback=review_result["feedback"]
                    )
                    # 这里可以实现返工逻辑

            # 任务交接到下一个 Agent
            if stage_idx < len(self.pipeline_stages) - 1:
                next_agent = self.pipeline_stages[stage_idx + 1]["agent"]
                self.collaboration_manager.handoff_task(
                    from_agent=agent,
                    to_agent=next_agent,
                    task_info={
                        "description": stage_task,
                        "output": current_output,
                        "notes": f"来自 {stage_name} 阶段"
                    }
                )

            results.append({
                "stage": stage_name,
                "agent": agent,
                "output": current_output
            })

        return {
            "status": "completed",
            "stages": results,
            "final_output": current_output,
            "collaboration_stats": self.collaboration_manager.get_collaboration_stats()
        }


if __name__ == "__main__":
    # 测试代码
    collab = CollaborationManager("test_team")

    # 测试任务交接
    handoff = collab.handoff_task(
        from_agent="产品经理",
        to_agent="开发工程师",
        task_info={
            "description": "实现用户登录功能",
            "output": "需求文档已完成",
            "notes": "请参考附件中的原型图"
        }
    )
    print("任务交接:", handoff)

    # 测试审查
    review = collab.review_work(
        reviewer="测试工程师",
        reviewee="开发工程师",
        work_info={"feature": "用户登录", "code": "login.py"},
        approved=False,
        feedback="密码加密方式需要改进，建议使用 bcrypt"
    )
    print("\n审查结果:", review)

    # 测试返工
    rework = collab.request_rework(
        agent="开发工程师",
        original_work={"code": "login.py"},
        feedback="使用 bcrypt 加密密码",
        priority="high"
    )
    print("\n返工请求:", rework)

    # 获取统计
    stats = collab.get_collaboration_stats()
    print("\n协作统计:", json.dumps(stats, ensure_ascii=False, indent=2))
