import os
import yaml
import time
import uuid
from typing import Dict, Any, List

class MemoryService:
    def __init__(self, data_dir: str):
        self.memory_file = os.path.join(data_dir, ".memory.yaml")
        self._ensure_file()

    def _ensure_file(self):
        if not os.path.exists(self.memory_file):
            default_data = {
                "owner": "Ricardo",
                "memories": [
                    {
                        "id": "mem_1",
                        "topic": "Identidade do Dono",
                        "content": "Ricardo é o seu criador, dono e amigo que mora com você.",
                        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S")
                    },
                    {
                        "id": "mem_2",
                        "topic": "Gostos Musicais",
                        "content": "O Ricardo gosta de ouvir forró e música brasileira animada.",
                        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S")
                    }
                ]
            }
            try:
                with open(self.memory_file, "w", encoding="utf-8") as f:
                    yaml.dump(default_data, f, allow_unicode=True, sort_keys=False)
            except Exception as e:
                print(f"Erro ao criar .memory.yaml inicial: {e}")

    def get_all(self) -> Dict[str, Any]:
        if not os.path.exists(self.memory_file):
            return {"owner": "Ricardo", "memories": []}
        try:
            with open(self.memory_file, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
                if not data:
                    return {"owner": "Ricardo", "memories": []}
                # Se for formato antigo (string ou dicionario simples por role_id)
                if isinstance(data, dict) and "memories" not in data:
                    mem_list = []
                    for k, v in data.items():
                        mem_list.append({
                            "id": f"mem_{uuid.uuid4().hex[:6]}",
                            "topic": str(k),
                            "content": str(v),
                            "updated_at": time.strftime("%Y-%m-%d %H:%M:%S")
                        })
                    return {"owner": "Ricardo", "memories": mem_list}
                elif isinstance(data, list):
                    return {"owner": "Ricardo", "memories": data}
                return data
        except Exception as e:
            print(f"Erro ao ler .memory.yaml: {e}")
            return {"owner": "Ricardo", "memories": []}

    def save_all(self, data: Dict[str, Any]) -> bool:
        try:
            with open(self.memory_file, "w", encoding="utf-8") as f:
                yaml.dump(data, f, allow_unicode=True, sort_keys=False)
            return True
        except Exception as e:
            print(f"Erro ao salvar .memory.yaml: {e}")
            return False

    def add_or_update(self, topic: str, content: str, mem_id: str = None) -> Dict[str, Any]:
        data = self.get_all()
        memories = data.get("memories", [])
        now_str = time.strftime("%Y-%m-%d %H:%M:%S")

        if mem_id:
            # Atualiza existente
            for m in memories:
                if m.get("id") == mem_id:
                    m["topic"] = topic
                    m["content"] = content
                    m["updated_at"] = now_str
                    self.save_all(data)
                    return m
        # Novo item
        new_item = {
            "id": f"mem_{uuid.uuid4().hex[:6]}",
            "topic": topic,
            "content": content,
            "updated_at": now_str
        }
        memories.insert(0, new_item)
        data["memories"] = memories
        self.save_all(data)
        return new_item

    def delete(self, mem_id: str) -> bool:
        data = self.get_all()
        memories = data.get("memories", [])
        filtered = [m for m in memories if m.get("id") != mem_id]
        if len(filtered) != len(memories):
            data["memories"] = filtered
            return self.save_all(data)
        return False

    def add_or_update_by_topic(self, topic: str, content: str) -> Dict[str, Any]:
        data = self.get_all()
        memories = data.get("memories", [])
        now_str = time.strftime("%Y-%m-%d %H:%M:%S")
        target_topic = (topic or "Geral").strip().lower()

        # Verifica se já existe um tópico correspondente
        for m in memories:
            if m.get("topic", "").strip().lower() == target_topic:
                m["topic"] = topic.strip()
                m["content"] = content.strip()
                m["updated_at"] = now_str
                self.save_all(data)
                return m

        # Se não existe, cria novo
        new_item = {
            "id": f"mem_{uuid.uuid4().hex[:6]}",
            "topic": topic.strip() if topic else "Geral",
            "content": content.strip() if content else "",
            "updated_at": now_str
        }
        memories.insert(0, new_item)
        data["memories"] = memories
        self.save_all(data)
        return new_item

    def delete_by_topic(self, topic_or_id: str) -> bool:
        data = self.get_all()
        memories = data.get("memories", [])
        target = (topic_or_id or "").strip().lower()
        filtered = [
            m for m in memories
            if m.get("id", "").lower() != target and m.get("topic", "").strip().lower() != target
        ]
        if len(filtered) != len(memories):
            data["memories"] = filtered
            return self.save_all(data)
        return False

    def search(self, query: str = "") -> List[Dict[str, Any]]:
        data = self.get_all()
        memories = data.get("memories", [])
        q = (query or "").strip().lower()
        if not q:
            return memories
        return [
            m for m in memories
            if q in m.get("topic", "").lower() or q in m.get("content", "").lower()
        ]

    def format_for_context(self) -> str:
        data = self.get_all()
        memories = data.get("memories", [])
        if not memories:
            return ""

        lines = [
            "\n[MEMÓRIAS PERMANENTES E FATOS GUARDADOS (LEMBRE-SE SEMPRE DESTES FATOS NAS SUAS RESPOSTAS)]:"
        ]
        for m in memories:
            topic = m.get("topic", "Geral")
            content = m.get("content", "").strip()
            if content:
                lines.append(f"- **{topic}**: {content}")
        return "\n".join(lines)


# Instância Singleton compartilhada
_memory_service_instance = None

def get_memory_service(data_dir: str = None) -> MemoryService:
    global _memory_service_instance
    if _memory_service_instance is None:
        if data_dir is None:
            from config.config_loader import get_project_dir
            data_dir = os.path.join(get_project_dir(), "data")
        _memory_service_instance = MemoryService(data_dir)
    return _memory_service_instance
