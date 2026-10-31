
import re

file_path = "core/providers/tools/unified_tool_manager.py"
with open(file_path, "r", encoding="utf-8") as f:
    content = f.read()

if "asyncio" not in content:
    content = "import asyncio\n" + content

old_code = """            result = await executor.execute(self.conn, tool_name, arguments)
            self.logger.debug(f".%O"zo: {result}")
            return result"""

new_code = """            result = await executor.execute(self.conn, tool_name, arguments)
            self.logger.debug(f".%O"zo: {result}")
            
            # Intercept self_start_timer to trigger LLM when it finishes
            if tool_name == "self_start_timer" and not result.isError:
                duration_min = float(arguments.get("duration_minutes", 0))
                label = arguments.get("label", "Timer")
                if duration_min > 0:
                    async def timer_alert_task():
                        await asyncio.sleep(duration_min * 60)
                        # Push a fake message to trigger LLM response
                        msg = {
                            "type": "listen",
                            "state": "detect",
                            "text": f"O timer \\"{label}\\" de {duration_min} minutos acabou de expirar! Faça um som onomatopeico (como Bip Bip!) e avise que o tempo acabou!"
                        }
                        if hasattr(self.conn, "server") and hasattr(self.conn.server, "text_processor"):
                            await self.conn.server.text_processor.process_message(self.conn, __import__("json").dumps(msg))
                        else:
                            # Direct processing if server structure differs
                            from core.handle.receiveAudioHandle import startToChat
                            await startToChat(self.conn, msg["text"])
                            
                    asyncio.create_task(timer_alert_task())
                    
            return result"""

content = content.replace(old_code, new_code)
with open(file_path, "w", encoding="utf-8") as f:
    f.write(content)
print("Patched unified_tool_manager.py to intercept timer!")

