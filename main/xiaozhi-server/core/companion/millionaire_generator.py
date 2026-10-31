import os
import json
import random
import logging
import asyncio
import time
import requests
import yaml
from typing import List, Dict, Any, Optional

logger = logging.getLogger("MillionaireBank")

class MillionaireBank:
    """
    Gerenciador e gerador dinâmico de perguntas em background para o Show do Milhão.
    Mantém um banco estático inicial somado a um arquivo persistido em disco
    (millionaire_dynamic_questions.json). Reabastece perguntas via LLM com fallback de modelos.
    """

    def __init__(self, data_dir: str, config_path: Optional[str] = None):
        self.data_dir = data_dir
        self.dynamic_file = os.path.join(data_dir, "millionaire_dynamic_questions.json")
        self.config_path = config_path or os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "config.yaml")
        
        # dynamic_pool: dict com chaves "0", "1", "2", "3"
        self.dynamic_pool: Dict[str, List[Dict[str, Any]]] = {
            "0": [], # Fácil (R$ 1.000 a R$ 5.000)
            "1": [], # Médio (R$ 10.000 a R$ 50.000)
            "2": [], # Difícil (R$ 100.000 a R$ 500.000)
            "3": []  # 1 Milhão (R$ 1.000.000)
        }
        self._is_generating = False
        self._load_from_disk()

    def _load_from_disk(self):
        if os.path.exists(self.dynamic_file):
            try:
                with open(self.dynamic_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    for k in ["0", "1", "2", "3"]:
                        if k in data and isinstance(data[k], list):
                            self.dynamic_pool[k] = data[k]
                logger.info(f"[MillionaireBank] Carregadas {sum(len(v) for v in self.dynamic_pool.values())} perguntas dinâmicas do disco.")
            except Exception as e:
                logger.error(f"[MillionaireBank] Erro ao carregar perguntas dinâmicas: {e}")

    def save_to_disk(self):
        try:
            os.makedirs(self.data_dir, exist_ok=True)
            with open(self.dynamic_file, "w", encoding="utf-8") as f:
                json.dump(self.dynamic_pool, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"[MillionaireBank] Erro ao salvar perguntas no disco: {e}")

    def get_tier_pool(self, base_static_list: List[Dict[str, Any]], tier_idx: int) -> List[Dict[str, Any]]:
        """Retorna a combinação do pool estático base com as perguntas geradas dinamicamente."""
        tier_key = str(tier_idx)
        dyn = self.dynamic_pool.get(tier_key, [])
        return list(base_static_list) + list(dyn)

    def trigger_background_replenish(self, base_static_questions: List[List[Dict[str, Any]]]):
        """Dispara tarefa assíncrona para gerar perguntas novas em segundo plano se necessário."""
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self._replenish_worker(base_static_questions))
        except Exception as e:
            logger.warning(f"[MillionaireBank] Não foi possível agendar replenish em background: {e}")

    async def _replenish_worker(self, base_static_questions: List[List[Dict[str, Any]]]):
        if self._is_generating:
            return
        self._is_generating = True
        try:
            # Verifica cada tier; se tiver menos de 30 perguntas extras, gera um lote de 3 novas com pausa entre eles
            for tier_idx in range(4):
                tier_key = str(tier_idx)
                if len(self.dynamic_pool[tier_key]) < 30:
                    new_qs = await asyncio.to_thread(self._generate_questions_sync, tier_idx, 3)
                    if new_qs:
                        existing_texts = {
                            q["question"].strip().lower()
                            for q in (base_static_questions[tier_idx] + self.dynamic_pool[tier_key])
                            if "question" in q
                        }
                        added = 0
                        for q in new_qs:
                            txt = q.get("question", "").strip().lower()
                            if txt and txt not in existing_texts and len(q.get("options", [])) == 4 and 0 <= q.get("correct", -1) <= 3:
                                self.dynamic_pool[tier_key].append(q)
                                existing_texts.add(txt)
                                added += 1
                        if added > 0:
                            logger.info(f"[MillionaireBank] Adicionadas {added} novas perguntas ao nível {tier_idx}.")
                            self.save_to_disk()
                    # Pausa suave de 2s para respeitar rate limits de requisições por minuto
                    await asyncio.sleep(2)
        except Exception as e:
            logger.error(f"[MillionaireBank] Falha ao reabastecer perguntas: {e}")
        finally:
            self._is_generating = False

    def _generate_questions_sync(self, tier_idx: int, count: int = 3) -> List[Dict[str, Any]]:
        """Gera perguntas via chamada de LLM usando Groq com fallback inteligente de modelos."""
        try:
            if not os.path.exists(self.config_path):
                return []
            with open(self.config_path, "r", encoding="utf-8") as f:
                cfg = yaml.safe_load(f)

            groq_cfg = cfg.get("LLM", {}).get("GroqLLM", {})
            api_key = groq_cfg.get("api_key")
            url = groq_cfg.get("url", "https://api.groq.com/openai/v1")
            if not api_key:
                return []

            tier_desc = {
                0: "FÁCIL (conhecimentos gerais populares, cultura pop, desenhos, esportes básicos, capitais óbvias, ditados populares)",
                1: "MÉDIO (história do Brasil e mundial, ciências do fundamental/médio, geografia física, literatura brasileira, cinema clássico)",
                2: "DIFÍCIL (curiosidades científicas profundas, fatos históricos específicos, literatura universal, mitologia, política internacional)",
                3: "PERGUNTA FINAL DE 1 MILHÃO DE REAIS (altíssima dificuldade, detalhe histórico raro ou curiosidade científica/cultural memorável e surpreendente)"
            }.get(tier_idx, "MÉDIO")

            categories = ["Ciência", "História do Brasil", "Geografia", "Cultura Pop & Televisão", "Literatura", "Música & Artes", "Esportes", "Natureza & Animais", "Invenções"]
            cat_sample = ", ".join(random.sample(categories, 3))

            prompt = f"""Você é o redator oficial do programa 'Show do Milhão' do Brasil.
Gere exatamente {count} perguntas inéditas de múltipla escolha em português do Brasil com nível de dificuldade: {tier_desc}.
Foque em temas variados como: {cat_sample}.

Cada pergunta deve ter:
- question: Enunciado claro, interessante e gramaticalmente perfeito em português (terminando com ?).
- options: Lista com exatamente 4 opções de respostas plausíveis (apenas 1 correta).
- correct: Índice inteiro da opção correta (0, 1, 2 ou 3).
- tip: Uma dica inteligente e sutil para o robô dar como ajuda universitária sem entregar a resposta diretamente.

Formato estrito JSON:
[
  {{
    "question": "Pergunta?",
    "options": ["Opção A", "Opção B", "Opção C", "Opção D"],
    "correct": 0,
    "tip": "Dica sutil."
  }}
]

Responda APENAS com o JSON válido, sem comentários e sem bloco markdown."""

            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            }

            # Tenta primeiro com gpt-oss-20b e fallback para qwen/qwen3.8-27b
            for model_candidate in ["openai/gpt-oss-20b", "qwen/qwen3.8-27b"]:
                payload = {
                    "model": model_candidate,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.8
                }
                try:
                    resp = requests.post(f"{url}/chat/completions", headers=headers, json=payload, timeout=12)
                    if resp.status_code == 200:
                        content = resp.json()["choices"][0]["message"]["content"].strip()
                        if content.startswith("```"):
                            parts = content.split("```")
                            content = parts[1]
                            if content.startswith("json"):
                                content = content[4:].strip()
                        data = json.loads(content)
                        if isinstance(data, list):
                            return data
                    elif resp.status_code == 429:
                        logger.warning(f"[MillionaireBank] Rate limit no modelo {model_candidate}, tentando fallback...")
                        time.sleep(1)
                        continue
                    else:
                        logger.warning(f"[MillionaireBank] Modelo {model_candidate} retornou status {resp.status_code}")
                except Exception as ex_m:
                    logger.warning(f"[MillionaireBank] Erro com {model_candidate}: {ex_m}")
            return []
        except Exception as e:
            logger.warning(f"[MillionaireBank] Exceção gerando perguntas: {e}")
            return []
