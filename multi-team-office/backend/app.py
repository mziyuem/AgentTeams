"""
Flask 后端主应用
提供 API 接口用于团队管理和可视化
"""
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from pathlib import Path
import json
from datetime import datetime
from crewai_manager import CrewAIManager
from iterative_workflow import IterativeWorkflow
from collaborative_workflow import CollaborativeWorkflow

app = Flask(__name__)
CORS(app)

# 初始化 CrewAI 团队管理器
crew_manager = CrewAIManager()

# 初始化迭代工作流
iterative_workflow = IterativeWorkflow(crew_manager)

# 初始化协作工作流
collaborative_workflow = CollaborativeWorkflow(crew_manager)

# 静态文件路径
FRONTEND_DIR = Path(__file__).parent.parent / "frontend"
ASSETS_DIR = Path(__file__).parent.parent / "assets"


@app.route('/')
def index():
    """主页"""
    return send_from_directory(FRONTEND_DIR, 'index.html')


@app.route('/<path:filename>')
def serve_frontend_files(filename):
    """提供前端文件"""
    if filename.endswith('.js') or filename.endswith('.css'):
        return send_from_directory(FRONTEND_DIR, filename)
    return send_from_directory(FRONTEND_DIR, 'index.html')


@app.route('/assets/<path:filename>')
def serve_assets(filename):
    """提供资源文件"""
    return send_from_directory(ASSETS_DIR, filename)


# ==================== CrewAI 团队管理 API ====================

@app.route('/api/crewai/teams', methods=['GET'])
def crewai_list_teams():
    """获取所有团队"""
    teams = crew_manager.list_teams()
    return jsonify({"success": True, "teams": teams, "count": len(teams)})


@app.route('/api/crewai/teams', methods=['POST'])
def crewai_create_team():
    """创建团队"""
    data = request.json
    name = data.get("name")
    agents_config = data.get("agents", [])
    room_id = data.get("room_id", 0)
    process = data.get("process", "sequential")

    if not name or not agents_config:
        return jsonify({"success": False, "error": "缺少必要参数"}), 400

    try:
        team_info = crew_manager.create_team(
            name=name,
            agents_config=agents_config,
            room_id=room_id,
            process=process
        )
        return jsonify({"success": True, "team": team_info})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/crewai/teams/<team_id>', methods=['GET'])
def crewai_get_team(team_id):
    """获取团队信息"""
    team_info = crew_manager.get_team_info(team_id)
    if not team_info:
        return jsonify({"success": False, "error": "团队不存在"}), 404
    return jsonify({"success": True, "team": team_info})


@app.route('/api/crewai/teams/<team_id>/state', methods=['GET'])
def crewai_get_team_state(team_id):
    """获取团队实时状态"""
    state = crew_manager.get_team_state(team_id)
    if not state:
        return jsonify({"success": False, "error": "团队不存在"}), 404
    return jsonify({"success": True, "state": state})


@app.route('/api/crewai/teams/<team_id>/tasks', methods=['POST'])
def crewai_assign_task(team_id):
    """分配任务"""
    data = request.json
    task_description = data.get("description")
    expected_output = data.get("expected_output")
    workflow_type = data.get("workflow_type", "sequential")  # sequential, iterative, collaborative
    max_iterations = data.get("max_iterations", 3)  # 迭代工作流的最大迭代次数
    max_depth = data.get("max_depth", 10)  # 协作工作流的最大协作深度

    if not task_description or not expected_output:
        return jsonify({"success": False, "error": "缺少必要参数"}), 400

    try:
        import uuid
        task_id = str(uuid.uuid4())

        if workflow_type == "collaborative":
            # 使用协作工作流（支持 @ 机制和树状协作）
            import threading
            def run_collaborative():
                collaborative_workflow.execute_collaborative_task(
                    team_id=team_id,
                    task_id=task_id,
                    task_description=task_description,
                    expected_output=expected_output,
                    max_depth=max_depth
                )

            thread = threading.Thread(target=run_collaborative)
            thread.daemon = True
            thread.start()

            return jsonify({
                "success": True,
                "result": {
                    "team_id": team_id,
                    "task_id": task_id,
                    "status": "started",
                    "message": "协作工作流已开始执行（支持 @ 机制）",
                    "workflow_type": "collaborative"
                }
            })

        elif workflow_type == "iterative":
            # 使用迭代工作流（带审查-修改循环）
            import threading
            def run_iterative():
                iterative_workflow.execute_with_review_loop(
                    team_id=team_id,
                    task_id=task_id,
                    task_description=task_description,
                    expected_output=expected_output,
                    max_iterations=max_iterations
                )

            thread = threading.Thread(target=run_iterative)
            thread.daemon = True
            thread.start()

            return jsonify({
                "success": True,
                "result": {
                    "team_id": team_id,
                    "task_id": task_id,
                    "status": "started",
                    "message": "迭代工作流已开始执行",
                    "workflow_type": "iterative"
                }
            })
        else:
            # 使用原有的顺序工作流
            result = crew_manager.assign_task(
                team_id=team_id,
                task_description=task_description,
                expected_output=expected_output
            )
            return jsonify({"success": True, "result": result})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/crewai/teams/<team_id>/tasks/<task_id>/progress', methods=['GET'])
def crewai_get_task_progress(team_id, task_id):
    """获取任务执行进度"""
    progress = crew_manager.get_task_progress(team_id, task_id)
    if not progress:
        return jsonify({"success": False, "error": "任务不存在"}), 404
    return jsonify({"success": True, "progress": progress})


# ==================== 健康检查 ====================

@app.route('/health', methods=['GET'])
def health_check():
    """健康检查"""
    return jsonify({
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "teams_count": len(crew_manager.list_teams())
    })




if __name__ == '__main__':
    print("=" * 60)
    print("多团队协作办公室系统启动中...")
    print("=" * 60)
    print(f"前端目录: {FRONTEND_DIR}")
    print(f"资源目录: {ASSETS_DIR}")
    print("=" * 60)
    print("访问地址: http://localhost:5000")
    print("API 文档: http://localhost:5000/api/crewai/teams")
    print("=" * 60)

    app.run(host='0.0.0.0', port=5000, debug=True)
