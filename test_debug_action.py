"""调试action解析"""
import sys
sys.path.insert(0, "F:/AgentTeams/langgraph-main/libs/langgraph")

from langgraph.agent_team import ActionParser

parser = ActionParser()

output = """ACTION: @reviewer
INSTRUCTION: Review this outline
CONTEXT: {"outline": "test"}"""

action = parser.parse(output)
print(f"Type: {action.type}")
print(f"Target: {action.target_agent}")
print(f"Instruction: {action.instruction}")
