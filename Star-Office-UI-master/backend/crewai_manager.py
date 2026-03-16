"""
CrewAI 团队管理器 - 集成到 Star Office UI
"""
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional
import uuid
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

# 添加 crewAI 到路径
CREWAI_PATH = Path(__file__).parent.parent.parent / "crewAI-main" / "lib" / "crewai" / "src"
sys.path.insert(0, str(CREWAI_PATH))

try:
    from crewai import Agent, Task, Crew, Process
    CREWAI_AVAILABLE = True
except ImportError as e:
    print(f"警告: 无法导入 crewAI: {e}")
    CREWAI_AVAILABLE = False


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
                "success_rate": 100,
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
        recent_exp = agent_mem["experiences"][-5:]

        context = f"你已完成 {agent_mem['tasks_done']} 个任务。\n"
        if recent_exp:
            context += "最近的工作经验：\n"
            for exp in recent_exp:
                context += f"- {exp['experience'].get('summary', '')}\n"

        return context


class CrewAIManager:
    """CrewAI 团队管理器"""

    def __init__(self, data_dir: str = "data"):
        self.data_dir = Path(data_dir)
        self.teams_dir = self.data_dir / "teams"
        self.states_dir = self.data_dir / "states"
        self.results_dir = self.data_dir / "results"

        self.teams_dir.mkdir(parents=True, exist_ok=True)
        self.states_dir.mkdir(parents=True, exist_ok=True)
        self.results_dir.mkdir(parents=True, exist_ok=True)

        self.active_crews = {}
        self.team_memories = {}

    def create_team(self,
                    name: str,
                    agents_config: List[Dict[str, Any]],
                    room_id: int = 0,
                    process: str = "sequential",
                    verbose: bool = True) -> Dict[str, Any]:
        """创建团队"""
        if not CREWAI_AVAILABLE:
            return {"error": "CrewAI 未安装"}

        team_id = str(uuid.uuid4())

        # 创建团队记忆
        memory = TeamMemory(team_id)
        self.team_memories[team_id] = memory

        # 创建 Agents
        agents = []
        for i, config in enumerate(agents_config):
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
            "room_id": room_id,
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
            "status": "active"
        }

        team_file = self.teams_dir / f"{team_id}.json"
        with open(team_file, 'w', encoding='utf-8') as f:
            json.dump(team_info, f, ensure_ascii=False, indent=2)

        # 初始化状态文件
        self._init_team_state(team_id, agents_config)

        return team_info

    def _init_team_state(self, team_id: str, agents_config: List[Dict]):
        """初始化团队状态"""
        state = {
            "team_id": team_id,
            "agents": []
        }

        for config in agents_config:
            state["agents"].append({
                "agentId": f"{team_id}_{config['role']}",
                "name": config['role'],
                "role": config['role'],
                "state": "idle",
                "detail": "待命中",
                "area": "breakroom",
                "updated_at": datetime.now().isoformat()
            })

        state_file = self.states_dir / f"{team_id}.json"
        with open(state_file, 'w', encoding='utf-8') as f:
            json.dump(state, f, ensure_ascii=False, indent=2)

    def update_agent_state(self, team_id: str, agent_role: str, state: str, detail: str):
        """更新 Agent 状态"""
        state_file = self.states_dir / f"{team_id}.json"
        if not state_file.exists():
            return

        with open(state_file, 'r', encoding='utf-8') as f:
            team_state = json.load(f)

        # 更新对应 Agent 的状态
        for agent in team_state["agents"]:
            if agent["role"] == agent_role:
                agent["state"] = state
                agent["detail"] = detail
                agent["area"] = self._state_to_area(state)
                agent["updated_at"] = datetime.now().isoformat()
                break

        with open(state_file, 'w', encoding='utf-8') as f:
            json.dump(team_state, f, ensure_ascii=False, indent=2)

    def _state_to_area(self, state: str) -> str:
        """状态到区域的映射"""
        mapping = {
            "idle": "breakroom",
            "thinking": "writing",
            "working": "writing",
            "reviewing": "writing",
            "error": "error"
        }
        return mapping.get(state, "breakroom")

    def assign_task(self,
                    team_id: str,
                    task_description: str,
                    expected_output: str) -> Dict[str, Any]:
        """分配任务"""
        if not CREWAI_AVAILABLE:
            return {"error": "CrewAI 未安装"}

        if team_id not in self.active_crews:
            return {"error": "团队不存在"}

        crew = self.active_crews[team_id]
        memory = self.team_memories[team_id]
        task_id = str(uuid.uuid4())

        # 创建任务
        tasks = []
        agents = crew.agents

        # 更新所有 Agent 状态为 thinking
        for agent in agents:
            self.update_agent_state(team_id, agent.role, "thinking", "分析任务中...")

        # 根据 Agent 数量分解任务
        if len(agents) == 1:
            task = Task(
                description=task_description,
                expected_output=expected_output,
                agent=agents[0]
            )
            tasks.append(task)
        else:
            # 多人协作
            task1 = Task(
                description=f"分析以下任务并制定执行计划：{task_description}",
                expected_output="详细的任务分析和执行计划",
                agent=agents[0]
            )
            tasks.append(task1)

            for i in range(1, len(agents) - 1):
                task = Task(
                    description=f"根据计划执行你负责的部分：{task_description}",
                    expected_output=f"{agents[i].role} 的工作成果",
                    agent=agents[i],
                    context=[tasks[-1]]
                )
                tasks.append(task)

            if len(agents) > 1:
                final_task = Task(
                    description=f"审查团队工作成果，提出改进建议并输出最终结果：{task_description}",
                    expected_output=expected_output,
                    agent=agents[-1],
                    context=tasks
                )
                tasks.append(final_task)

        crew.tasks = tasks

        # 执行任务
        try:
            # 更新状态为 working
            for agent in agents:
                self.update_agent_state(team_id, agent.role, "working", "执行任务中...")

            result = crew.kickoff()

            # 记录结果
            task_record = {
                "task_id": task_id,
                "description": task_description,
                "result": str(result),
                "agents_involved": [agent.role for agent in agents],
                "status": "completed",
                "completed_at": datetime.now().isoformat()
            }

            # 保存到结果目录
            team_results_dir = self.results_dir / team_id
            team_results_dir.mkdir(exist_ok=True)
            result_file = team_results_dir / f"{task_id}.json"
            with open(result_file, 'w', encoding='utf-8') as f:
                json.dump(task_record, f, ensure_ascii=False, indent=2)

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

            # 更新状态为 idle
            for agent in agents:
                self.update_agent_state(team_id, agent.role, "idle", "任务完成")

            return {
                "team_id": team_id,
                "task_id": task_id,
                "status": "success",
                "result": str(result),
                "tasks_completed": memory.memory["tasks_completed"]
            }

        except Exception as e:
            # 更新状态为 error
            for agent in agents:
                self.update_agent_state(team_id, agent.role, "error", str(e))

            return {
                "team_id": team_id,
                "task_id": task_id,
                "status": "error",
                "error": str(e)
            }

    def get_team_state(self, team_id: str) -> Optional[Dict]:
        """获取团队状态"""
        state_file = self.states_dir / f"{team_id}.json"
        if state_file.exists():
            with open(state_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        return None

    def list_teams(self) -> List[Dict]:
        """列出所有团队"""
        teams = []
        for team_file in self.teams_dir.glob("*.json"):
            with open(team_file, 'r', encoding='utf-8') as f:
                teams.append(json.load(f))
        return teams

    def get_team_info(self, team_id: str) -> Optional[Dict]:
        """获取团队信息"""
        team_file = self.teams_dir / f"{team_id}.json"
        if team_file.exists():
            with open(team_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        return None
