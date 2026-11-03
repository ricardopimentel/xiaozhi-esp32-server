import os
try:
    os.add_dll_directory(os.getcwd())
except Exception:
    pass
import json
import yaml
import time
import queue
import asyncio
from aiohttp import web
from config.logger import setup_logging
from config.config_loader import get_project_dir, read_config
from core.utils.util import get_local_ip
from core.console.memory_service import MemoryService
from core.console.knowledge_service import KnowledgeService
from core.console.speaker_service import get_speaker_service
from core.console.chat_service import get_chat_service
from core.console.proactive_service import get_proactive_service
from core.console.user_service import UserService

TAG = "ConsoleAPI"

class DummyWebSocket:
    """Mock de WebSocket para conexões virtuais (console web sem robô físico conectado)."""
    def __init__(self):
        self.closed = False
        self.remote_address = ("127.0.0.1", 0)

    async def send(self, *args, **kwargs):
        pass

    async def close(self, *args, **kwargs):
        self.closed = True

    async def ping(self, *args, **kwargs):
        pass

    async def pong(self, *args, **kwargs):
        pass

    def __aiter__(self):
        return self

    async def __anext__(self):
        raise StopAsyncIteration


class DummyTTS:
    """Mock de TTS para conexões virtuais do console web (evita chamadas desnecessárias de áudio e erros 429)."""
    def __init__(self):
        self.tts_text_queue = queue.Queue()
        self.tts_audio_queue = queue.Queue()
        self.tts_audio_first_sentence = False
        self._sentence_text_map = {}

    async def open_audio_channels(self, conn):
        self.conn = conn

    def store_tts_text(self, sentence_id, text):
        self._sentence_text_map[sentence_id] = text

    def get_tts_text(self, sentence_id):
        return self._sentence_text_map.get(sentence_id)

    def clear_tts_text(self, sentence_id):
        self._sentence_text_map.pop(sentence_id, None)

    def tts_one_sentence(self, *args, **kwargs):
        pass

    async def close(self):
        pass


class ConsoleHandler:
    def __init__(self, config: dict, ws_server=None):
        self.config = config
        self.ws_server = ws_server
        self._virtual_conn = None
        self.logger = setup_logging()
        self.project_dir = get_project_dir()
        self.data_dir = os.path.join(self.project_dir, "data")
        self.static_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
        
        self.memory_service = MemoryService(self.data_dir)
        self.knowledge_service = KnowledgeService(self.data_dir)
        self.speaker_service = get_speaker_service(self.data_dir)
        self.chat_service = get_chat_service(self.data_dir)
        self.proactive_service = get_proactive_service(self.data_dir, console_handler=self)
        self.user_service = UserService.get_instance(self.data_dir)

    def register_routes(self, app: web.Application):
        # Rotas da UI do Console
        app.router.add_get("/console", self.handle_console_index)
        app.router.add_get("/console/", self.handle_console_index)
        app.router.add_static("/console/static/", self.static_dir, name="console_static")

        # Rotas da API REST
        app.router.add_get("/api/console/status", self.handle_get_status)
        app.router.add_get("/api/console/config", self.handle_get_config)
        app.router.add_post("/api/console/config", self.handle_post_config)
        
        app.router.add_get("/api/console/prompt", self.handle_get_prompt)
        app.router.add_post("/api/console/prompt", self.handle_post_prompt)
        
        app.router.add_get("/api/console/memories", self.handle_get_memories)
        app.router.add_post("/api/console/memories", self.handle_post_memories)
        app.router.add_delete("/api/console/memories/{id}", self.handle_delete_memory)
        
        app.router.add_get("/api/console/knowledge", self.handle_get_knowledge)
        app.router.add_get("/api/console/knowledge/{filename}", self.handle_get_knowledge_doc)
        app.router.add_post("/api/console/knowledge", self.handle_post_knowledge)
        app.router.add_delete("/api/console/knowledge/{filename}", self.handle_delete_knowledge)
        
        app.router.add_post("/api/console/test/llm", self.handle_test_llm)
        app.router.add_post("/api/console/test/tts", self.handle_test_tts)

        # Rotas de Locutores & Gravações
        app.router.add_get("/api/console/recordings", self.handle_get_recordings)
        app.router.add_get("/api/console/recordings/{id}/audio", self.handle_get_recording_audio)
        app.router.add_get("/api/console/speakers", self.handle_get_speakers)
        app.router.add_post("/api/console/speakers", self.handle_post_speaker)
        app.router.add_put("/api/console/speakers/{id}", self.handle_update_speaker)
        app.router.add_post("/api/console/speakers/{id}", self.handle_update_speaker)
        app.router.add_delete("/api/console/speakers/{id}", self.handle_delete_speaker)

        # Rotas de Conversas Estilo WhatsApp
        app.router.add_get("/api/console/chats", self.handle_get_chats)
        app.router.add_get("/api/console/chats/{speaker}", self.handle_get_speaker_messages)
        app.router.add_delete("/api/console/chats/{speaker}", self.handle_delete_speaker_messages)
        app.router.add_post("/api/console/chats/{speaker}/rename", self.handle_rename_speaker_chat)
        app.router.add_post("/api/console/chats/{speaker}/send", self.handle_send_speaker_message)

        # Rotas de Proatividade & Vida Própria (Fase 1)
        app.router.add_get("/api/console/proactive", self.handle_get_proactive)
        app.router.add_post("/api/console/proactive", self.handle_post_proactive)
        app.router.add_post("/api/console/proactive/trigger", self.handle_trigger_proactive)

        # Rotas de Gerenciamento de Usuários do App
        app.router.add_get("/api/console/users", self.handle_get_users)
        app.router.add_post("/api/console/users", self.handle_create_user)
        app.router.add_put("/api/console/users/{id}", self.handle_update_user)
        app.router.add_post("/api/console/users/{id}", self.handle_update_user)
        app.router.add_delete("/api/console/users/{id}", self.handle_delete_user)

        # CORS Options genérico
        app.router.add_route("OPTIONS", "/api/console/{tail:.*}", self.handle_options)

    async def handle_get_users(self, request: web.Request) -> web.Response:
        from core.companion.companion_service import get_companion_service
        comp_svc = get_companion_service(self.data_dir, console_handler=self)
        users = self.user_service.list_users()
        for u in users:
            prof = comp_svc.get_profile(user_id=u["id"])
            u["botcoins"] = int(prof.get("botcoins", 0))
            u["bond_points"] = int(prof.get("bond_points", 40))
            u["unlocked_items_count"] = len(prof.get("owned_accessories", []))
            u["achievements_count"] = len(prof.get("unlocked_achievements", {}))
        return web.json_response({"success": True, "users": users}, headers={"Access-Control-Allow-Origin": "*"})

    async def handle_create_user(self, request: web.Request) -> web.Response:
        try:
            data = await request.json()
            user = self.user_service.create_user(
                username=data.get("username", ""),
                name=data.get("name", ""),
                password=data.get("password", ""),
                role=data.get("role", "user"),
                speaker_id=data.get("speaker_id"),
                speaker_name=data.get("speaker_name")
            )
            return web.json_response({"success": True, "user": user}, headers={"Access-Control-Allow-Origin": "*"})
        except ValueError as ve:
            return web.json_response({"success": False, "error": str(ve)}, status=400, headers={"Access-Control-Allow-Origin": "*"})
        except Exception as e:
            return web.json_response({"success": False, "error": f"Erro interno: {e}"}, status=500, headers={"Access-Control-Allow-Origin": "*"})

    async def handle_update_user(self, request: web.Request) -> web.Response:
        user_id = request.match_info.get("id")
        try:
            data = await request.json()
            user = self.user_service.update_user(
                user_id=user_id,
                name=data.get("name"),
                role=data.get("role"),
                password=data.get("password"),
                active=data.get("active"),
                speaker_id=data.get("speaker_id"),
                speaker_name=data.get("speaker_name")
            )
            return web.json_response({"success": True, "user": user}, headers={"Access-Control-Allow-Origin": "*"})
        except ValueError as ve:
            return web.json_response({"success": False, "error": str(ve)}, status=400, headers={"Access-Control-Allow-Origin": "*"})
        except Exception as e:
            return web.json_response({"success": False, "error": f"Erro interno: {e}"}, status=500, headers={"Access-Control-Allow-Origin": "*"})

    async def handle_delete_user(self, request: web.Request) -> web.Response:
        user_id = request.match_info.get("id")
        try:
            self.user_service.delete_user(user_id)
            return web.json_response({"success": True, "message": "Usuário excluído com sucesso."}, headers={"Access-Control-Allow-Origin": "*"})
        except ValueError as ve:
            return web.json_response({"success": False, "error": str(ve)}, status=400, headers={"Access-Control-Allow-Origin": "*"})
        except Exception as e:
            return web.json_response({"success": False, "error": f"Erro interno: {e}"}, status=500, headers={"Access-Control-Allow-Origin": "*"})

    async def handle_options(self, request: web.Request) -> web.Response:
        return web.Response(
            status=204,
            headers={
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Methods": "GET, POST, PUT, DELETE, OPTIONS",
                "Access-Control-Allow-Headers": "Content-Type, Authorization",
            }
        )

    async def handle_console_index(self, request: web.Request) -> web.Response:
        index_file = os.path.join(self.static_dir, "index.html")
        if not os.path.exists(index_file):
            return web.Response(text="Console HTML nao encontrado em static/index.html", status=404)
        with open(index_file, "r", encoding="utf-8") as f:
            return web.Response(
                text=f.read(),
                content_type="text/html",
                headers={
                    "Cache-Control": "no-cache, no-store, must-revalidate, max-age=0",
                    "Pragma": "no-cache",
                    "Expires": "0"
                }
            )

    async def handle_get_status(self, request: web.Request) -> web.Response:
        server_conf = self.config.get("server", {})
        sel_mod = self.config.get("selected_module", {})
        data = {
            "ip": get_local_ip(),
            "http_port": server_conf.get("http_port", 8003),
            "websocket_port": server_conf.get("port", 8000),
            "timezone_offset": server_conf.get("timezone_offset", -3),
            "llm_active": sel_mod.get("LLM", "GeminiLLM"),
            "tts_active": sel_mod.get("TTS", "EdgeTTS"),
            "asr_active": sel_mod.get("ASR", "GroqASR"),
            "status": "online",
            "server_time": time.strftime("%Y-%m-%d %H:%M:%S")
        }
        return web.json_response(data, headers={"Access-Control-Allow-Origin": "*"})

    async def handle_get_config(self, request: web.Request) -> web.Response:
        cfg_path = os.path.join(self.data_dir, ".config.yaml")
        if not os.path.exists(cfg_path):
            cfg_path = os.path.join(self.project_dir, "config.yaml")
        
        cfg = read_config(cfg_path) or {}
        
        # Filtra e organiza para a UI
        payload = {
            "selected_module": cfg.get("selected_module", {}),
            "server": cfg.get("server", {}),
            "LLM": cfg.get("LLM", {}),
            "TTS": cfg.get("TTS", {}),
            "prompt": cfg.get("prompt", ""),
            "prompt_template": cfg.get("prompt_template", "agent-base-prompt.txt")
        }
        return web.json_response(payload, headers={"Access-Control-Allow-Origin": "*"})

    async def handle_post_config(self, request: web.Request) -> web.Response:
        try:
            req_data = await request.json()
        except Exception:
            return web.json_response({"success": False, "error": "JSON inválido"}, status=400)

        cfg_path = os.path.join(self.data_dir, ".config.yaml")
        current_cfg = read_config(cfg_path) or {}

        # Atualiza seções fornecidas
        if "selected_module" in req_data:
            current_cfg.setdefault("selected_module", {}).update(req_data["selected_module"])
        if "server" in req_data:
            current_cfg.setdefault("server", {}).update(req_data["server"])
        if "LLM" in req_data:
            for k, v in req_data["LLM"].items():
                current_cfg.setdefault("LLM", {}).setdefault(k, {}).update(v)
        if "TTS" in req_data:
            for k, v in req_data["TTS"].items():
                current_cfg.setdefault("TTS", {}).setdefault(k, {}).update(v)
        if "prompt" in req_data:
            current_cfg["prompt"] = req_data["prompt"]

        # Grava de volta em data/.config.yaml
        try:
            with open(cfg_path, "w", encoding="utf-8") as f:
                yaml.dump(current_cfg, f, allow_unicode=True, sort_keys=False)
        except Exception as e:
            return web.json_response({"success": False, "error": f"Erro ao gravar arquivo: {e}"}, status=500)

        # Atualiza a memória de configuração e limpa caches
        self.config.update(current_cfg)
        try:
            from core.utils.cache.manager import cache_manager
            cache_manager.clear()
        except Exception:
            pass

        return web.json_response({
            "success": True,
            "message": "Configurações salvas e aplicadas com sucesso!"
        }, headers={"Access-Control-Allow-Origin": "*"})

    async def handle_get_prompt(self, request: web.Request) -> web.Response:
        tmpl_file = os.path.join(self.project_dir, "agent-base-prompt.txt")
        content = ""
        if os.path.exists(tmpl_file):
            with open(tmpl_file, "r", encoding="utf-8") as f:
                content = f.read()
        return web.json_response({
            "agent_base_prompt": content,
            "system_prompt": self.config.get("prompt", "")
        }, headers={"Access-Control-Allow-Origin": "*"})

    async def handle_post_prompt(self, request: web.Request) -> web.Response:
        try:
            req_data = await request.json()
        except Exception:
            return web.json_response({"success": False, "error": "JSON inválido"}, status=400)

        tmpl_file = os.path.join(self.project_dir, "agent-base-prompt.txt")
        if "agent_base_prompt" in req_data:
            with open(tmpl_file, "w", encoding="utf-8") as f:
                f.write(req_data["agent_base_prompt"])

        if "system_prompt" in req_data:
            self.config["prompt"] = req_data["system_prompt"]
            cfg_path = os.path.join(self.data_dir, ".config.yaml")
            if os.path.exists(cfg_path):
                cfg = read_config(cfg_path) or {}
                cfg["prompt"] = req_data["system_prompt"]
                with open(cfg_path, "w", encoding="utf-8") as f:
                    yaml.dump(cfg, f, allow_unicode=True, sort_keys=False)

        try:
            from core.utils.cache.manager import cache_manager
            cache_manager.clear()
        except Exception:
            pass

        return web.json_response({
            "success": True,
            "message": "Instruções do robô atualizadas com sucesso!"
        }, headers={"Access-Control-Allow-Origin": "*"})

    # --- MEMÓRIAS ---
    async def handle_get_memories(self, request: web.Request) -> web.Response:
        return web.json_response(self.memory_service.get_all(), headers={"Access-Control-Allow-Origin": "*"})

    async def handle_post_memories(self, request: web.Request) -> web.Response:
        try:
            data = await request.json()
            topic = data.get("topic", "Geral")
            content = data.get("content", "")
            mem_id = data.get("id")
            if not content.strip():
                return web.json_response({"success": False, "error": "Conteúdo obrigatório"}, status=400)
            saved = self.memory_service.add_or_update(topic, content, mem_id)
            return web.json_response({"success": True, "memory": saved}, headers={"Access-Control-Allow-Origin": "*"})
        except Exception as e:
            return web.json_response({"success": False, "error": str(e)}, status=500)

    async def handle_delete_memory(self, request: web.Request) -> web.Response:
        mem_id = request.match_info.get("id", "")
        success = self.memory_service.delete(mem_id)
        return web.json_response({"success": success}, headers={"Access-Control-Allow-Origin": "*"})

    # --- BASE DE CONHECIMENTO ---
    async def handle_get_knowledge(self, request: web.Request) -> web.Response:
        docs = self.knowledge_service.list_documents()
        return web.json_response({"documents": docs}, headers={"Access-Control-Allow-Origin": "*"})

    async def handle_get_knowledge_doc(self, request: web.Request) -> web.Response:
        filename = request.match_info.get("filename", "")
        content = self.knowledge_service.get_document(filename)
        return web.json_response({"filename": filename, "content": content}, headers={"Access-Control-Allow-Origin": "*"})

    async def handle_post_knowledge(self, request: web.Request) -> web.Response:
        try:
            data = await request.json()
            filename = data.get("filename", "documento.txt")
            content = data.get("content", "")
            success = self.knowledge_service.save_document(filename, content)
            return web.json_response({"success": success}, headers={"Access-Control-Allow-Origin": "*"})
        except Exception as e:
            return web.json_response({"success": False, "error": str(e)}, status=500)

    async def handle_delete_knowledge(self, request: web.Request) -> web.Response:
        filename = request.match_info.get("filename", "")
        success = self.knowledge_service.delete_document(filename)
        return web.json_response({"success": success}, headers={"Access-Control-Allow-Origin": "*"})

    # --- TESTES ---
    async def handle_test_llm(self, request: web.Request) -> web.Response:
        try:
            data = await request.json()
            prompt = data.get("prompt", "Diga olá de forma carinhosa em uma frase!")
            provider = data.get("provider") or self.config.get("selected_module", {}).get("LLM", "GeminiLLM")
            
            # Obtém configuração base ou mescla com parâmetros passados na requisição
            llm_config = dict(self.config.get("LLM", {}).get(provider, {}))
            if data.get("model"):
                llm_config["model_name"] = data.get("model")
            if data.get("base_url"):
                llm_config["base_url"] = data.get("base_url")
                llm_config["url"] = data.get("base_url")
            if "api_key" in data and data.get("api_key") is not None:
                llm_config["api_key"] = data.get("api_key")

            api_key = str(llm_config.get("api_key", "")).strip()
            
            # Validação amigável da Chave de API
            is_local = (
                any(loc in str(llm_config.get("base_url", "")).lower() for loc in ["localhost", "127.0.0.1", "192.168."])
                or "ollama" in provider.lower()
                or "lmstudio" in provider.lower()
            )
            
            if not is_local:
                if not api_key or any(ord(c) > 127 for c in api_key) or "你" in api_key:
                    provider_help = {
                        "AliLLM": "O modelo Xiaozhi Lite (Qwen / Alibaba DashScope) necessita de uma Chave de API válida (formato sk-...). Obtenha gratuitamente em https://dashscope.console.aliyun.com e insira no campo 'Chave de API'.",
                        "ChatGLMLLM": "O modelo ChatGLM necessita de uma Chave de API da Zhipu AI (https://open.bigmodel.cn).",
                        "DeepSeekLLM": "O modelo DeepSeek necessita de uma Chave de API da DeepSeek (https://platform.deepseek.com).",
                        "OpenaiLLM": "O modelo OpenAI necessita de uma Chave de API da OpenAI (formato sk-...).",
                        "GeminiLLM": "O modelo Google Gemini necessita de uma Chave de API do Google AI Studio (https://aistudio.google.com).",
                        "DoubaoLLM": "O modelo Doubao necessita de uma Chave de API da ByteDance/Volcano Engine."
                    }
                    help_msg = provider_help.get(provider, f"O provedor {provider} necessita de uma Chave de API válida.")
                    return web.json_response({
                        "success": False,
                        "error": f"Chave de API ausente ou inválida. {help_msg}"
                    }, status=400)

            # Import dinâmico do provedor
            resp_text = ""
            if "Gemini" in provider:
                from core.providers.llm.gemini.gemini import LLMProvider
                llm = LLMProvider(llm_config)
                resp_text = await asyncio.to_thread(llm.response_no_stream, "Você é um assistente conciso.", prompt)
            else:
                from core.providers.llm.openai.openai import LLMProvider
                llm = LLMProvider(llm_config)
                resp_text = await asyncio.to_thread(llm.response_no_stream, "Você é um assistente conciso.", prompt)
            
            return web.json_response({"success": True, "response": resp_text}, headers={"Access-Control-Allow-Origin": "*"})
        except Exception as e:
            err_str = str(e)
            if "ascii" in err_str.lower() and "ordinal" in err_str.lower():
                err_str = "A Chave de API contém caracteres inválidos. Insira uma chave de API válida no campo antes de testar."
            elif "401" in err_str or "unauthorized" in err_str.lower() or "invalid_api_key" in err_str.lower():
                err_str = "Chave de API rejeitada pelo provedor (Erro 401 - Não Autorizado). Verifique se a sua chave de API está correta e com cota ativa."
            return web.json_response({"success": False, "error": err_str}, status=500)

    async def handle_test_tts(self, request: web.Request) -> web.Response:
        try:
            # Obtém a voz salva nas configurações do servidor
            selected_tts = self.config.get("selected_module", {}).get("TTS", "EdgeTTS")
            cfg_voice = self.config.get("TTS", {}).get(selected_tts, {}).get("voice") or "pt-BR-AntonioNeural"

            data = await request.json()
            text = data.get("text", "Olá Ricardo, o servidor do robô está funcionando perfeitamente!")
            voice = (data.get("voice") or "").strip()
            if not voice or voice.lower() in ["default", "auto"]:
                voice = cfg_voice
            rate = data.get("rate", "+0%")
            pitch = data.get("pitch", "+0Hz")
            provider = data.get("provider") or selected_tts

            # 1. Provedor Piper TTS (Offline e Local)
            if provider == "PiperTTS" or voice in ["piper-faber", "piper-cadu", "piper-edresson", "piper-jeff", "faber", "cadu", "edresson", "jeff"]:
                from core.providers.tts.piper import TTSProvider as PiperTTS
                clean_voice = voice.replace("piper-", "")
                p_inst = PiperTTS({"voice": clean_voice, "output_dir": "tmp/"}, delete_audio_file=True)
                audio_bytes = await p_inst.text_to_speak(text, None)
                return web.Response(
                    body=audio_bytes,
                    content_type="audio/wav",
                    headers={
                        "Access-Control-Allow-Origin": "*",
                        "Content-Disposition": 'inline; filename="test.wav"'
                    }
                )

            # 2. Provedor AzureTTS Oficial (com chave de API)
            if provider == "AzureTTS":
                from core.providers.tts.azure import TTSProvider as AzureTTS
                az_cfg = self.config.get("TTS", {}).get("AzureTTS", {})
                p_inst = AzureTTS({
                    "api_key": az_cfg.get("api_key", ""),
                    "region": az_cfg.get("region", "eastus"),
                    "voice": voice,
                    "rate": rate.replace("%", ""),
                    "pitch": pitch.replace("Hz", "")
                }, delete_audio_file=True)
                audio_bytes = await p_inst.text_to_speak(text, None)
                return web.Response(
                    body=audio_bytes,
                    content_type="audio/mpeg",
                    headers={
                        "Access-Control-Allow-Origin": "*",
                        "Content-Disposition": 'inline; filename="test.mp3"'
                    }
                )

            # 3. Vozes da OpenAI
            if voice in ["alloy", "echo", "fable", "onyx", "nova", "shimmer"]:
                openai_key = (
                    self.config.get("TTS", {}).get("OpenAITTS", {}).get("api_key")
                    or self.config.get("LLM", {}).get("OpenaiLLM", {}).get("api_key")
                )
                if openai_key and "你的" not in openai_key and not any(ord(c) > 127 for c in openai_key):
                    import httpx
                    async with httpx.AsyncClient(timeout=12.0) as client:
                        resp = await client.post(
                            "https://api.openai.com/v1/audio/speech",
                            headers={"Authorization": f"Bearer {openai_key}", "Content-Type": "application/json"},
                            json={"model": "tts-1", "input": text, "voice": voice}
                        )
                        if resp.status_code == 200:
                            return web.Response(
                                body=resp.content,
                                content_type="audio/mpeg",
                                headers={
                                    "Access-Control-Allow-Origin": "*",
                                    "Content-Disposition": 'inline; filename="test.mp3"'
                                }
                            )

            # 4. Provedor EdgeTTS (Microsoft Gratuito) + Presets de Timbre Neural
            # Mapeamento de presets de timbre sobre pt-BR-AntonioNeural
            edge_voice = voice
            if voice == "antonio-jovem":
                edge_voice = "pt-BR-AntonioNeural"
                pitch = "+18Hz"
                rate = "+10%"
            elif voice == "antonio-grave":
                edge_voice = "pt-BR-AntonioNeural"
                pitch = "-16Hz"
                rate = "-4%"
            elif voice == "antonio-sarcastico":
                edge_voice = "pt-BR-AntonioNeural"
                pitch = "+8Hz"
                rate = "+15%"

            # Mapeamento inteligente: vozes legadas/chinesas são convertidas para a voz configurada do servidor
            v_low = edge_voice.lower()
            if any(k in v_low for k in ["zh_", "shaonianzixin", "yunxi", "xiaozhi", "wanwan", "xiaohe", "xiaoxiao", "zh-cn"]):
                edge_voice = cfg_voice

            import edge_tts
            kwargs = {}
            if rate and rate != "+0%":
                kwargs["rate"] = rate
            if pitch and pitch != "+0Hz":
                kwargs["pitch"] = pitch
            communicate = edge_tts.Communicate(text, edge_voice, **kwargs)
            
            audio_bytes = bytearray()
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    audio_bytes.extend(chunk["data"])

            return web.Response(
                body=bytes(audio_bytes),
                content_type="audio/mpeg",
                headers={
                    "Access-Control-Allow-Origin": "*",
                    "Content-Disposition": 'inline; filename="test.mp3"'
                }
            )
        except Exception as e:
            return web.json_response({"success": False, "error": str(e)}, status=500)

    # Handlers para Gravações & Reconhecimento de Voz
    async def handle_get_recordings(self, request: web.Request) -> web.Response:
        limit = int(request.query.get("limit", 50))
        recs = self.speaker_service.get_recordings(limit=limit)
        return web.json_response(recs, headers={"Access-Control-Allow-Origin": "*"})

    async def handle_get_recording_audio(self, request: web.Request) -> web.Response:
        rec_id = request.match_info["id"]
        file_path = self.speaker_service.get_recording_audio_path(rec_id)
        if not file_path or not os.path.exists(file_path):
            return web.Response(text="Áudio não encontrado", status=404)
        
        with open(file_path, "rb") as f:
            audio_bytes = f.read()

        return web.Response(
            body=audio_bytes,
            content_type="audio/wav",
            headers={
                "Access-Control-Allow-Origin": "*",
                "Content-Disposition": f'inline; filename="{rec_id}.wav"'
            }
        )

    async def handle_get_speakers(self, request: web.Request) -> web.Response:
        spks = self.speaker_service.get_speakers()
        return web.json_response(spks, headers={"Access-Control-Allow-Origin": "*"})

    async def handle_post_speaker(self, request: web.Request) -> web.Response:
        try:
            req_data = await request.json()
        except Exception:
            return web.json_response({"success": False, "error": "JSON inválido"}, status=400)

        recording_id = req_data.get("recording_id")
        name = req_data.get("name")
        description = req_data.get("description", "")
        has_ha = req_data.get("has_ha_access", False)

        if not name:
            return web.json_response({"success": False, "error": "Nome do locutor é obrigatório"}, status=400)

        ok, msg = self.speaker_service.assign_recording_to_speaker(
            recording_id=recording_id,
            speaker_name=name,
            speaker_description=description,
            has_ha_access=has_ha
        )
        if not ok:
            return web.json_response({"success": False, "error": msg}, status=400)
        return web.json_response({"success": True, "message": msg}, headers={"Access-Control-Allow-Origin": "*"})

    async def handle_update_speaker(self, request: web.Request) -> web.Response:
        spk_id = request.match_info["id"]
        try:
            req_data = await request.json()
        except Exception:
            return web.json_response({"success": False, "error": "JSON inválido"}, status=400)

        name = req_data.get("name")
        description = req_data.get("description")
        has_ha = req_data.get("has_ha_access")

        ok, msg = self.speaker_service.update_speaker(
            speaker_id=spk_id,
            name=name,
            description=description,
            has_ha_access=has_ha
        )
        if not ok:
            return web.json_response({"success": False, "error": msg}, status=400)
        return web.json_response({"success": True, "message": msg}, headers={"Access-Control-Allow-Origin": "*"})

    async def handle_delete_speaker(self, request: web.Request) -> web.Response:
        spk_id = request.match_info["id"]
        ok = self.speaker_service.delete_speaker(spk_id)
        return web.json_response({"success": ok}, headers={"Access-Control-Allow-Origin": "*"})

    # Handlers para Conversas Estilo WhatsApp
    async def handle_get_chats(self, request: web.Request) -> web.Response:
        contacts = self.chat_service.get_contacts()
        return web.json_response(contacts, headers={"Access-Control-Allow-Origin": "*"})

    async def handle_get_speaker_messages(self, request: web.Request) -> web.Response:
        speaker = request.match_info["speaker"]
        msgs = self.chat_service.get_messages_by_speaker(speaker)
        return web.json_response(msgs, headers={"Access-Control-Allow-Origin": "*"})

    async def handle_delete_speaker_messages(self, request: web.Request) -> web.Response:
        speaker = request.match_info["speaker"]
        ok = self.chat_service.clear_speaker_chat(speaker)
        return web.json_response({"success": ok}, headers={"Access-Control-Allow-Origin": "*"})

    async def handle_rename_speaker_chat(self, request: web.Request) -> web.Response:
        old_speaker = request.match_info["speaker"]
        try:
            req_data = await request.json()
            new_name = req_data.get("new_name", "")
            if not new_name:
                return web.json_response({"success": False, "error": "Novo nome é obrigatório"}, status=400)
            count = self.chat_service.rename_speaker_chat(old_speaker, new_name)
            return web.json_response({"success": True, "updated": count}, headers={"Access-Control-Allow-Origin": "*"})
        except Exception as e:
            return web.json_response({"success": False, "error": str(e)}, status=500)

    def _get_or_create_virtual_conn(self):
        """Cria ou reutiliza uma conexão virtual com LLM, ferramentas e memórias para o console web."""
        if self._virtual_conn is not None:
            return self._virtual_conn

        from core.utils.modules_initialize import initialize_modules
        from core.connection import ConnectionHandler

        cfg_path = os.path.join(self.data_dir, ".config.yaml")
        if not os.path.exists(cfg_path):
            cfg_path = os.path.join(self.project_dir, "config.yaml")
        full_cfg = read_config(cfg_path) or self.config

        modules = initialize_modules(
            self.logger,
            full_cfg,
            False,  # vad
            False,  # asr
            True,   # llm
            False,  # tts (usamos DummyTTS para evitar latência e cota de áudio no console web)
            True,   # memory
            True,   # intent
        )

        conn = ConnectionHandler(
            config=full_cfg,
            _vad=None,
            _asr=None,
            _llm=modules.get("llm"),
            _memory=modules.get("memory"),
            _intent=modules.get("intent"),
            server=self.ws_server
        )
        conn.websocket = DummyWebSocket()
        conn.tts = DummyTTS()
        try:
            conn.loop = asyncio.get_running_loop()
        except Exception:
            conn.loop = asyncio.get_event_loop()
        conn._initialize_components()
        conn.websocket = DummyWebSocket()
        conn.tts = DummyTTS()
        self._virtual_conn = conn
        return conn

    async def handle_send_speaker_message(self, request: web.Request) -> web.Response:
        """Processa mensagens de texto enviadas pelo console web, respondendo com o mesmo LLM e ferramentas."""
        speaker = request.match_info["speaker"]
        try:
            req_data = await request.json()
            text = (req_data.get("text") or "").strip()
            if not text:
                return web.json_response({"success": False, "error": "Texto da mensagem não pode ser vazio"}, status=400)

            # Normaliza o speaker
            spk_clean = (speaker or "Ricardo").strip()
            if spk_clean.lower() in ["desconhecido", "none", "null", ""]:
                spk_clean = "Ricardo"

            # 1. Verifica se há robô físico conectado via WebSocket
            def _is_ws_open(ws):
                if ws is None:
                    return False
                state = getattr(ws, "state", None)
                if state is not None:
                    return getattr(state, "name", str(state)) == "OPEN"
                return not getattr(ws, "closed", True)

            active_conn = None
            if self.ws_server and getattr(self.ws_server, "active_connections", None):
                conns = [c for c in self.ws_server.active_connections.values() if _is_ws_open(getattr(c, "websocket", None))]
                if conns:
                    active_conn = conns[0]

            conn_to_use = active_conn if active_conn is not None else self._get_or_create_virtual_conn()

            # Prepara a conexão com os dados do usuário
            conn_to_use.server_standby = False
            conn_to_use.last_activity_time = time.time() * 1000
            conn_to_use.client_abort = False
            conn_to_use.current_speaker = spk_clean
            conn_to_use.last_user_query = text
            conn_to_use.last_recording_id = None

            # Salva o número de mensagens antes do chat para nunca puxar respostas de turnos antigos
            msgs_before = len(self.chat_service.get_messages_by_speaker(spk_clean))
            diag_before = len(conn_to_use.dialogue.get_llm_dialogue()) if hasattr(conn_to_use, "dialogue") else 0

            # Executa o chat (com chamada de ferramentas, memórias e TTS)
            await asyncio.to_thread(conn_to_use.chat, text)

            # Obtém a resposta gravada no chat_service APENAS se for nova (deste turno)
            msgs = self.chat_service.get_messages_by_speaker(spk_clean)
            robot_response = ""
            if len(msgs) > msgs_before:
                for m in reversed(msgs[msgs_before:]):
                    if m.get("sender") == "robot" and m.get("text"):
                        robot_response = m.get("text")
                        break

            if not robot_response and hasattr(conn_to_use, "dialogue"):
                curr_diag = conn_to_use.dialogue.get_llm_dialogue()
                if len(curr_diag) > diag_before:
                    for m in reversed(curr_diag[diag_before:]):
                        if m.get("role") == "assistant" and m.get("content"):
                            robot_response = m.get("content")
                            break

            if not robot_response:
                robot_response = "Ação concluída com sucesso!"

            return web.json_response({
                "success": True,
                "speaker": spk_clean,
                "user_message": text,
                "response": robot_response,
                "played_on_physical_device": active_conn is not None
            }, headers={"Access-Control-Allow-Origin": "*"})

        except Exception as e:
            self.logger.bind(tag=TAG).error(f"Erro ao processar mensagem enviada pelo console: {e}")
            return web.json_response({"success": False, "error": str(e)}, status=500)

    # --- PROATIVIDADE & VIDA PRÓPRIA (FASE 1) ---
    async def handle_get_proactive(self, request: web.Request) -> web.Response:
        try:
            active_conn = self.proactive_service.get_active_robot_connection()
            if active_conn is not None and request.query.get("poll") == "1":
                await self.proactive_service.poll_robot_mcp_status(active_conn)
            else:
                self.proactive_service.robot_state["connected"] = active_conn is not None

            cfg = self.proactive_service.get_config()
            idle_seconds = int(max(0, time.time() - self.proactive_service.last_interaction_time))
            quiet_now = self.proactive_service.is_quiet_hours(cfg)
            return web.json_response({
                "success": True,
                "config": cfg,
                "robot_state": self.proactive_service.robot_state,
                "is_robot_connected": active_conn is not None,
                "is_quiet_hours": quiet_now,
                "is_quiet_hours_now": quiet_now,
                "idle_seconds": idle_seconds,
                "recent_events": self.proactive_service.get_recent_events(limit=15),
            }, headers={"Access-Control-Allow-Origin": "*"})
        except Exception as e:
            return web.json_response({"success": False, "error": str(e)}, status=500)

    async def handle_post_proactive(self, request: web.Request) -> web.Response:
        try:
            data = await request.json()
            saved = self.proactive_service.save_config(data)
            return web.json_response({
                "success": True,
                "config": saved,
                "message": "Configurações de Vida Própria e Proatividade salvas com sucesso!"
            }, headers={"Access-Control-Allow-Origin": "*"})
        except Exception as e:
            return web.json_response({"success": False, "error": str(e)}, status=500)

    async def handle_trigger_proactive(self, request: web.Request) -> web.Response:
        try:
            data = await request.json()
            event_type = data.get("event_type", "spontaneous_chat")
            custom_detail = data.get("custom_detail", "")
            res = await self.proactive_service.trigger_proactive_event(
                event_type=event_type,
                custom_detail=custom_detail,
                force=True,
            )
            return web.json_response(res, headers={"Access-Control-Allow-Origin": "*"})
        except Exception as e:
            return web.json_response({"success": False, "error": str(e)}, status=500)



