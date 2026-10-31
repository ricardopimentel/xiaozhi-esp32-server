
import re

file_path = "core/websocket_server.py"
with open(file_path, "r", encoding="utf-8") as f:
    content = f.read()

if "self.active_connections" not in content:
    init_replace = """        self._memory = modules["memory"] if "memory" in modules else None
        self.active_connections = {}"""
    content = content.replace("        self._memory = modules[\"memory\"] if \"memory\" in modules else None", init_replace)

    handle_replace = """        handler = ConnectionHandler(
            self.config,
            self._vad,
            self._asr,
            self._llm,
            self._memory,
            self._intent,
            self,  # .serverz<
        )
        device_id = websocket.request.headers.get("device-id")
        if device_id:
            self.active_connections[device_id] = handler
        try:
            await handler.handle_connection(websocket)
        except Exception as e:"""
        
    old_handle = """        handler = ConnectionHandler(
            self.config,
            self._vad,
            self._asr,
            self._llm,
            self._memory,
            self._intent,
            self,  # .serverz<
        )
        try:
            await handler.handle_connection(websocket)
        except Exception as e:"""
        
    content = content.replace(old_handle, handle_replace)

    with open(file_path, "w", encoding="utf-8") as f:
        f.write(content)
    print("Patched websocket_server.py!")
else:
    print("Already patched websocket_server.py!")

