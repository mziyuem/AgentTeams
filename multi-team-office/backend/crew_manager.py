"""
CrewAI 团队管理器
负责创建、管理和执行 CrewAI 团队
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
    print(f"请确保 crewAI 已安装或路径正确: {CREWAI_PATH}")


class TeamMemory:
    """团队记忆系统"""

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
                "success_rate": 0,
                "collaboration_score": 0
            }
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
        self.save_memory()

    def update_agent_memory(self, agent_role: str, experience: Dict):
        """更新 Agent 记忆"""
        if agent_role not in self.memory["agent_memories"]:
            self.memory["agent_memories"][agent_role] = {
                "tasks_done": 0,
                "experiences": []
            }

        self.memory["agent_memories"][agent_role]["tasks_done"] += 1
        self.memory["agent_memories"][agent_role]["experiences"].append({
            "timestamp": datetime.now().isoformat(),
            "experience": experience
        })
        self.save_memory()

    def get_agent_context(self, agent_role: str) -> str:
        """获取 Agent 的历史上下文"""
        if agent_role not in self.memory["agent_memories"]:
            return ""

        agent_mem = self.memory["agent_memories"][agent_role]
        recent_exp = agent_mem["experiences"][-5:]  # 最近5条经验

        context = f"你已完成 {agent_mem['tasks_done']} 个任务。\n"
        if recent_exp:
            context += "最近的工作经验：\n"
            for exp in recent_exp:
                context += f"- {exp['experience'].get('summary', '')}\n"

        return context


class CrewManager:
    """CrewAI 团队管理器"""

    def __init__(self, data_dir: str = "data"):
        self.data_dir = Path(data_dir)
        self.teams_dir = self.data_dir / "teams"
        self.teams_dir.mkdir(parents=True, exist_ok=True)
        self.active_crews = {}  # team_id -> Crew instance
        self.team_memories = {}  # team_id -> TeamMemory instance

    def create_team(self,
                    name: str,
                    agents_config: List[Dict[str, Any]],
                    process: str = "sequential",
                    verbose: bool = True) -> Dict[str, Any]:
        """
        创建一个新团队

        Args:
            name: 团队名称
            agents_config: Agent 配置列表，每个包含 role, goal, backstory
            process: 流程类型 (sequential/hierarchical)
            verbose: 是否详细输出

        Returns:
            团队信息字典
        """
        team_id = str(uuid.uuid4())

        # 创建团队记忆
        memory = TeamMemory(team_id)
        self.team_memories[team_id] = memory

        # 创建 Agents
        agents = []
        for i, config in enumerate(agents_config):
            # 添加历史上下文
            context = memory.get_agent_context(config['role'])
            backstory = config.get('backstory', '')
            if context:
                backstory += f"\n\n你的工作经验：\n{context}"

            agent = Agent(
                role=config['role'],
                goal=config['goal'],
                backstory=backstory,
                verbose=verbose,
                allow_delegation=config.get('allow_delegation', True),
                tools=config.get('tools', []),
                llm="anthropic/claude-opus-4-6"
            )
            agents.append(agent)

        # 创建 Crew
        process_type = Process.hierarchical if process == "hierarchical" else Process.sequential
        crew = Crew(
            agents=agents,
            tasks=[],  # 任务会在执行时动态添加
            process=process_type,
            verbose=verbose,
            memory=True  # 启用 CrewAI 内置记忆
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
                    "position": i  # 在办公室中的位置索引
                }
                for i, config in enumerate(agents_config)
            ],
            "process": process,
            "status": "active"
        }

        team_file = self.teams_dir / f"{team_id}.json"
        with open(team_file, 'w', encoding='utf-8') as f:
            json.dump(team_info, f, ensure_ascii=False, indent=2)

        return team_info

    def assign_task(self,
                    team_id: str,
                    task_description: str,
                    expected_output: str,
                    context_tasks: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        给团队分配任务

        Args:
            team_id: 团队ID
            task_description: 任务描述
            expected_output: 期望输出
            context_tasks: 上下文任务列表

        Returns:
            任务执行结果
        """
        if team_id not in self.active_crews:
            return {"error": "团队不存在"}

        crew = self.active_crews[team_id]
        memory = self.team_memories[team_id]

        # 创建任务
        tasks = []
        agents = crew.agents

        # 根据 Agent 数量分解任务
        if len(agents) == 1:
            # 单人团队
            task = Task(
                description=task_description,
                expected_output=expected_output,
                agent=agents[0]
            )
            tasks.append(task)
        else:
            # 多人协作：分解为多个子任务
            # 第一个 Agent：分析和规划
            task1 = Task(
                description=f"分析以下任务并制定执行计划：{task_description}",
                expected_output="详细的任务分析和执行计划",
                agent=agents[0]
            )
            tasks.append(task1)

            # 中间 Agents：执行具体工作
            for i in range(1, len(agents) - 1):
                task = Task(
                    description=f"根据计划执行你负责的部分：{task_description}",
                    expected_output=f"{agents[i].role} 的工作成果",
                    agent=agents[i],
                    context=[tasks[-1]]  # 依赖前一个任务
                )
                tasks.append(task)

            # 最后一个 Agent：审查和总结
            if len(agents) > 1:
                final_task = Task(
                    description=f"审查团队工作成果，提出改进建议并输出最终结果：{task_description}",
                    expected_output=expected_output,
                    agent=agents[-1],
                    context=tasks  # 依赖所有前面的任务
                )
                tasks.append(final_task)

        # 更新 Crew 的任务列表
        crew.tasks = tasks

        # 执行任务
        try:
            result = crew.kickoff()

            # 记录到记忆系统
            task_record = {
                "description": task_description,
                "result": str(result),
                "agents_involved": [agent.role for agent in agents],
                "status": "completed"
            }
            memory.add_task_record(task_record)

            # 更新每个 Agent 的记忆
            for agent in agents:
                memory.update_agent_memory(
                    agent.role,
                    {
                        "task": task_description,
                        "summary": f"参与完成任务: {task_description[:50]}..."
                    }
                )

            return {
                "team_id": team_id,
                "status": "success",
                "result": str(result),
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
        """获取团队状态（用于可视化）"""
        team_info = self.get_team_info(team_id)
        if not team_info:
            return {"error": "团队不存在"}

        memory = self.team_memories.get(team_id)
        if not memory:
            memory = TeamMemory(team_id)
            self.team_memories[team_id] = memory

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
                "state": "idle"  # 可以根据实际情况更新
            })

        return {
            "team_id": team_id,
            "name": team_info['name'],
            "agents": agents_status,
            "tasks_completed": memory.memory["tasks_completed"],
            "performance": memory.memory["performance_metrics"]
        }


if __name__ == "__main__":
    # 测试代码
    manager = CrewManager()

    # 创建一个测试团队
    team = manager.create_team(
        name="测试开发团队",
        agents_config=[
            {
                "role": "产品经理",
                "goal": "分析需求并制定产品方案",
                "backstory": "你是一位经验丰富的产品经理，擅长需求分析和方案设计"
            },
            {
                "role": "开发工程师",
                "goal": "实现产品功能",
                "backstory": "你是一位资深开发工程师，精通多种编程语言"
            },
            {
                "role": "测试工程师",
                "goal": "确保产品质量",
                "backstory": "你是一位细心的测试工程师，善于发现问题"
            }
        ]
    )

    print(f"团队创建成功: {team['name']} (ID: {team['team_id']})")
    print(f"团队成员: {[a['role'] for a in team['agents']]}")
