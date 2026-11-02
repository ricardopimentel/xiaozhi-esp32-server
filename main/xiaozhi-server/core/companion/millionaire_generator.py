import os
import re
import json
import random
import logging
import asyncio
import time
import requests
import yaml
import html
import urllib.request
import urllib.parse
from typing import List, Dict, Any, Optional

logger = logging.getLogger("MillionaireBank")

class MillionaireBank:
    """
    Gerenciador e gerador dinâmico de perguntas para o Show do Milhão.
    Possui tripla fonte de abastecimento para garantir variedade infinita:
      1. Banco Dinâmico Persistido em disco (millionaire_dynamic_questions.json);
      2. Geração via Groq LLM (gpt-oss-20b e qwen3.8-27b) com prompts contextualizados no Brasil;
      3. Integração com Trivia APIs globais (OpenTDB e The Trivia API) traduzidas em tempo real para PT-BR;
      4. Histórico anti-repetição por usuário/sessão.
    """

    CATEGORIES = [
        "Ciência & Tecnologia", "História do Brasil", "História Geral", "Geografia & Capitais",
        "Cultura Pop, TV & Cinema", "Música Brasileira & Internacional", "Literatura & Mitologia",
        "Esportes & Futebol", "Natureza, Animais & Meio Ambiente", "Invenções & Curiosidades"
    ]

    def __init__(self, data_dir: str, config_path: Optional[str] = None):
        self.data_dir = data_dir
        self.dynamic_file = os.path.join(data_dir, "millionaire_dynamic_questions.json")
        self.history_file = os.path.join(data_dir, "millionaire_used_history.json")
        self.config_path = config_path or os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "config.yaml"
        )
        
        # dynamic_pool: dict com chaves "0", "1", "2", "3"
        self.dynamic_pool: Dict[str, List[Dict[str, Any]]] = {
            "0": [], # Fácil (R$ 1.000 a R$ 5.000)
            "1": [], # Médio (R$ 10.000 a R$ 50.000)
            "2": [], # Difícil (R$ 100.000 a R$ 500.000)
            "3": []  # 1 Milhão (R$ 1.000.000)
        }
        self.used_questions: set = set()
        self._is_generating = False
        self._load_from_disk()
        self._load_history()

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

    def _load_history(self):
        if os.path.exists(self.history_file):
            try:
                with open(self.history_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        self.used_questions = set(data)
            except Exception as e:
                logger.warning(f"[MillionaireBank] Erro ao carregar histórico de perguntas usadas: {e}")

    def _save_history(self):
        try:
            # Mantém no máximo 500 perguntas no histórico recente para ciclar sem repetição
            recent = list(self.used_questions)[-500:]
            with open(self.history_file, "w", encoding="utf-8") as f:
                json.dump(recent, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.warning(f"[MillionaireBank] Erro ao salvar histórico: {e}")

    def save_to_disk(self):
        try:
            os.makedirs(self.data_dir, exist_ok=True)
            with open(self.dynamic_file, "w", encoding="utf-8") as f:
                json.dump(self.dynamic_pool, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"[MillionaireBank] Erro ao salvar perguntas no disco: {e}")

    def mark_question_as_used(self, question_text: str):
        """Registra que a pergunta foi apresentada ao jogador."""
        if not question_text:
            return
        clean = question_text.strip().lower()
        self.used_questions.add(clean)
        self._save_history()

    def get_tier_pool(self, base_static_list: List[Dict[str, Any]], tier_idx: int) -> List[Dict[str, Any]]:
        """
        Retorna a combinação do pool estático base com as perguntas geradas dinamicamente,
        priorizando fortemente perguntas ainda não vistas pelo jogador.
        """
        tier_key = str(tier_idx)
        dyn = self.dynamic_pool.get(tier_key, [])
        all_pool = list(base_static_list) + list(dyn)

        # Filtra perguntas não usadas recentemente
        unseen = [q for q in all_pool if q.get("question", "").strip().lower() not in self.used_questions]

        # Se houver perguntas inéditas suficientes, usa apenas elas
        if len(unseen) >= 5:
            return unseen

        # Se o jogador já viu quase todas, retorna todas para ciclar
        return all_pool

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
            # Meta: manter pelo menos 60 perguntas dinâmicas por tier
            for tier_idx in range(4):
                tier_key = str(tier_idx)
                current_count = len(self.dynamic_pool[tier_key])
                if current_count < 60:
                    # Tenta gerar um lote via Groq LLM
                    new_qs = await asyncio.to_thread(self._generate_questions_sync, tier_idx, 5)
                    # Se LLM falhar ou gerar pouco, completa via Trivia API
                    if not new_qs or len(new_qs) < 3:
                        trivia_qs = await asyncio.to_thread(self._fetch_trivia_api_questions, tier_idx, 5)
                        new_qs = (new_qs or []) + (trivia_qs or [])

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
                            logger.info(f"[MillionaireBank] Adicionadas {added} novas perguntas ao nível {tier_idx} (Total: {len(self.dynamic_pool[tier_key])}).")
                            self.save_to_disk()
                    # Pausa suave de 2s entre lotes
                    await asyncio.sleep(2)
        except Exception as e:
            logger.error(f"[MillionaireBank] Falha ao reabastecer perguntas: {e}")
        finally:
            self._is_generating = False

    def _generate_questions_sync(self, tier_idx: int, count: int = 5) -> List[Dict[str, Any]]:
        """Gera perguntas via chamada de LLM usando Groq com prompts dinâmicos e temas rotativos."""
        try:
            api_key = None
            url = "https://api.groq.com/openai/v1"

            # Tenta carregar do data/.config.yaml primeiro, depois config.yaml
            for c_path in [
                os.path.join(self.data_dir, ".config.yaml"),
                os.path.join(self.data_dir, "config.yaml"),
                self.config_path
            ]:
                if os.path.exists(c_path):
                    try:
                        with open(c_path, "r", encoding="utf-8") as f:
                            cfg = yaml.safe_load(f)
                        k = cfg.get("LLM", {}).get("GroqLLM", {}).get("api_key")
                        if k and not any(ch in str(k) for ch in ["你的", "your", "xxx"]):
                            api_key = k
                            url = cfg.get("LLM", {}).get("GroqLLM", {}).get("url", url)
                            break
                    except Exception:
                        pass

            if not api_key:
                return []

            tier_desc = {
                0: "FÁCIL (conhecimentos gerais populares, cultura pop, desenhos, esportes básicos, capitais óbvias, ditados populares, invenções do dia a dia)",
                1: "MÉDIO (história do Brasil e mundial, ciências do fundamental/médio, geografia física, literatura brasileira, cinema e música clássica)",
                2: "DIFÍCIL (curiosidades científicas profundas, fatos históricos específicos, literatura universal, mitologia comparada, política e tratados internacionais)",
                3: "PERGUNTA FINAL DE 1 MILHÃO DE REAIS (altíssima dificuldade, detalhe histórico raro ou curiosidade científica/cultural memorável, surpreendente e desafiadora)"
            }.get(tier_idx, "MÉDIO")

            cat_sample = ", ".join(random.sample(self.CATEGORIES, 4))

            prompt = f"""Você é o redator oficial do programa 'Show do Milhão' do Brasil.
Gere exatamente {count} perguntas TOTALMENTE INÉDITAS de múltipla escolha em português do Brasil com nível de dificuldade: {tier_desc}.
Obrigatoriamente varie entre os temas: {cat_sample}. Evite perguntas batidas ou já muito conhecidas.

Regras fundamentais:
- question: Enunciado claro, interessante e gramaticalmente perfeito em português (terminando com ?).
- options: Lista com exatamente 4 opções de respostas plausíveis (apenas 1 correta). NUNCA coloque 'todas as anteriores' ou 'nenhuma das anteriores'.
- correct: Índice inteiro da opção correta (0, 1, 2 ou 3).
- tip: Uma dica inteligente e sutil para o robô dar como ajuda dos universitários sem entregar a resposta diretamente.

Formato estrito JSON:
[
  {{
    "question": "Pergunta?",
    "options": ["Opção A", "Opção B", "Opção C", "Opção D"],
    "correct": 0,
    "tip": "Dica sutil."
  }}
]

Responda APENAS com o JSON válido, sem texto introdutório e sem bloco markdown."""

            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            }

            for model_candidate in ["openai/gpt-oss-20b", "qwen/qwen3.8-27b"]:
                payload = {
                    "model": model_candidate,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.85
                }
                try:
                    resp = requests.post(f"{url}/chat/completions", headers=headers, json=payload, timeout=15)
                    if resp.status_code == 200:
                        raw_content = resp.json()["choices"][0]["message"]["content"].strip()
                        # Extração flexível de bloco JSON ou array [...]
                        clean_content = raw_content
                        if "```" in clean_content:
                            parts = clean_content.split("```")
                            for p in parts:
                                p_strip = p.strip()
                                if p_strip.startswith("json"):
                                    p_strip = p_strip[4:].strip()
                                if p_strip.startswith("[") and p_strip.endswith("]"):
                                    clean_content = p_strip
                                    break
                        match = re.search(r'\[\s*\{.*\}\s*\]', clean_content, re.DOTALL)
                        if match:
                            clean_content = match.group(0)

                        data = json.loads(clean_content)
                        if isinstance(data, list):
                            return data
                    elif resp.status_code == 429:
                        time.sleep(1)
                        continue
                except Exception as ex_m:
                    logger.warning(f"[MillionaireBank] Erro com {model_candidate}: {ex_m}")
            return []
        except Exception as e:
            logger.warning(f"[MillionaireBank] Exceção gerando perguntas: {e}")
            return []

    def _translate_batch(self, texts: List[str]) -> List[str]:
        """Traduz lista de textos do inglês para português do Brasil em batch."""
        if not texts:
            return []
        try:
            delimiter = " ||| "
            joined = delimiter.join(texts)
            url = "https://translate.googleapis.com/translate_a/single?client=gtx&sl=en&tl=pt&dt=t&q=" + urllib.parse.quote(joined)
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=8) as r:
                res = json.loads(r.read().decode("utf-8"))
                translated_full = "".join([part[0] for part in res[0]])
            parts = [t.strip() for t in translated_full.split("|||")]
            if len(parts) == len(texts):
                return parts
        except Exception as e:
            logger.debug(f"[MillionaireBank] Erro na tradução batch: {e}")
        return texts

    def _fetch_trivia_api_questions(self, tier_idx: int, count: int = 5) -> List[Dict[str, Any]]:
        """Busca perguntas de APIs de Trivia abertas e traduz para português."""
        results = []
        diff_opentdb = {0: "easy", 1: "medium", 2: "hard", 3: "hard"}.get(tier_idx, "medium")

        # 1. Tentar The Trivia API v2
        try:
            diff_tt = {0: "easy", 1: "medium", 2: "hard", 3: "hard"}.get(tier_idx, "medium")
            url = f"https://the-trivia-api.com/v2/questions?limit={count}&difficulties={diff_tt}"
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=6) as r:
                items = json.loads(r.read().decode("utf-8"))

            for item in items:
                q_text = item.get("question", {}).get("text", "")
                corr = item.get("correctAnswer", "")
                incorr = item.get("incorrectAnswers", [])
                if q_text and corr and len(incorr) == 3:
                    batch = [q_text, corr] + incorr
                    trans = self._translate_batch(batch)
                    if len(trans) == 5:
                        q_pt = trans[0]
                        corr_pt = trans[1]
                        options = [corr_pt] + trans[2:]
                        random.shuffle(options)
                        results.append({
                            "question": q_pt,
                            "options": options,
                            "correct": options.index(corr_pt),
                            "tip": f"Pense em referências históricas e culturais associadas a {corr_pt[:12]}."
                        })
        except Exception as e:
            logger.debug(f"[MillionaireBank] Trivia API v2 falhou: {e}")

        # 2. Tentar OpenTDB se precisar de mais
        if len(results) < count:
            try:
                needed = count - len(results)
                url = f"https://opentdb.com/api.php?amount={needed}&difficulty={diff_opentdb}&type=multiple"
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=6) as r:
                    data = json.loads(r.read().decode("utf-8"))

                for item in data.get("results", []):
                    q_text = html.unescape(item.get("question", ""))
                    corr = html.unescape(item.get("correct_answer", ""))
                    incorr = [html.unescape(x) for x in item.get("incorrect_answers", [])]
                    if q_text and corr and len(incorr) == 3:
                        batch = [q_text, corr] + incorr
                        trans = self._translate_batch(batch)
                        if len(trans) == 5:
                            q_pt = trans[0]
                            corr_pt = trans[1]
                            options = [corr_pt] + trans[2:]
                            random.shuffle(options)
                            results.append({
                                "question": q_pt,
                                "options": options,
                                "correct": options.index(corr_pt),
                                "tip": f"Observe os detalhes do enunciado relacionados a {corr_pt[:12]}."
                            })
            except Exception as e:
                logger.debug(f"[MillionaireBank] OpenTDB falhou: {e}")

        return results
