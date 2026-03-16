# Read the file
with open('tomato_novel_team_autonomous.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Fix the result access
old_line = "            final_output = result.get('final_result', {}).get('workflow_output', '')"
new_line = "            final_output = result.get('final_output', '')"

content = content.replace(old_line, new_line)

# Write back
with open('tomato_novel_team_autonomous.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Fixed result access in tomato_novel_team_autonomous.py")
