import re

file_path = "core/providers/tools/unified_tool_manager.py"
with open(file_path, "r", encoding="utf-8") as f:
    content = f.read()

# Replace the timer task to look up the active connection
pattern = re.compile(r"async def timer_alert_task\(\):\n(.*?)\n\s+asyncio\.create_task\(timer_alert_task\(\)\)", re.DOTALL)

replacement = r"""async def timer_alert_task():
                        await asyncio.sleep(duration_min * 60)
                        msg = f"O timer '{label}' de {duration_min} minutos acabou de expirar! Faca um som (como Bip Bip!) e avise que o tempo acabou!"
                        from core.handle.receiveAudioHandle import startToChat
                        active_conn = self.conn
                        device_id = self.conn.device_id if hasattr(self.conn, "device_id") else None
                        if device_id and hasattr(self.conn, "server") and hasattr(self.conn.server, "active_connections"):
                            active_conn = self.conn.server.active_connections.get(device_id, self.conn)
                        await startToChat(active_conn, msg)
                    asyncio.create_task(timer_alert_task())"""

content = pattern.sub(replacement, content)

with open(file_path, "w", encoding="utf-8") as f:
    f.write(content)
print("Patched unified_tool_manager.py to use active connection!")
