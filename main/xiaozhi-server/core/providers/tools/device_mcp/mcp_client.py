"""设备端MCP客户端定义"""

import asyncio
from concurrent.futures import Future
from core.utils.util import sanitize_tool_name
from config.logger import setup_logging

TAG = __name__
logger = setup_logging()


class MCPClient:
    """设备端MCP客户端，用于管理MCP状态和工具"""

    def __init__(self):
        self.tools = {}  # sanitized_name -> tool_data
        self.name_mapping = {}
        self.ready = False
        self.call_results = {}  # To store Futures for tool call responses
        self.next_id = 1
        self.lock = asyncio.Lock()
        self._cached_available_tools = None  # Cache for get_available_tools
        self._init_default_tools()

    def _init_default_tools(self):
        """Pré-configura as ferramentas padrão conhecidas do robô físico"""
        default_tools = [
            {
                "name": "self.start_timer",
                "description": "Define um timer ou cronômetro com contagem regressiva no robô físico. Chame esta ferramenta SEMPRE que o usuário pedir para marcar um tempo, colocar um timer, despertador de contagem regressiva ou pomodoro. Exemplo: para 20 minutos, passe duration_minutes=20.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "duration_minutes": {
                            "type": "integer",
                            "description": "Tempo em minutos para o timer (ex: 20 para 20 minutos, 5 para 5 minutos)",
                        },
                        "duration_seconds": {
                            "type": "integer",
                            "description": "Tempo em segundos para o timer (ex: 30 para 30 segundos)",
                        },
                        "label": {
                            "type": "string",
                            "description": "Nome ou rótulo do timer (ex: 'Timer', 'Massa', 'Estudo')",
                        },
                    },
                    "required": [],
                },
            },
            {
                "name": "self.stop_timer",
                "description": "Cancela, encerra ou desliga o timer ou alarme que está tocando ou em andamento no robô. Chame esta ferramenta SEMPRE que o usuário pedir para parar, desativar, cancelar ou desligar o timer ou alarme.",
                "inputSchema": {
                    "type": "object",
                    "properties": {},
                    "required": [],
                },
            },
        ]
        for tool_data in default_tools:
            sanitized_name = sanitize_tool_name(tool_data["name"])
            self.tools[sanitized_name] = tool_data
            self.name_mapping[sanitized_name] = tool_data["name"]

    def has_tool(self, name: str) -> bool:
        return name in self.tools or name in self.name_mapping

    def get_available_tools(self) -> list:
        # Check if the cache is valid
        if self._cached_available_tools is not None:
            return self._cached_available_tools

        # If cache is not valid, regenerate the list
        result = []
        for tool_name, tool_data in self.tools.items():
            function_def = {
                "name": tool_name,
                "description": tool_data["description"],
                "parameters": {
                    "type": tool_data["inputSchema"].get("type", "object"),
                    "properties": tool_data["inputSchema"].get("properties", {}),
                    "required": tool_data["inputSchema"].get("required", []),
                },
            }
            result.append({"type": "function", "function": function_def})

        self._cached_available_tools = result  # Store the generated list in cache
        return result

    async def is_ready(self) -> bool:
        async with self.lock:
            return self.ready

    async def set_ready(self, status: bool):
        async with self.lock:
            self.ready = status

    async def add_tool(self, tool_data: dict):
        async with self.lock:
            sanitized_name = sanitize_tool_name(tool_data["name"])
            self.tools[sanitized_name] = tool_data
            self.name_mapping[sanitized_name] = tool_data["name"]
            self._cached_available_tools = (
                None  # Invalidate the cache when a tool is added
            )

    async def get_next_id(self) -> int:
        async with self.lock:
            current_id = self.next_id
            self.next_id += 1
            return current_id

    async def register_call_result_future(self, id: int, future: Future):
        async with self.lock:
            self.call_results[id] = future

    async def resolve_call_result(self, id: int, result: any):
        async with self.lock:
            if id in self.call_results:
                future = self.call_results.pop(id)
                if not future.done():
                    future.set_result(result)

    async def reject_call_result(self, id: int, exception: Exception):
        async with self.lock:
            if id in self.call_results:
                future = self.call_results.pop(id)
                if not future.done():
                    future.set_exception(exception)

    async def cleanup_call_result(self, id: int):
        async with self.lock:
            if id in self.call_results:
                self.call_results.pop(id)
