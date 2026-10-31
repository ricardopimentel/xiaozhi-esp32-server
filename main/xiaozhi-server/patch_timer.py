import re

file_path = "core/providers/tools/unified_tool_manager.py"
with open(file_path, "r", encoding="utf-8") as f:
    content = f.read()

if "import asyncio" not in content:
    content = "import asyncio\n" + content

# Since the previous replace string had garbled Chinese comments, we can just use regex or match the english parts.
pattern = re.compile(r"(result = await executor\.execute\(self\.conn, tool_name, arguments\)\n\s+self\.logger\.debug\([^\n]+\)\n\s+)(return result)")

replacement = r"""\1
            # Intercept self_start_timer to trigger LLM when it finishes
            if tool_name == "self_start_timer" and hasattr(result, "isError") and not result.isError:
                duration_min = float(arguments.get("duration_minutes", 0))
                label = arguments.get("label", "Timer")
                if duration_min > 0:
                    async def timer_alert_task():
                        await asyncio.sleep(duration_min * 60)
                        # Push a fake message to trigger LLM response
                        msg = f"O timer '{label}' de {duration_min} minutos acabou de expirar! Faca um som (como Bip Bip!) e avise que o tempo acabou!"
                        from core.handle.receiveAudioHandle import startToChat
                        await startToChat(self.conn, msg)
                    asyncio.create_task(timer_alert_task())
            \2"""

content = pattern.sub(replacement, content)

with open(file_path, "w", encoding="utf-8") as f:
    f.write(content)
print("Patched unified_tool_manager.py to intercept timer!")
