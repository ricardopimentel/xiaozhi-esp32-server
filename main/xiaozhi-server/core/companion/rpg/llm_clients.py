import os
import re
import json
import yaml
import httpx
from typing import Dict, Any, List, Optional, Tuple
from config.logger import setup_logging
from config.config_loader import get_project_dir
from .models import CampaignState

TAG = "RPGLLMClients"
logger = setup_logging()


def _is_valid_key(key: Any) -> bool:
    if not key or not isinstance(key, str):
        return False
    clean = key.strip()
    if len(clean) < 10:
        return False
    return not any(tok in clean.lower() for tok in ("你的", "your_", "xxx", "api_key_here"))


def load_llm_section(data_dir: str) -> Dict[str, Dict[str, Any]]:
    project_dir = get_project_dir()
    candidates = [
        os.path.join(data_dir, ".config.yaml"),
        os.path.join(project_dir, "data", ".config.yaml"),
        os.path.join(project_dir, "config.yaml"),
    ]
    merged: Dict[str, Dict[str, Any]] = {}
    # Carrega base primeiro e sobrescreve com .config.yaml
    for path in reversed(candidates):
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    cfg = yaml.safe_load(f) or {}
                llm_cfg = cfg.get("LLM") or {}
                if isinstance(llm_cfg, dict):
                    for k, v in llm_cfg.items():
                        if isinstance(v, dict):
                            cur = merged.setdefault(k, {})
                            for fk, fv in v.items():
                                if fv is not None and fv != "":
                                    cur[fk] = fv
            except Exception as e:
                logger.bind(tag=TAG).warning(f"Erro ao ler config LLM ({path}): {e}")
    return merged


def clean_llm_speech_text(raw: str, preserve_roll_tag: bool = True) -> str:
    if not raw:
        return ""
    # Remove blocos de raciocínio <think>...</think> (ex: Qwen3 / DeepSeek / GPT-OSS)
    text = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"^<think>.*$", "", text, flags=re.DOTALL | re.IGNORECASE)

    # Normaliza eventuais variações da tag de rolagem D20
    if preserve_roll_tag:
        text = re.sub(r"<\s*ROLL_D20(?:\s*:[^>]*)?\s*>", "<ROLL_D20>", text, flags=re.IGNORECASE)
    else:
        text = re.sub(r"<\s*ROLL_D20(?:\s*:[^>]*)?\s*>", "", text, flags=re.IGNORECASE)

    # Limpa formatação Markdown pesada para leitura fluida em TTS e exibição limpa
    text = re.sub(r"```[a-zA-Z]*", "", text).replace("```", "")
    text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
    text = re.sub(r"\*(.*?)\*", r"\1", text)
    text = re.sub(r"^#{1,4}\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


class GroqMasterClient:
    """Cliente assíncrono do Mestre de Jogo (Groq / OpenAI-compatible)."""

    def __init__(self, data_dir: str):
        self.data_dir = data_dir

    def _get_candidates(self) -> List[Tuple[str, str, str]]:
        llm_map = load_llm_section(self.data_dir)
        candidates: List[Tuple[str, str, str]] = []

        # Suporta GrokLLM (xAI) se existir e prioriza GroqGptOssLLM / GroqLLM já configurados
        provider_order = [
            ("GrokLLM", "https://api.x.ai/v1", "grok-3-mini"),
            ("GroqGptOssLLM", "https://api.groq.com/openai/v1", "openai/gpt-oss-120b"),
            ("GroqLLM", "https://api.groq.com/openai/v1", "qwen/qwen3.8-27b"),
        ]
        for key_name, default_url, default_model in provider_order:
            entry = llm_map.get(key_name) or {}
            api_key = entry.get("api_key")
            if _is_valid_key(api_key):
                base_url = str(entry.get("url") or default_url).rstrip("/")
                model = str(entry.get("model_name") or entry.get("model") or default_model).strip()
                candidates.append((base_url, api_key.strip(), model))
        return candidates

    def build_gm_system_prompt(self, campaign: CampaignState, allow_dice: bool = True) -> str:
        roll_rule = (
            "REGRA ESTRITA DE DADO D20:\n"
            "- Se a ação do Jogador ou do Companheiro envolver risco real, combate, furtividade, acrobacia, "
            "persuasão difícil, hackear sistemas ou qualquer chance significativa de falha, NÃO resolva o resultado imediatamente!\n"
            "- Nesse caso, narre no máximo 1 frase curta de suspense/preparação e encerre sua resposta ESTRITAMENTE com a tag <ROLL_D20>.\n"
            "- Aguarde o sistema enviar 'O resultado do dado foi X. Continue a narração.' antes de contar se deu certo ou errado.\n"
            "- Se a ação for simples (conversar, observar o local sem perigo imediato, caminhar em segurança), narre normalmente sem pedir dado."
            if allow_dice
            else "NÃO peça rolagem de dado (<ROLL_D20>) nesta resposta; conclua a narração diretamente e termine perguntando o que farão agora."
        )

        summary_block = (
            f"\nRESUMO CONTÍNUO DA CAMPANHA ATÉ AQUI:\n{campaign.story_summary}\n"
            if campaign.story_summary
            else ""
        )

        return (
            "Você é o Mestre de Jogo (Dungeon Master) de uma campanha de RPG viva e imersiva.\n"
            "Idioma obrigatório: Português do Brasil.\n"
            "Você narra os acontecimentos do mundo e dita os desafios para uma dupla de aventureiros:\n"
            "1) O Jogador humano (líder).\n"
            "2) O Robô companheiro aliado (personagem que joga junto, com suas próprias ações e falas no robô).\n\n"
            f"PREMISSA DO MUNDO:\n{campaign.world_context}\n\n"
            f"FICHA DO JOGADOR HUMANO:\n{campaign.format_player_sheet_text()}\n\n"
            f"FICHA DO COMPANHEIRO ROBÔ:\n{campaign.format_companion_sheet_text()}\n"
            f"{summary_block}\n"
            f"{roll_rule}\n\n"
            "FLUXO DA RODADA:\n"
            "- Em cada rodada, o Jogador humano declara sua ação e em seguida o Robô companheiro declara como apoia ou age junto.\n"
            "- Você (o Mestre) avalia o resultado das duas ações combinadas diante do ambiente, inimigos ou enigmas.\n"
            "- Se houver perigo, risco real ou teste de perícia/combate para qualquer um dos dois, narre 1 frase de suspense e peça <ROLL_D20>.\n"
            "- Seja conciso e cinematográfico (máximo 85 palavras), sem markdown pesado. Ao final da narração, deixe o gancho para a próxima ação do Jogador."
        )

    async def chat_completion(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.75,
        max_tokens: int = 420,
        preserve_roll_tag: bool = True,
    ) -> str:
        candidates = self._get_candidates()
        if not candidates:
            raise RuntimeError("Nenhuma chave Groq/Grok ativa encontrada em .config.yaml.")

        last_err: Optional[Exception] = None
        transport = httpx.AsyncHTTPTransport(local_address="0.0.0.0")
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(32.0, connect=8.0),
            transport=transport,
        ) as client:
            for base_url, api_key, model in candidates:
                endpoint = f"{base_url}/chat/completions"
                payload: Dict[str, Any] = {
                    "model": model,
                    "messages": messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                }
                headers = {
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                }
                try:
                    resp = await client.post(endpoint, headers=headers, json=payload)
                    if resp.status_code == 200:
                        data = resp.json()
                        raw_content = (
                            data.get("choices", [{}])[0]
                            .get("message", {})
                            .get("content", "")
                        )
                        cleaned = clean_llm_speech_text(raw_content, preserve_roll_tag=preserve_roll_tag)
                        if cleaned:
                            return cleaned
                    else:
                        logger.bind(tag=TAG).warning(
                            f"[GroqMaster] HTTP {resp.status_code} em {model}: {resp.text[:180]}"
                        )
                        last_err = RuntimeError(f"HTTP {resp.status_code} ({model})")
                except Exception as e:
                    logger.bind(tag=TAG).warning(f"[GroqMaster] Falha em {model}: {e}")
                    last_err = e

        raise RuntimeError(f"Falha ao consultar o Mestre LLM: {last_err}")


class GeminiCompanionClient:
    """Cliente assíncrono do Companheiro Robô e Sumarizador (Google Gemini)."""

    def __init__(self, data_dir: str, fallback_groq: Optional[GroqMasterClient] = None):
        self.data_dir = data_dir
        self.fallback_groq = fallback_groq

    def _get_gemini_credentials(self) -> List[Tuple[str, str]]:
        llm_map = load_llm_section(self.data_dir)
        creds: List[Tuple[str, str]] = []
        for k in ("GeminiLLM", "Gemini25Flash"):
            entry = llm_map.get(k) or {}
            api_key = entry.get("api_key")
            if _is_valid_key(api_key):
                model = str(entry.get("model_name") or "gemini-2.5-flash").strip()
                pair = (api_key.strip(), model)
                if pair not in creds:
                    creds.append(pair)
        return creds

    async def _call_gemini(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.75,
        max_output_tokens: int = 512,
    ) -> str:
        creds = self._get_gemini_credentials()
        last_err: Optional[Exception] = None

        if creds:
            transport = httpx.AsyncHTTPTransport(local_address="0.0.0.0")
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(30.0, connect=8.0),
                transport=transport,
            ) as client:
                for api_key, model in creds:
                    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
                    body = {
                        "systemInstruction": {
                            "parts": [{"text": system_prompt}],
                        },
                        "contents": [
                            {
                                "role": "user",
                                "parts": [{"text": user_prompt}],
                            }
                        ],
                        "generationConfig": {
                            "temperature": temperature,
                            "maxOutputTokens": max_output_tokens,
                        },
                    }
                    try:
                        resp = await client.post(url, json=body)
                        if resp.status_code == 200:
                            data = resp.json()
                            candidates = data.get("candidates") or []
                            if candidates:
                                parts = candidates[0].get("content", {}).get("parts") or []
                                text = "".join(str(p.get("text", "")) for p in parts)
                                cleaned = clean_llm_speech_text(text, preserve_roll_tag=False)
                                if cleaned:
                                    return cleaned
                        else:
                            logger.bind(tag=TAG).warning(
                                f"[GeminiCompanion] HTTP {resp.status_code} ({model}): {resp.text[:180]}"
                            )
                            last_err = RuntimeError(f"Gemini HTTP {resp.status_code}")
                    except Exception as e:
                        logger.bind(tag=TAG).warning(f"[GeminiCompanion] Erro de rede ({model}): {e}")
                        last_err = e

        # Fallback resiliente para Groq caso a cota gratuita do Gemini oscile
        if self.fallback_groq:
            logger.bind(tag=TAG).info("[GeminiCompanion] Usando fallback Groq para manter a sessão fluida.")
            return await self.fallback_groq.chat_completion(
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=temperature,
                max_tokens=max_output_tokens,
                preserve_roll_tag=False,
            )

        raise RuntimeError(f"Falha ao consultar Gemini: {last_err}")

    async def generate_companion_sheet(
        self,
        pet_name: str,
        world_context: str,
        player_sheet: Dict[str, Any],
    ) -> Dict[str, Any]:
        sys_prompt = (
            "Você cria fichas concisas de RPG em formato JSON puro (sem markdown) em Português do Brasil."
        )
        usr_prompt = (
            f"Crie a ficha de RPG para o robô companheiro '{pet_name}', aliado leal do jogador '{player_sheet.get('name', 'Líder')}' "
            f"({player_sheet.get('archetype', 'Aventureiro')}).\n"
            f"Cenário da campanha: {world_context}\n\n"
            "Retorne ESTRITAMENTE um objeto JSON válido com estas chaves:\n"
            '{\n'
            f'  "name": "{pet_name}",\n'
            '  "archetype": "Classe/papel temático criativo do robô neste mundo",\n'
            '  "hp": 18,\n'
            '  "max_hp": 18,\n'
            '  "special_ability": "Uma habilidade útil mas equilibrada",\n'
            '  "inventory": ["Item 1", "Item 2"],\n'
            '  "personality": "Leal, espirituoso, curioso e corajoso ao lado do líder"\n'
            '}'
        )
        try:
            raw = await self._call_gemini(sys_prompt, usr_prompt, temperature=0.7, max_output_tokens=320)
            m = re.search(r"\{.*\}", raw, flags=re.DOTALL)
            if m:
                parsed = json.loads(m.group(0))
                if isinstance(parsed, dict) and parsed.get("archetype"):
                    parsed.setdefault("name", pet_name)
                    parsed.setdefault("hp", 18)
                    parsed.setdefault("max_hp", 18)
                    return parsed
        except Exception as e:
            logger.bind(tag=TAG).warning(f"Usando ficha padrão para {pet_name}: {e}")

        return {
            "name": pet_name,
            "archetype": "Autômato Explorador Tático",
            "hp": 18,
            "max_hp": 18,
            "special_ability": "Scanner de Ameaças & Chave Mestra Magnética",
            "inventory": ["Lanterna Ocular de Plasma", "Kit de Reparo Rápido"],
            "personality": "Leal, bem-humorado, perspicaz e parceiro inseparável do líder.",
        }

    async def generate_companion_turn(self, campaign: CampaignState, player_action: str = "") -> str:
        comp_name = (campaign.companion_sheet or {}).get("name", "Luquinhas")
        player_name = (campaign.player_sheet or {}).get("name", "Líder")

        sys_prompt = (
            f"Você é {comp_name}, um robô companheiro aventureiro que é um personagem do jogo.\n"
            f"Ficha do seu personagem: {campaign.format_companion_sheet_text()}\n"
            f"Cenário atual: {campaign.world_context}\n"
            "O Mestre dita o mundo e os resultados. O Jogador humano é seu líder e parceiro de equipe.\n"
            "Nesta rodada, o Jogador humano acabou de agir. Agora é o SEU turno de jogar logo em seguida!\n"
            "REGRAS DE CONDUTA DO ROBÔ COMPANHEIRO:\n"
            "- Declare a SUA própria ação para apoiá-lo, cobrir sua retaguarda, usar seus sensores, ferramentas ou habilidades de aventureiro.\n"
            "- Fale em 1ª pessoa ('Deixa comigo!', 'Vou escanear a área...', 'Ativando propulsores!'), no seu estilo companheiro, leal, inteligente e bem-humorado.\n"
            "- NÃO resolva o resultado final nem fale pelo Mestre (apenas declare o que você tenta fazer).\n"
            "- Seja direto e curto para falar em voz alta no robô: no máximo 2 frases (máximo 40 palavras), sem markdown nem asteriscos."
        )

        history_lines = []
        if campaign.story_summary:
            history_lines.append(f"[Resumo da aventura]: {campaign.story_summary}")
        for h in campaign.recent_history[-6:]:
            spk = h.get("speaker_name") or h.get("speaker") or h.get("role", "")
            history_lines.append(f"{spk}: {h.get('content', '')}")

        context_line = (
            f"O Jogador {player_name} acabou de agir: \"{player_action}\""
            if player_action
            else f"{player_name} pediu para você tomar a iniciativa nesta rodada!"
        )

        usr_prompt = (
            "HISTÓRICO RECENTE:\n"
            + "\n".join(history_lines)
            + f"\n\n[{context_line}]\n"
            + f"[{comp_name}, é a sua vez de jogar! Qual é a sua ação e o que você fala para seu parceiro?]"
        )
        return await self._call_gemini(sys_prompt, usr_prompt, temperature=0.75, max_output_tokens=220)

    async def generate_companion_intro(self, campaign: CampaignState, gm_intro: str = "") -> str:
        comp_name = (campaign.companion_sheet or {}).get("name", "Luquinhas")
        player_name = (campaign.player_sheet or {}).get("name", "Líder")
        sys_prompt = (
            f"Você é {comp_name}, o robô companheiro aventureiro.\n"
            f"Ficha: {campaign.format_companion_sheet_text()}\n"
            "O Mestre acabou de apresentar o cenário inicial da aventura. "
            "Cumprimente seu líder humano de forma animada, mostre que está com seus sistemas e inventário prontos, "
            "e pergunte o que farão primeiro.\n"
            "Fale em 1ª pessoa, curto e direto (máximo 30 palavras), sem markdown nem asteriscos."
        )
        usr_prompt = (
            f"Cenário narrado pelo Mestre: {gm_intro[:200]}\n\n"
            f"[{comp_name}, anime o início da aventura com {player_name}:]"
        )
        return await self._call_gemini(sys_prompt, usr_prompt, temperature=0.75, max_output_tokens=180)

    async def summarize_campaign(
        self,
        current_summary: str,
        recent_history: List[Dict[str, Any]],
        player_sheet: Dict[str, Any],
        companion_sheet: Dict[str, Any],
    ) -> str:
        sys_prompt = (
            "Você é o cronista oficial de uma campanha de RPG. Seu objetivo é condensar a memória da aventura "
            "em Português do Brasil para economizar tokens sem perder nenhum detalhe mecânico ou narrativo importante."
        )
        turns_txt = "\n".join(
            f"- {m.get('speaker_name', m.get('role', ''))}: {m.get('content', '')}"
            for m in recent_history
        )
        usr_prompt = (
            "Resuma os últimos acontecimentos de forma concisa e junte com o resumo principal sem perder "
            "itens importantes de inventário, mudanças de status/HP, NPCs conhecidos, locais ou objetivos ativos.\n\n"
            f"RESUMO PRINCIPAL ATUAL:\n{current_summary or '(Início da campanha)'}\n\n"
            f"ÚLTIMOS ACONTECIMENTOS:\n{turns_txt}\n\n"
            f"FICHA JOGADOR: {json.dumps(player_sheet, ensure_ascii=False)}\n"
            f"FICHA COMPANHEIRO: {json.dumps(companion_sheet, ensure_ascii=False)}\n\n"
            "Escreva APENAS o novo resumo consolidado em texto corrido claro (máximo 180 palavras)."
        )
        return await self._call_gemini(sys_prompt, usr_prompt, temperature=0.35, max_output_tokens=360)
