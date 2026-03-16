"""
CrewAI 团队管理器 - 集成到 Star Office UI
"""
import json
import os
import sys
import io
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

        # 加载所有已存在的团队
        self._load_existing_teams()

    def _load_existing_teams(self):
        """加载所有已存在的团队到内存"""
        if not CREWAI_AVAILABLE:
            return

        for team_file in self.teams_dir.glob("*.json"):
            try:
                with open(team_file, 'r', encoding='utf-8') as f:
                    team_info = json.load(f)

                team_id = team_info['team_id']

                # 创建团队记忆
                memory = TeamMemory(team_id)
                self.team_memories[team_id] = memory

                # 重新创建 Agents
                agents = []
                for agent_config in team_info['agents']:
                    context = memory.get_agent_context(agent_config['role'])
                    backstory = f"你是团队中的{agent_config['role']}，负责{agent_config['goal']}"
                    if context:
                        backstory += f"\n\n你的工作经验：\n{context}"

                    from crewai import LLM

                    llm = LLM(
                        model="anthropic/claude-opus-4-6"
                        # 不设置max_tokens限制，让模型自由输出
                    )

                    agent = Agent(
                        role=agent_config['role'],
                        goal=agent_config['goal'],
                        backstory=backstory,
                        verbose=True,
                        allow_delegation=True,
                        tools=[],
                        llm=llm,
                        max_iter=25
                    )
                    agents.append(agent)

                # 创建 Crew（手动创建 Memory 实例以配置 LLM）
                process_type = Process.hierarchical if team_info.get('process') == "hierarchical" else Process.sequential

                # 创建 Memory 实例
                from crewai.memory.unified_memory import Memory
                from crewai.rag.embeddings.factory import build_embedder

                embedder_config = {
                    "provider": "sentence-transformer",
                    "config": {
                        "model_name": "all-MiniLM-L6-v2"
                    }
                }
                embedder = build_embedder(embedder_config)

                memory = Memory(
                    llm="anthropic/claude-opus-4-6",  # 使用 Opus（分析可能失败但会用默认值）
                    embedder=embedder
                )

                crew = Crew(
                    agents=agents,
                    tasks=[],
                    process=process_type,
                    verbose=True,
                    memory=memory  # 传入配置好的 Memory 实例
                )

                self.active_crews[team_id] = crew
                print(f"已加载团队: {team_info['name']} (ID: {team_id})")

            except Exception as e:
                print(f"加载团队失败 {team_file}: {e}")
                import traceback
                traceback.print_exc()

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

            # 使用字符串格式传递模型，LiteLLM会自动使用环境变量中的API配置
            from crewai import LLM

            llm = LLM(
                model="anthropic/claude-opus-4-6"
                # 不设置max_tokens限制，让模型自由输出
            )

            agent = Agent(
                role=config['role'],
                goal=config['goal'],
                backstory=backstory,
                verbose=verbose,
                allow_delegation=config.get('allow_delegation', True),
                tools=config.get('tools', []),
                llm=llm,
                max_iter=25
            )
            agents.append(agent)

        # 创建 Crew（手动创建 Memory 实例以配置 LLM）
        process_type = Process.hierarchical if process == "hierarchical" else Process.sequential

        # 创建 Memory 实例
        from crewai.memory.unified_memory import Memory
        from crewai.rag.embeddings.factory import build_embedder

        embedder_config = {
            "provider": "sentence-transformer",
            "config": {
                "model_name": "all-MiniLM-L6-v2"
            }
        }
        embedder = build_embedder(embedder_config)

        memory = Memory(
            llm=llm,  # 使用 Agent 的 LLM
            embedder=embedder
        )

        crew = Crew(
            agents=agents,
            tasks=[],
            process=process_type,
            verbose=verbose,
            memory=memory  # 传入配置好的 Memory 实例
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
        """分配任务（异步执行）"""
        if not CREWAI_AVAILABLE:
            return {"error": "CrewAI 未安装"}

        if team_id not in self.active_crews:
            return {"error": "团队不存在"}

        task_id = str(uuid.uuid4())

        # 立即返回任务ID，任务在后台执行
        import threading
        thread = threading.Thread(
            target=self._execute_task_async,
            args=(team_id, task_id, task_description, expected_output)
        )
        thread.daemon = True
        thread.start()

        return {
            "team_id": team_id,
            "task_id": task_id,
            "status": "started",
            "message": "任务已开始执行"
        }

    def _execute_task_async(self, team_id: str, task_id: str, task_description: str, expected_output: str):
        """使用CrewAI原生方式执行任务，让多个Agent根据各自的goal协作完成"""
        from crewai.events.event_bus import crewai_event_bus
        from crewai.events.types.task_events import TaskStartedEvent, TaskCompletedEvent

        crew = self.active_crews[team_id]
        memory = self.team_memories[team_id]
        agents = crew.agents

        # 创建任务结果目录
        team_results_dir = self.results_dir / team_id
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
            "agents_work": [],
            "current_step": 0,
            "total_steps": len(agents),
            "final_result": None
        }
        self._save_task_result(task_result_file, task_result)

        # 用于标记是否正在续写，避免续写任务触发事件处理
        is_continuing = {"value": False}

        # 定义事件监听器
        def on_task_started(source, event: TaskStartedEvent):
            """任务开始时更新Agent状态"""
            if is_continuing["value"]:
                return  # 续写任务不触发状态更新

            if hasattr(event, 'task') and event.task and hasattr(event.task, 'agent'):
                agent_role = event.task.agent.role
                step_num = len(task_result["agents_work"]) + 1
                self.update_agent_state(team_id, agent_role, "working", f"正在执行任务（步骤{step_num}/{len(agents)}）")

        def on_task_completed(source, event: TaskCompletedEvent):
            """任务完成时的简单日志（续写逻辑已在callback中处理）"""
            if is_continuing["value"]:
                return  # 续写任务不触发事件处理

            if hasattr(event, 'output') and hasattr(event.output, 'agent'):
                agent_role = event.output.agent
                print(f"[事件] {agent_role} 任务完成事件触发")

        # 注册事件监听
        crewai_event_bus.register_handler(TaskStartedEvent, on_task_started)
        crewai_event_bus.register_handler(TaskCompletedEvent, on_task_completed)

        try:
            # 为每个Agent创建任务
            tasks = []
            completion_marker = "TASK_COMPLETED_MARKER"

            # 创建续写处理函数
            def create_continuation_handler(agent_obj, task_result, task_result_file):
                """为每个任务创建续写处理的 callback"""
                def handle_task_completion(task_output):
                    """任务完成后的回调，处理续写逻辑"""
                    agent_role = agent_obj.role
                    output_text = str(task_output.raw)

                    # 查找或创建 agent_work 记录
                    agent_work = None
                    for work in task_result["agents_work"]:
                        if work["agent"] == agent_role:
                            agent_work = work
                            break

                    if not agent_work:
                        agent_work = {
                            "step": len(task_result["agents_work"]) + 1,
                            "agent": agent_role,
                            "output": output_text,
                            "completed_at": datetime.now().isoformat()
                        }
                        task_result["agents_work"].append(agent_work)
                        task_result["current_step"] = len(task_result["agents_work"])
                    else:
                        agent_work["output"] = output_text
                        agent_work["completed_at"] = datetime.now().isoformat()

                    self._save_task_result(task_result_file, task_result)

                    # 检查是否需要续写
                    continuation_count = 0
                    max_continuation_attempts = 10

                    print(f"\n[Callback] {agent_role} 初始输出长度: {len(output_text)} 字符")
                    print(f"[Callback] 检查是否包含完成标记: {self._is_output_incomplete(output_text)}")

                    while self._is_output_incomplete(output_text) and continuation_count < max_continuation_attempts:
                        continuation_count += 1
                        print(f"\n[Callback续写] 检测到{agent_role}的输出不完整，请求继续输出（第{continuation_count}次）...")

                        self.update_agent_state(team_id, agent_role, "working", f"继续完成输出（第{continuation_count}次）")

                        try:
                            # 创建续写任务
                            continuation_task = Task(
                                description=f"Continue from where you left off. Your previous output ended with:\n\n...{output_text[-500:]}\n\nContinue writing until completely finished, then write '{completion_marker}' at the end.",
                                expected_output="Complete continuation",
                                agent=agent_obj
                            )

                            # 执行续写
                            continuation_crew = Crew(
                                agents=[agent_obj],
                                tasks=[continuation_task],
                                process=Process.sequential,
                                verbose=True,
                                memory=False
                            )

                            continuation_result = continuation_crew.kickoff()
                            continuation_text = str(continuation_result)

                            # 连贯合并输出
                            output_text = output_text + "\n\n" + continuation_text
                            agent_work["output"] = output_text
                            agent_work["continuation_attempts"] = continuation_count

                            # 实时保存
                            self._save_task_result(task_result_file, task_result)
                            print(f"[Callback续写] {agent_role}续写完成，当前输出长度：{len(output_text)}字符")
                        except Exception as e:
                            print(f"[Callback续写] {agent_role}续写失败: {e}")
                            import traceback
                            traceback.print_exc()
                            break

                    if continuation_count == 0:
                        print(f"[Callback] {agent_role} 输出已完整，无需续写")
                    else:
                        print(f"[Callback] {agent_role} 完成 {continuation_count} 次续写")

                    self.update_agent_state(team_id, agent_role, "idle", f"已完成（续写{continuation_count}次）")

                return handle_task_completion

            for i, agent in enumerate(agents):
                # 在任务描述中添加完成标记要求
                task_desc_with_marker = task_description + "\n\nIMPORTANT: When you finish all your work, write '" + completion_marker + "' at the end."

                task = Task(
                    description=task_desc_with_marker,
                    expected_output=expected_output,
                    agent=agent,
                    callback=create_continuation_handler(agent, task_result, task_result_file)
                )

                # 设置context：后续任务可以看到前面所有任务的输出
                if i > 0:
                    task.context = tasks[:i]

                tasks.append(task)

            # 使用CrewAI原生方式：创建带任务的Crew并执行（手动创建 Memory）
            from crewai.memory.unified_memory import Memory
            from crewai.rag.embeddings.factory import build_embedder

            embedder_config = {
                "provider": "sentence-transformer",
                "config": {
                    "model_name": "all-MiniLM-L6-v2"
                }
            }
            embedder = build_embedder(embedder_config)

            # 使用第一个 agent 的 LLM
            memory = Memory(
                llm=agents[0].llm if agents else "anthropic/claude-opus-4-6",
                embedder=embedder
            )

            crew_with_tasks = Crew(
                agents=agents,
                tasks=tasks,
                process=Process.sequential,
                verbose=True,
                memory=memory
            )

            # 执行任务（CrewAI会按顺序执行，每个Agent的callback会处理续写）
            result = crew_with_tasks.kickoff()

            # 所有Agent完成工作
            task_result["status"] = "completed"
            task_result["completed_at"] = datetime.now().isoformat()
            task_result["final_result"] = str(result)
            self._save_task_result(task_result_file, task_result)

            # 更新团队记忆（使用自定义的 TeamMemory，不是 CrewAI 的 Memory）
            team_memory = self.team_memories[team_id]
            team_memory.add_task_record({
                "task_id": task_id,
                "description": task_description,
                "result": task_result["final_result"],
                "agents_involved": [agent.role for agent in agents],
                "status": "completed",
                "completed_at": task_result["completed_at"]
            })

            for agent in agents:
                team_memory.update_agent_memory(
                    agent.role,
                    {
                        "task": task_description,
                        "summary": f"参与完成任务: {task_description[:50]}..."
                    }
                )

        except Exception as e:
            task_result["status"] = "error"
            task_result["error"] = str(e)
            task_result["completed_at"] = datetime.now().isoformat()
            self._save_task_result(task_result_file, task_result)

            for agent in agents:
                self.update_agent_state(team_id, agent.role, "error", str(e))

        finally:
            # 清理事件监听器
            crewai_event_bus.off(TaskStartedEvent, on_task_started)
            crewai_event_bus.off(TaskCompletedEvent, on_task_completed)

    def _is_output_incomplete(self, output: str) -> bool:
        """检测输出是否不完整 - 检查是否包含完成标记"""
        if not output:
            return True

        # 检查是否包含完成标记
        completion_markers = ["TASK_COMPLETED_MARKER", "全部完成", "任务完成", "输出完成", "COMPLETE", "DONE"]

        for marker in completion_markers:
            if marker in output:
                return False

        # 没有完成标记，说明被截断了
        return True

    def _save_task_result(self, file_path: Path, result: Dict):
        """保存任务结果"""
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)

    def get_task_progress(self, team_id: str, task_id: str) -> Optional[Dict]:
        """获取任务执行进度"""
        task_file = self.results_dir / team_id / f"{task_id}.json"
        if task_file.exists():
            with open(task_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        return None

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
