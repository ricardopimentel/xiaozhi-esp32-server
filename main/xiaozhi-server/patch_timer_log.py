import re
file_path = 'core/providers/tools/unified_tool_manager.py'
with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

pattern = r'await asyncio\.sleep\(duration_min \* 60\)'
repl = 'await asyncio.sleep(duration_min * 60)\n                        self.logger.info(f"Timer {label} disparado no Python!")'
content = re.sub(pattern, repl, content)

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(content)
print('Added logging to timer_alert_task!')
