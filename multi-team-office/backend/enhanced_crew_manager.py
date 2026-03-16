"""
增强的 CrewAI 团队管理器
集成协作功能和流水线执行
"""
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional
import uuid

# 添加 crewAI 到路径
CREWAI_PATH = Path(__file__).parent.parent.parent / "crewAI-main" / "lib" / "crewai" / "src"
sys.path.insert(0, str(CREWAI_PATH))

try:
    from crewai import Agent, Task, Crew, Process
    from crewai.agents.agent_builder.base_agent import BaseAgent
except ImportError as e:
    print(f"警告: 无法导入 crewAI: {e}")

from collaboration import CollaborationManager, TaskPipeline


class TeamMemory:
    """团队记忆系统 - 增强版"""

    def __init__(self, team_id: str, memory_dir: str = "data/memories"):
        self.team_id = team_id
        self.memory_dir = Path(memory_dir)
        self.memory_file = self.memory_dir / f"{team_id}.json"
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        self.memory = self._load_memory()

    def _load_memory(self) -> Dict:
        """加载记忆"""
        if self.memory_file.exists():
            with open(self.memory_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {
            "team_id": self.team_id,
            "created_at": datetime.now().isoformat(),
            "tasks_completed": 0,
            "collaboration_history": [],
            "agent_memories": {},
            "performance_metrics": {
                "avg_task_time": 0,
                "success_rate": 100,
                "collaboration_score": 0,
                "improvement_rate": 0
            },
            "learned_patterns": []  # 学习到的协作模式
        }

    def save_memory(self):
        """保存记忆"""
        with open(self.memory_file, 'w', encoding='utf-8') as f:
            json.dump(self.memory, f, ensure_ascii=False, indent=2)

    def add_task_record(self, task_info: Dict):
        """添加任务记录"""
        self.memory["collaboration_history"].append({
            "timestamp": datetime.now().isoformat(),
            "task": task_info
        })
        self.memory["tasks_completed"] += 1

        # 更新性能指标
        self._update_performance_metrics(task_info)
        self.save_memory()

    def _update_performance_metrics(self, task_info: Dict):
        """更新性能指标"""
        metrics = self.memory["performance_metrics"]

        # 更新成功率
        if task_info.get("status") == "completed":
            current_success = metrics["success_rate"]
            total_tasks = self.memory["tasks_completed"]
            metrics["success_rate"] = (current_success * (total_tasks - 1) + 100) / total_tasks
        else:
            current_success = metrics["success_rate"]
            total_tasks = self.memory["tasks_completed"]
            metrics["success_rate"] = (current_success * (total_tasks - 1)) / total_tasks

        # 计算协作分数（基于协作统计）
        if "collaboration_stats" in task_info:
            stats = task_info["collaboration_stats"]
            approval_rate = stats.get("approval_rate", 0)
            metrics["collaboration_score"] = approval_rate

        # 计算改进率（与历史对比）
        if len(self.memory["collaboration_history"]) > 1:
            prev_score = self.memory["collaboration_history"][-2].get("task", {}).get("collaboration_stats", {}).get("approval_rate", 0)
            current_score = task_info.get("collaboration_stats", {}).get("approval_rate", 0)
            if prev_score > 0:
                metrics["improvement_rate"] = ((current_score - prev_score) / prev_score) * 100

    def update_agent_memory(self, agent_role: str, experience: Dict):
        """更新 Agent 记忆"""
        if agent_role not in self.memory["agent_memories"]:
            self.memory["agent_memories"][agent_role] = {
                "tasks_done": 0,
                "experiences": [],
                "skills_learned": [],
                "collaboration_preferences": {}
            }

        agent_mem = self.memory["agent_memories"][agent_role]
        agent_mem["tasks_done"] += 1
        agent_mem["experiences"].append({
            "timestamp": datetime.now().isoformat(),
            "experience": experience
        })

        # 学习技能
        if "skill" in experience:
            if experience["skill"] not in agent_mem["skills_learned"]:
                agent_mem["skills_learned"].append(experience["skill"])

        self.save_memory()

    def get_agent_context(self, agent_role: str) -> str:
        """获取 Agent 的历史上下文"""
        if agent_role not in self.memory["agent_memories"]:
            return ""

        agent_mem = self.memory["agent_memories"][agent_role]
        recent_exp = agent_mem["experiences"][-5:]  # 最近5条经验

        context = f"你已完成 {agent_mem['tasks_done']} 个任务。\n"

        if agent_mem.get("skills_learned"):
            context += f"你掌握的技能: {', '.join(agent_mem['skills_learned'])}\n"

        if recent_exp:
            context += "\n最近的工作经验：\n"
            for exp in recent_exp:
                context += f"- {exp['experience'].get('summary', '')}\n"

        # 添加协作偏好
        if agent_mem.get("collaboration_preferences"):
            context += "\n你的协作偏好：\n"
            for key, value in agent_mem["collaboration_preferences"].items():
                context += f"- {key}: {value}\n"

        return context

    def learn_pattern(self, pattern: Dict):
        """学习新的协作模式"""
        self.memory["learned_patterns"].append({
            "timestamp": datetime.now().isoformat(),
            "pattern": pattern
        })
        self.save_memory()


class EnhancedCrewManager:
    """增强的 CrewAI 团队管理器"""

    def __init__(self, data_dir: str = "data"):
        self.data_dir = Path(data_dir)
        self.teams_dir = self.data_dir / "teams"
        self.teams_dir.mkdir(parents=True, exist_ok=True)
        self.active_crews = {}
        self.team_memories = {}
        self.collaboration_managers = {}

    def create_team(self,
                    name: str,
                    agents_config: List[Dict[str, Any]],
                    process: str = "sequential",
                    verbose: bool = True,
                    enable_collaboration: bool = True) -> Dict[str, Any]:
        """创建团队（增强版）"""
        team_id = str(uuid.uuid4())

        # 创建团队记忆
        memory = TeamMemory(team_id)
        self.team_memories[team_id] = memory

        # 创建协作管理器
        if enable_collaboration:
            collab_manager = CollaborationManager(team_id)
            self.collaboration_managers[team_id] = collab_manager

        # 创建 Agents
        agents = []
        for i, config in enumerate(agents_config):
            # 添加历史上下文
            context = memory.get_agent_context(config['role'])
            backstory = config.get('backstory', '')
            if context:
                backstory += f"\n\n【你的工作经验】\n{context}"

            agent = Agent(
                role=config['role'],
                goal=config['goal'],
                backstory=backstory,
                verbose=verbose,
                allow_delegation=config.get('allow_delegation', True),
                tools=config.get('tools', [])
            )
            agents.append(agent)

        # 创建 Crew
        process_type = Process.hierarchical if process == "hierarchical" else Process.sequential
        crew = Crew(
            agents=agents,
            tasks=[],
            process=process_type,
            verbose=verbose,
            memory=True
        )

        self.active_crews[team_id] = crew

        # 保存团队配置
        team_info = {
            "team_id": team_id,
            "name": name,
            "created_at": datetime.now().isoformat(),
            "agents": [
                {
                    "role": config['role'],
                    "goal": config['goal'],
                    "position": i
                }
                for i, config in enumerate(agents_config)
            ],
            "process": process,
            "status": "active",
            "enable_collaboration": enable_collaboration
        }

        team_file = self.teams_dir / f"{team_id}.json"
        with open(team_file, 'w', encoding='utf-8') as f:
            json.dump(team_info, f, ensure_ascii=False, indent=2)

        return team_info

    def assign_task_with_pipeline(self,
                                  team_id: str,
                                  task_description: str,
                                  expected_output: str) -> Dict[str, Any]:
        """使用流水线执行任务"""
        if team_id not in self.active_crews:
            return {"error": "团队不存在"}

        crew = self.active_crews[team_id]
        memory = self.team_memories[team_id]
        agents = crew.agents

        # 创建任务流水线
        agent_roles = [agent.role for agent in agents]
        pipeline = TaskPipeline(team_id, agent_roles)

        # 定义任务执行函数
        def execute_stage_task(agent_role: str, stage_task: str) -> Dict:
            # 找到对应的 Agent
            agent = next((a for a in agents if a.role == agent_role), None)
            if not agent:
                return {"output": "Agent 不存在"}

            # 创建任务
            task = Task(
                description=stage_task,
                expected_output="阶段性工作成果",
                agent=agent
            )

            # 执行任务（简化版，实际应该调用 crew.kickoff）
            try:
                # 这里简化处理，实际应该单独执行每个任务
                result = f"[{agent_role}] 已完成阶段任务"
                return {"output": result}
            except Exception as e:
                return {"output": f"执行失败: {str(e)}"}

        # 执行流水线
        try:
            pipeline_result = pipeline.execute_pipeline(
                task_description=task_description,
                task_executor_func=execute_stage_task
            )

            # 记录到记忆
            task_record = {
                "description": task_description,
                "result": pipeline_result["final_output"],
                "agents_involved": agent_roles,
                "status": "completed",
                "collaboration_stats": pipeline_result.get("collaboration_stats", {})
            }
            memory.add_task_record(task_record)

            # 更新每个 Agent 的记忆
            for agent in agents:
                memory.update_agent_memory(
                    agent.role,
                    {
                        "task": task_description,
                        "summary": f"参与完成任务: {task_description[:50]}...",
                        "skill": "团队协作"
                    }
                )

            return {
                "team_id": team_id,
                "status": "success",
                "result": pipeline_result["final_output"],
                "pipeline_stages": pipeline_result["stages"],
                "collaboration_stats": pipeline_result.get("collaboration_stats", {}),
                "tasks_completed": memory.memory["tasks_completed"]
            }

        except Exception as e:
            return {
                "team_id": team_id,
                "status": "error",
                "error": str(e)
            }

    def get_team_info(self, team_id: str) -> Optional[Dict]:
        """获取团队信息"""
        team_file = self.teams_dir / f"{team_id}.json"
        if team_file.exists():
            with open(team_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        return None

    def list_teams(self) -> List[Dict]:
        """列出所有团队"""
        teams = []
        for team_file in self.teams_dir.glob("*.json"):
            with open(team_file, 'r', encoding='utf-8') as f:
                teams.append(json.load(f))
        return teams

    def get_team_status(self, team_id: str) -> Dict:
        """获取团队状态（增强版）"""
        team_info = self.get_team_info(team_id)
        if not team_info:
            return {"error": "团队不存在"}

        memory = self.team_memories.get(team_id)
        if not memory:
            memory = TeamMemory(team_id)
            self.team_memories[team_id] = memory

        # 获取协作统计
        collab_stats = {}
        if team_id in self.collaboration_managers:
            collab_stats = self.collaboration_managers[team_id].get_collaboration_stats()

        # 获取每个 Agent 的状态
        agents_status = []
        for agent_config in team_info['agents']:
            role = agent_config['role']
            agent_mem = memory.memory["agent_memories"].get(role, {})

            agents_status.append({
                "role": role,
                "goal": agent_config['goal'],
                "position": agent_config['position'],
                "tasks_done": agent_mem.get("tasks_done", 0),
                "skills": agent_mem.get("skills_learned", []),
                "state": "idle"
            })

        return {
            "team_id": team_id,
            "name": team_info['name'],
            "agents": agents_status,
            "tasks_completed": memory.memory["tasks_completed"],
            "performance": memory.memory["performance_metrics"],
            "collaboration_stats": collab_stats
        }


if __name__ == "__main__":
    # 测试增强功能
    manager = EnhancedCrewManager()

    team = manager.create_team(
        name="测试协作团队",
        agents_config=[
            {
                "role": "需求分析师",
                "goal": "分析和整理需求",
                "backstory": "你擅长需求分析"
            },
            {
                "role": "开发者",
                "goal": "实现功能",
                "backstory": "你是资深开发者"
            },
            {
                "role": "审查员",
                "goal": "审查质量",
                "backstory": "你严格把关质量"
            }
        ],
        enable_collaboration=True
    )

    print(f"团队创建成功: {team['team_id']}")
