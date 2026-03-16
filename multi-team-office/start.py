#!/usr/bin/env python3
"""
简化版启动脚本 - 不依赖 CrewAI
用于测试系统基础功能
"""
import os
import sys
import subprocess
from pathlib import Path

def print_banner():
    print("=" * 70)
    print("🏢 多团队协作办公室系统")
    print("   基于 CrewAI 的多智能体协作可视化平台")
    print("=" * 70)
    print()

def check_python_version():
    """检查 Python 版本"""
    version = sys.version_info
    if version.major < 3 or (version.major == 3 and version.minor < 8):
        print("❌ 错误: 需要 Python 3.8 或更高版本")
        print(f"   当前版本: Python {version.major}.{version.minor}.{version.micro}")
        sys.exit(1)
    print(f"✓ Python 版本: {version.major}.{version.minor}.{version.micro}")

def install_dependencies():
    """安装依赖"""
    print("\n📦 安装依赖包...")
    backend_dir = Path(__file__).parent / "backend"
    requirements_file = backend_dir / "requirements.txt"

    if not requirements_file.exists():
        print("❌ 错误: requirements.txt 文件不存在")
        sys.exit(1)

    try:
        print("\n这可能需要几分钟时间，请耐心等待...")
        subprocess.check_call([
            sys.executable, "-m", "pip", "install", "-r", str(requirements_file)
        ])
        print("✓ 依赖安装完成")
    except subprocess.CalledProcessError as e:
        print(f"❌ 依赖安装失败: {e}")
        print("\n提示: 如果安装失败，可以尝试:")
        print("  1. 升级 pip: python -m pip install --upgrade pip")
        print("  2. 使用国内镜像: pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple")
        sys.exit(1)

def create_directories():
    """创建必要的目录"""
    print("\n📁 创建数据目录...")
    dirs = [
        "data/teams",
        "data/memories",
        "data/collaboration",
        "assets/rooms",
        "assets/characters"
    ]

    for dir_path in dirs:
        Path(dir_path).mkdir(parents=True, exist_ok=True)

    print("✓ 目录创建完成")

def copy_assets():
    """复制资源文件"""
    print("\n🎨 复制资源文件...")

    # 复制 Person 素材
    person_src = Path(__file__).parent.parent / "Person"
    person_dst = Path(__file__).parent / "assets" / "characters"

    if person_src.exists():
        import shutil
        if person_dst.exists():
            shutil.rmtree(person_dst)
        shutil.copytree(person_src, person_dst)
        print(f"✓ 复制角色素材: {len(list(person_dst.glob('*')))} 个文件")
    else:
        print("⚠ 警告: Person 目录不存在，跳过")

    # 复制 Room 素材
    room_src = Path(__file__).parent.parent / "Room"
    room_dst = Path(__file__).parent / "assets" / "rooms"

    if room_src.exists():
        import shutil
        if room_dst.exists():
            shutil.rmtree(room_dst)
        shutil.copytree(room_src, room_dst)
        print(f"✓ 复制房间素材: {len(list(room_dst.glob('*')))} 个文件")
    else:
        print("⚠ 警告: Room 目录不存在，跳过")

def check_crewai():
    """检查 CrewAI 是否可用"""
    print("\n🤖 检查 CrewAI...")
    crewai_path = Path(__file__).parent.parent / "crewAI-main"

    if not crewai_path.exists():
        print("⚠ 警告: crewAI-main 目录不存在")
        print(f"   期望路径: {crewai_path}")
        print("   系统将以简化模式运行（不支持实际 AI 任务执行）")
        return False

    print(f"✓ CrewAI 路径: {crewai_path}")
    return True

def start_server():
    """启动服务器"""
    print("\n" + "=" * 70)
    print("🚀 启动服务器...")
    print("=" * 70)
    print()
    print("访问地址: http://localhost:5000")
    print("按 Ctrl+C 停止服务器")
    print()
    print("=" * 70)
    print()

    backend_dir = Path(__file__).parent / "backend"
    app_file = backend_dir / "app.py"

    # 设置环境变量以修复 Windows GBK 编码问题
    env = os.environ.copy()
    env['PYTHONIOENCODING'] = 'utf-8'

    try:
        # 切换到 backend 目录再启动，确保相对路径正确
        subprocess.run([sys.executable, str(app_file)], cwd=str(backend_dir), env=env)
    except KeyboardInterrupt:
        print("\n\n👋 服务器已停止")
        sys.exit(0)

def main():
    print_banner()

    # 切换到项目目录
    os.chdir(Path(__file__).parent)

    # 检查环境
    check_python_version()
    has_crewai = check_crewai()

    if not has_crewai:
        print("\n" + "!" * 70)
        print("注意: CrewAI 未找到，系统将以演示模式运行")
        print("你可以:")
        print("  1. 查看 Web 界面和可视化功能")
        print("  2. 创建团队（但不能执行实际 AI 任务）")
        print("  3. 测试 API 接口")
        print("!" * 70)
        input("\n按回车键继续...")

    # 询问是否安装依赖
    print("\n" + "-" * 70)
    install = input("是否安装/更新依赖? (y/n, 默认 y): ").strip().lower()
    if install != 'n':
        install_dependencies()

    # 创建目录
    create_directories()

    # 复制资源
    copy = input("\n是否复制资源文件? (y/n, 默认 y): ").strip().lower()
    if copy != 'n':
        copy_assets()

    # 启动服务器
    print("\n准备启动服务器...")
    input("按回车键继续...")
    start_server()

if __name__ == "__main__":
    main()
