import httpx
from typing import Dict, Any, List
from config.logger import setup_logging

TAG = __name__

class ContextDataProvider:
    """数据上下文填充，负责从配置的API获取数据"""
    
    def __init__(self, config: Dict[str, Any], logger=None):
        self.config = config
        self.logger = logger or setup_logging()
        self.context_data = ""

    def fetch_all(self, device_id: str) -> str:
        """获取所有配置的上下文数据"""
        formatted_lines = []

        context_providers = self.config.get("context_providers", [])
        if context_providers:
            for provider in context_providers:
                url = provider.get("url")
                headers = provider.get("headers", {})

                if not url:
                    continue

                try:
                    headers = headers.copy() if isinstance(headers, dict) else {}
                    headers["device-id"] = device_id
                    response = httpx.get(url, headers=headers, timeout=3)
                    
                    if response.status_code == 200:
                        result = response.json()
                        if isinstance(result, dict):
                            if result.get("code") == 0:
                                data = result.get("data")
                                if isinstance(data, dict):
                                    for k, v in data.items():
                                        formatted_lines.append(f"- **{k}：** {v}")
                                elif isinstance(data, list):
                                    for item in data:
                                        formatted_lines.append(f"- {item}")
                                else:
                                    formatted_lines.append(f"- {data}")
                            else:
                                self.logger.bind(tag=TAG).warning(f"API {url} 返回错误码: {result.get('msg')}")
                        else:
                            self.logger.bind(tag=TAG).warning(f"API {url} 返回的不是JSON字典")
                    else:
                        self.logger.bind(tag=TAG).warning(f"API {url} 请求失败: {response.status_code}")
                except Exception as e:
                    self.logger.bind(tag=TAG).error(f"获取上下文数据 {url} 失败: {e}")

        # Injeta memórias e base de conhecimento locais gerenciadas pelo Console Web
        try:
            import os
            from core.console.memory_service import MemoryService
            from core.console.knowledge_service import KnowledgeService
            from config.config_loader import get_project_dir

            data_dir = os.path.join(get_project_dir(), "data")
            mem_svc = MemoryService(data_dir)
            kb_svc = KnowledgeService(data_dir)

            mem_text = mem_svc.format_for_context()
            if mem_text:
                formatted_lines.append(mem_text)

            kb_text = kb_svc.format_for_context()
            if kb_text:
                formatted_lines.append(kb_text)
        except Exception as e:
            self.logger.bind(tag=TAG).error(f"Erro ao carregar memórias/conhecimento no contexto: {e}")
        
        # 将所有格式化后的行拼接成一个字符串
        self.context_data = "\n".join(formatted_lines)
        if self.context_data:
            self.logger.bind(tag=TAG).debug(f"已注入动态上下文数据:\n{self.context_data}")
        return self.context_data
