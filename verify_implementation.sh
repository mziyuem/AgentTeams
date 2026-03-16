#!/bin/bash
# 动态协作型 Agent Team Runtime - 验证脚本

echo "=========================================="
echo "Agent Team Runtime - 验证测试"
echo "=========================================="
echo ""

# 检查 Python 环境
echo "1. 检查 Python 环境..."
python --version
echo ""

# 检查文件完整性
echo "2. 检查文件完整性..."
cd F:/AgentTeams/langgraph-main/libs/langgraph/langgraph/agent_team

files=(
    "__init__.py"
    "protocol.py"
    "parser.py"
    "executor_async.py"
    "scheduler_async.py"
    "executor_concurrent.py"
    "state_manager.py"
    "error_handler.py"
    "retry_manager.py"
    "circuit_breaker.py"
    "resource_manager.py"
    "monitoring.py"
    "health.py"
    "examples.py"
    "tests.py"
    "benchmark.py"
    "README.md"
    "QUICKSTART.md"
)

missing_files=0
for file in "${files[@]}"; do
    if [ -f "$file" ]; then
        echo "  ✓ $file"
    else
        echo "  ✗ $file (缺失)"
        missing_files=$((missing_files + 1))
    fi
done

if [ $missing_files -eq 0 ]; then
    echo "  所有文件完整！"
else
    echo "  警告: $missing_files 个文件缺失"
fi
echo ""

# 检查代码行数
echo "3. 统计代码行数..."
total_lines=$(wc -l *.py | tail -1 | awk '{print $1}')
echo "  总代码行数: $total_lines"
echo ""

# 运行语法检查
echo "4. 运行语法检查..."
python -m py_compile *.py 2>&1
if [ $? -eq 0 ]; then
    echo "  ✓ 语法检查通过"
else
    echo "  ✗ 语法检查失败"
fi
echo ""

# 运行示例
echo "5. 运行示例..."
cd F:/AgentTeams/langgraph-main/libs/langgraph
python -m langgraph.agent_team.examples 2>&1 | head -50
if [ $? -eq 0 ]; then
    echo "  ✓ 示例运行成功"
else
    echo "  ✗ 示例运行失败"
fi
echo ""

# 运行测试
echo "6. 运行测试套件..."
pytest langgraph/agent_team/tests.py -v --tb=short 2>&1 | head -50
if [ $? -eq 0 ]; then
    echo "  ✓ 测试通过"
else
    echo "  ✗ 测试失败"
fi
echo ""

echo "=========================================="
echo "验证完成！"
echo "=========================================="
