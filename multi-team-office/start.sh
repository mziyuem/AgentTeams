#!/bin/bash
# Linux/Mac 启动脚本

echo "========================================"
echo "多团队协作办公室系统"
echo "========================================"
echo ""

# 检查 Python
if ! command -v python3 &> /dev/null; then
    echo "错误: 未找到 Python3"
    echo "请先安装 Python 3.8 或更高版本"
    exit 1
fi

echo "正在启动系统..."
echo ""

# 启动 Python 脚本
python3 start.py
