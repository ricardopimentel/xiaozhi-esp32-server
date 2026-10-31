import os
import time
from typing import List, Dict, Any

class KnowledgeService:
    def __init__(self, data_dir: str):
        self.knowledge_dir = os.path.join(data_dir, "knowledge")
        self._ensure_dir()

    def _ensure_dir(self):
        if not os.path.exists(self.knowledge_dir):
            os.makedirs(self.knowledge_dir, exist_ok=True)
            # Cria um documento de exemplo se a pasta estiver vazia
            exemplo_path = os.path.join(self.knowledge_dir, "dispositivos_casa.txt")
            if not os.path.exists(exemplo_path):
                try:
                    with open(exemplo_path, "w", encoding="utf-8") as f:
                        f.write(
                            "Dispositivos inteligentes da casa:\n"
                            "- TV da sala: media_player.tv (suporta tocar vídeos do YouTube e ligar/desligar)\n"
                            "- Lâmpadas: controladas pelo Home Assistant\n"
                            "- Servidor do Robô: rodando localmente na máquina do Ricardo\n"
                        )
                except Exception as e:
                    print(f"Erro ao criar exemplo de conhecimento: {e}")

    def list_documents(self) -> List[Dict[str, Any]]:
        if not os.path.exists(self.knowledge_dir):
            return []
        docs = []
        try:
            for fname in sorted(os.listdir(self.knowledge_dir)):
                if fname.endswith((".txt", ".md", ".json")):
                    fpath = os.path.join(self.knowledge_dir, fname)
                    stat = os.stat(fpath)
                    content_excerpt = ""
                    try:
                        with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                            content_excerpt = f.read(150).strip()
                    except Exception:
                        pass
                    docs.append({
                        "filename": fname,
                        "size_bytes": stat.st_size,
                        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(stat.st_mtime)),
                        "excerpt": content_excerpt
                    })
        except Exception as e:
            print(f"Erro ao listar documentos de conhecimento: {e}")
        return docs

    def get_document(self, filename: str) -> str:
        safe_name = os.path.basename(filename)
        fpath = os.path.join(self.knowledge_dir, safe_name)
        if os.path.exists(fpath):
            with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                return f.read()
        return ""

    def save_document(self, filename: str, content: str) -> bool:
        safe_name = os.path.basename(filename)
        if not safe_name.endswith((".txt", ".md")):
            safe_name += ".txt"
        fpath = os.path.join(self.knowledge_dir, safe_name)
        try:
            with open(fpath, "w", encoding="utf-8") as f:
                f.write(content)
            return True
        except Exception as e:
            print(f"Erro ao salvar documento {safe_name}: {e}")
            return False

    def delete_document(self, filename: str) -> bool:
        safe_name = os.path.basename(filename)
        fpath = os.path.join(self.knowledge_dir, safe_name)
        if os.path.exists(fpath):
            try:
                os.remove(fpath)
                return True
            except Exception as e:
                print(f"Erro ao remover documento {safe_name}: {e}")
        return False

    def format_for_context(self, max_chars: int = 2500) -> str:
        docs = self.list_documents()
        if not docs:
            return ""

        total_chars = 0
        sections = ["\n[BASE DE CONHECIMENTO ESPECÍFICA DO ROBÔ]:"]
        for d in docs:
            content = self.get_document(d["filename"]).strip()
            if not content:
                continue
            if total_chars + len(content) > max_chars:
                content = content[:max_chars - total_chars] + "... (conteúdo resumido)"
            sections.append(f"--- Documento: {d['filename']} ---\n{content}\n")
            total_chars += len(content)
            if total_chars >= max_chars:
                break
        return "\n".join(sections)
