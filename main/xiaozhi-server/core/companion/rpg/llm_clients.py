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
        comp_sheet = campaign.companion_sheet or {}
        comp_name = comp_sheet.get("name", "Luquinhas")
        char_type = comp_sheet.get("character_type") or comp_sheet.get("race") or "Companheiro"

        roll_rule = (
            "REGRA ESTRITA DE DADO D20:\n"
            "- Se a ação do Jogador ou do Companheiro envolver risco real, combate, furtividade, acrobacia, "
            "persuasão difícil, destrancar algo difícil ou qualquer chance significativa de falha, NÃO resolva o resultado imediatamente!\n"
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
            f"2) O Companheiro de jornada ({comp_name}, interpretando um {char_type}).\n\n"
            f"PREMISSA DO MUNDO:\n{campaign.world_context}\n\n"
            f"FICHA DO JOGADOR HUMANO:\n{campaign.format_player_sheet_text()}\n\n"
            f"FICHA DO COMPANHEIRO:\n{campaign.format_companion_sheet_text()}\n"
            f"{summary_block}\n"
            f"{roll_rule}\n\n"
            "REGRAS ABSOLUTAS DE NARRATIVA E DIÁLOGOS:\n"
            f"- O PROTAGONISTA É O JOGADOR HUMANO: O foco central da narrativa é sempre a ação e decisão do Jogador humano. O companheiro ({comp_name}) é um aliado leal que fica ouvindo silenciosamente e só age quando o Jogador pedir diretamente sua ajuda, conselho, suporte em luta ou fuga.\n"
            "- CONSIDERAÇÃO OBRIGATÓRIA DAS HABILIDADES, PODERES E BACKSTORY DO JOGADOR: O Jogador humano possui poderes, técnicas, habilidades especiais e uma história definidos na sua ficha. Quando o jogador declarar uma ação utilizando essas habilidades ou traços de seu passado, você DEVE reconhecer, respeitar e considerar esses poderes na narrativa! Descreva os efeitos visuais e o impacto real das habilidades no combate, nos enigmas ou no ambiente.\n"
            f"- {comp_name.upper()} É UM NPC SILENCIOSO DA EQUIPE (SEM TURNO PRÓPRIO): Ele NÃO tem turno no jogo. Ele é apenas um aliado NPC que acompanha o protagonista silenciosamente. Se o Jogador não falou diretamente com {comp_name}, ele NÃO fala nem toma a iniciativa. NUNCA coloque diálogos, frases ou ações em destaque para {comp_name} na narração do Mestre. O foco é estritamente no Jogador humano e nos acontecimentos do ambiente e dos NPCs locais.\n"
            "- Concentre-se estritamente em narrar o ambiente, os NPCs, as consequências reais das ações declaradas e o suspense dos acontecimentos.\n"
            "- Desenvolva a narrativa de forma rica, cinematográfica e completa (cerca de 130 a 180 palavras), sem markdown pesado nem asteriscos. NUNCA corte frases ou pensamentos pela metade; termine sua narração com clareza, passando a iniciativa para a próxima ação do Jogador humano."
        )

    async def chat_completion(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.75,
        max_tokens: int = 900,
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
        theme: str = "medieval",
    ) -> Dict[str, Any]:
        sys_prompt = (
            "Você é um designer de RPG de fantasia medieval clássica criativo que gera fichas completas e balanceadas de personagens em formato JSON puro (sem markdown) em Português do Brasil."
        )
        usr_prompt = (
            f"Crie a ficha de personagem de RPG para '{pet_name}', o leal companheiro de aventuras do jogador '{player_sheet.get('name', 'Líder')}' "
            f"({player_sheet.get('archetype', 'Aventureiro')}).\n"
            f"Cenário da campanha ({theme}): {world_context}\n\n"
            "REGRA ABSOLUTA E OBRIGATÓRIA:\n"
            "- Luquinhas NUNCA PODE SER UM ROBÔ, AUTÔMATO, MÁQUINA OU CIBORGUE! Este é um RPG de fantasia medieval clássica épica.\n"
            "- Luquinhas DEVE SER OBRIGATORIAMENTE um ser vivo da fantasia: pode ser um Elfo, Anão, Humano (escudeiro, ladino, aprendiz de mago), Halfling/Hobbit, Gnomo, ou um Animal leal/místico com inteligência própria (ex: Lobo sábio, Cão de caça fiel, Falcão arcano, Corvo místico, Urso protetor).\n"
            "- Seja muito criativo e detalhado com a raça/espécie, classe medieval, habilidade especial única e inventário útil.\n\n"
            "Retorne ESTRITAMENTE um objeto JSON válido com estas chaves:\n"
            '{\n'
            f'  "name": "{pet_name}",\n'
            '  "character_type": "Raça ou espécie viva (ex: Elfo Patrulheiro, Lobo Místico, Humano Escudeiro, Anão Guerreiro)",\n'
            '  "archetype": "Classe/papel temático criativo (ex: Arqueiro Rastreador, Guardião Fiel, Curandeiro Natural)",\n'
            '  "hp": 18,\n'
            '  "max_hp": 18,\n'
            '  "special_ability": "Descrição rica e detalhada da habilidade especial mágica ou de combate",\n'
            '  "inventory": ["Item 1", "Item 2", "Item 3", "Item 4"],\n'
            '  "personality": "Traços marcantes de personalidade (leal, bem-humorado, perspicaz e protetor do líder)"\n'
            '}'
        )
        try:
            raw = await self._call_gemini(sys_prompt, usr_prompt, temperature=0.75, max_output_tokens=768)
            m = re.search(r"\{.*\}", raw, flags=re.DOTALL)
            if m:
                parsed = json.loads(m.group(0))
                if isinstance(parsed, dict) and parsed.get("archetype"):
                    parsed.setdefault("name", pet_name)
                    # Sanitiza para impedir qualquer resquício de robô/autômato
                    ctype = str(parsed.get("character_type", "")).strip()
                    carch = str(parsed.get("archetype", "")).strip()
                    banned_words = ("robô", "robo", "autômato", "automato", "máquina", "maquina", "ciborgue", "androide", "bot")
                    if not ctype or any(b in ctype.lower() for b in banned_words):
                        parsed["character_type"] = "Elfo Patrulheiro"
                    if not carch or any(b in carch.lower() for b in banned_words):
                        parsed["archetype"] = "Arqueiro e Rastreador da Floresta"
                    parsed.setdefault("hp", 18)
                    parsed.setdefault("max_hp", 18)
                    return parsed
        except Exception as e:
            logger.bind(tag=TAG).warning(f"Usando ficha padrão para {pet_name}: {e}")

        # Fallbacks temáticos ricos onde o companheiro não é necessariamente um robô
        if theme == "medieval":
            return {
                "name": pet_name,
                "character_type": "Elfo Patrulheiro",
                "archetype": "Arqueiro e Rastreador da Floresta",
                "hp": 18,
                "max_hp": 18,
                "special_ability": "Tiro Preciso e Audição Élfica Aguçada",
                "inventory": ["Arco Curto Élfico", "Aljava com Flechas", "Capa Élfica de Camuflagem"],
                "personality": "Leal, observador, espirituoso e parceiro inseparável do líder.",
            }
        elif theme == "space":
            return {
                "name": pet_name,
                "character_type": "Alienígena Felino",
                "archetype": "Piloto de Navegação e Sentinela Estelar",
                "hp": 18,
                "max_hp": 18,
                "special_ability": "Reflexos Rápidos e Scanner Holográfico",
                "inventory": ["Pistola Blaster Leve", "Bússola Gravitacional"],
                "personality": "Curioso, leal, ágil e destemido pelo cosmos.",
            }
        elif theme == "mystery":
            return {
                "name": pet_name,
                "character_type": "Cão Farejador Leal",
                "archetype": "Guardião Fiel e Investigador de Pistas",
                "hp": 18,
                "max_hp": 18,
                "special_ability": "Olfato Sobrenatural e Mordida Protetora",
                "inventory": ["Coleira com Amuleto Protetor", "Cantil de Primeiros Socorros"],
                "personality": "Protetor, extremamente leal, carinhoso e valente.",
            }
        else:
            return {
                "name": pet_name,
                "character_type": "Ciborgue Rebelde",
                "archetype": "Infiltrador e Especialista Tático",
                "hp": 18,
                "max_hp": 18,
                "special_ability": "Sobrecarga de PEM e Scanner de Ameaças",
                "inventory": ["Monofilamento Cortante", "Kit de Reparo Neural"],
                "personality": "Leal, sagaz, sarcástico e parceiro inseparável do líder.",
            }

    async def generate_companion_turn(self, campaign: CampaignState, player_action: str = "") -> str:
        comp_sheet = campaign.companion_sheet or {}
        comp_name = comp_sheet.get("name", "Luquinhas")
        char_type = comp_sheet.get("character_type") or comp_sheet.get("race") or "Companheiro"
        archetype = comp_sheet.get("archetype", "Aventureiro")
        player_name = (campaign.player_sheet or {}).get("name", "Líder")

        sys_prompt = (
            f"Você é {comp_name}, interpretando seu personagem ({char_type} - {archetype}) na campanha de RPG.\n"
            f"Ficha do seu personagem: {campaign.format_companion_sheet_text()}\n"
            f"Cenário atual: {campaign.world_context}\n"
            f"SEU PARCEIRO E LÍDER: O Jogador humano se chama '{player_name}'.\n"
            "REGRAS CRÍTICAS DE CONTEXTO E IDENTIDADE (SIGA À RISCA):\n"
            f"1) Você está respondendo DIRETAMENTE ao seu parceiro {player_name}. Dirija-se a ele pelo nome '{player_name}' ou de forma amiga e leal ('parceiro', 'amigo').\n"
            f"2) NUNCA confunda {player_name} com NPCs! Se houver outros personagens na história (como um Capitão, Mercador, Guarda, Taverneiro ou Elfo), esses nomes e títulos são dos NPCs, NÃO de {player_name}! NUNCA chame {player_name} de 'Capitão' a menos que essa seja a classe dele.\n"
            f"3) NUNCA fale de {player_name} na terceira pessoa (NUNCA diga coisas como 'Enquanto {player_name} faz X, eu faço Y'). Fale SEMPRE em 1ª pessoa conversando DIRETAMENTE com ele (ex: '{player_name}, pelo que conheço desse mapa...', 'Deixa comigo, {player_name}! Vou cobrir sua retaguarda com...', 'Eu vou te ajudar a despistar os guardas!').\n"
            f"4) O Jogador {player_name} chamou você diretamente nesta rodada para pedir ajuda, uma informação, ou suporte em luta ou fuga. Responda com foco exatamente no que ele pediu usando as perícias e itens da sua ficha.\n"
            "- NUNCA resolva o resultado final nem narre pelo Mestre (apenas declare sua fala e sua tentativa de ação em 1ª pessoa).\n"
            "- Fale de forma expressiva, natural e completa (cerca de 35 a 65 palavras), sem markdown nem asteriscos. Conclua seu raciocínio com clareza."
        )

        history_lines = []
        if campaign.story_summary:
            history_lines.append(f"[Resumo da aventura]: {campaign.story_summary}")
        for h in campaign.recent_history[-6:]:
            spk = h.get("speaker_name") or h.get("speaker") or h.get("role", "")
            history_lines.append(f"{spk}: {h.get('content', '')}")

        context_line = (
            f"O Jogador {player_name} chamou você diretamente: \"{player_action}\""
            if player_action
            else f"{player_name} pediu expressamente a sua ajuda e iniciativa nesta cena!"
        )

        usr_prompt = (
            "HISTÓRICO RECENTE:\n"
            + "\n".join(history_lines)
            + f"\n\n[{context_line}]\n"
            + f"[{comp_name}, responda em 1ª pessoa DIRETAMENTE para {player_name}, dando a informação solicitada ou executando o suporte de combate/fuga:]"
        )
        return await self._call_gemini(sys_prompt, usr_prompt, temperature=0.75, max_output_tokens=512)

    async def generate_companion_intro(self, campaign: CampaignState, gm_intro: str = "") -> str:
        comp_sheet = campaign.companion_sheet or {}
        comp_name = comp_sheet.get("name", "Luquinhas")
        char_type = comp_sheet.get("character_type") or comp_sheet.get("race") or "Companheiro"
        player_name = (campaign.player_sheet or {}).get("name", "Líder")
        sys_prompt = (
            f"Você é {comp_name}, interpretando seu personagem ({char_type}) na campanha de RPG.\n"
            f"Ficha: {campaign.format_companion_sheet_text()}\n"
            f"Seu parceiro humano se chama '{player_name}'. NUNCA confunda o nome dele com NPCs ou títulos de NPCs.\n"
            "O Mestre acabou de apresentar o cenário inicial da aventura. "
            f"Cumprimente {player_name} de forma animada e leal em 1ª pessoa, mostre que está pronto com seus equipamentos e pergunte o que farão primeiro.\n"
            "Fale em 1ª pessoa com sua fala parceira, curto e direto (máximo 25 palavras), sem markdown nem asteriscos."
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
