import os
import json
import uuid
import socket
from types import SimpleNamespace
from typing import Any, Dict, List

import requests
import urllib3.util.connection
from requests import RequestException

from core.providers.llm.base import LLMProviderBase
from core.utils.util import check_model_key
from config.logger import setup_logging

# Força IPv4 para evitar o timeout de 21 segundos de fallback IPv6 no Windows ao acessar a API do Google
urllib3.util.connection.allowed_gai_family = lambda: socket.AF_INET

log = setup_logging()
TAG = __name__


def test_proxy(proxy_url: str, test_url: str) -> bool:
    try:
        resp = requests.get(test_url, proxies={"http": proxy_url, "https": proxy_url}, timeout=5)
        return 200 <= resp.status_code < 400
    except RequestException:
        return False


def setup_proxy_env(http_proxy: str | None, https_proxy: str | None):
    test_http_url = "http://www.google.com"
    test_https_url = "https://www.google.com"

    ok_http = ok_https = False

    if http_proxy:
        ok_http = test_proxy(http_proxy, test_http_url)
        if ok_http:
            os.environ["HTTP_PROXY"] = http_proxy
        else:
            log.bind(tag=TAG).warning(f"Proxy HTTP Gemini indisponível: {http_proxy}")

    if https_proxy:
        ok_https = test_proxy(https_proxy, test_https_url)
        if ok_https:
            os.environ["HTTPS_PROXY"] = https_proxy
        else:
            log.bind(tag=TAG).warning(f"Proxy HTTPS Gemini indisponível: {https_proxy}")

    if ok_http and not ok_https:
        if test_proxy(http_proxy, test_https_url):
            os.environ["HTTPS_PROXY"] = http_proxy
            ok_https = True

    if not ok_http and not ok_https:
        raise RuntimeError("Proxy HTTP e HTTPS indisponíveis para Gemini")


class LLMProvider(LLMProviderBase):
    def __init__(self, cfg: Dict[str, Any]):
        self.model_name = cfg.get("model_name", "gemini-2.5-flash")
        self.api_key = cfg["api_key"]
        http_proxy = cfg.get("http_proxy")
        https_proxy = cfg.get("https_proxy")

        model_key_msg = check_model_key("LLM", self.api_key)
        if model_key_msg:
            log.bind(tag=TAG).error(model_key_msg)

        if http_proxy or https_proxy:
            setup_proxy_env(http_proxy, https_proxy)

        self.timeout = cfg.get("timeout", 30)
        self.session = requests.Session()
        self.gen_cfg = {
            "temperature": 0.7,
            "topP": 0.9,
            "topK": 40,
            "maxOutputTokens": 1024,
        }

    @staticmethod
    def _clean_schema(schema_dict):
        """Limpa recursivamente o JSON Schema mantendo apenas campos suportados pela API REST do Gemini."""
        if not isinstance(schema_dict, dict):
            return schema_dict
        ALLOWED_KEYS = {
            "type", "format", "description", "nullable", "enum",
            "properties", "required", "items"
        }
        cleaned = {}
        for k, v in schema_dict.items():
            if k in ALLOWED_KEYS:
                if k == "properties" and isinstance(v, dict):
                    cleaned["properties"] = {
                        prop_name: LLMProvider._clean_schema(prop_val)
                        for prop_name, prop_val in v.items()
                    }
                elif k == "items" and isinstance(v, dict):
                    cleaned["items"] = LLMProvider._clean_schema(v)
                else:
                    cleaned[k] = v
        if "type" not in cleaned and "properties" in cleaned:
            cleaned["type"] = "object"
        return cleaned

    @classmethod
    def _build_tools(cls, funcs):
        if not funcs:
            return None

        declarations = []
        for f in funcs:
            if not isinstance(f, dict):
                continue
            func_data = f.get("function", {}) if "function" in f else f
            name = func_data.get("name")
            if not name:
                continue
            desc = func_data.get("description", "")
            raw_params = func_data.get("parameters", {"type": "object", "properties": {}})
            cleaned_params = cls._clean_schema(raw_params)

            decl = {
                "name": name,
                "description": desc,
                "parameters": cleaned_params,
            }
            declarations.append(decl)

        if not declarations:
            return None
        return [{"functionDeclarations": declarations}]

    def response(self, session_id, dialogue, **kwargs):
        yield from self._generate(dialogue, None, is_function_call=False)

    def response_with_functions(self, session_id, dialogue, functions=None):
        yield from self._generate(dialogue, self._build_tools(functions), is_function_call=True)

    def _generate(self, dialogue, tools, is_function_call=False):
        role_map = {"assistant": "model", "user": "user"}
        contents: list = []

        for m in dialogue:
            r = m["role"]

            if r == "assistant" and "tool_calls" in m:
                tc = m["tool_calls"][0]
                contents.append(
                    {
                        "role": "model",
                        "parts": [{"text": f"[SYSTEM NOTE: The assistant successfully executed the tool {tc['function']['name']} with arguments {tc['function']['arguments']} in a previous turn.]"}]
                    }
                )
                continue

            if r == "tool":
                text = f"Tool response: {str(m.get('content', ''))}"
                if m is dialogue[-1]:
                    text += "\n\n[CRITICAL INSTRUCTION: You MUST respond in Brazilian Portuguese (PT-BR). Do NOT output any Chinese characters!]"
                contents.append(
                    {
                        "role": "user",
                        "parts": [{"text": text}]
                    }
                )
                continue

            text = str(m.get("content", ""))
            if r == "user" and m is dialogue[-1]:
                text += "\n\n[CRITICAL INSTRUCTION: You MUST respond in Brazilian Portuguese (PT-BR). Do NOT output any Chinese characters!]"

            contents.append(
                {
                    "role": role_map.get(r, "user"),
                    "parts": [{"text": text}]
                }
            )

        merged_contents = []
        for c in contents:
            if not c.get("parts") or not c["parts"][0].get("text"):
                continue
            if merged_contents and merged_contents[-1]["role"] == c["role"]:
                merged_contents[-1]["parts"][0]["text"] += "\n" + c["parts"][0]["text"]
            else:
                merged_contents.append(c)

        while merged_contents and merged_contents[0]["role"] != "user":
            merged_contents.pop(0)

        if merged_contents and merged_contents[-1]["role"] == "model":
            merged_contents.append({
                "role": "user",
                "parts": [{"text": "Por favor, continue e responda ao usuário em português do Brasil confirmando a ação."}]
            })

        if not merged_contents:
            merged_contents = [{"role": "user", "parts": [{"text": "Olá"}]}]

        payload: Dict[str, Any] = {
            "contents": merged_contents,
            "generationConfig": self.gen_cfg,
        }
        if tools:
            payload["tools"] = tools

        models_to_try = [self.model_name]
        for fb in ["gemini-2.5-flash", "gemini-3.5-flash-lite"]:
            if fb not in models_to_try:
                models_to_try.append(fb)

        try:
            last_error = None
            executed_successfully = False

            for cur_model in models_to_try:
                sse_url = (
                    f"https://generativelanguage.googleapis.com/v1beta/models/"
                    f"{cur_model}:streamGenerateContent?alt=sse&key={self.api_key}"
                )

                try:
                    resp = self.session.post(
                        sse_url,
                        json=payload,
                        stream=True,
                        timeout=(5, self.timeout),
                    )
                    if resp.status_code != 200:
                        err_body = resp.content.decode("utf-8", errors="replace")[:300]
                        raise RuntimeError(f"HTTP {resp.status_code}: {err_body}")

                    resp.encoding = "utf-8"
                    got_content = False
                    for raw_line in resp.iter_lines(decode_unicode=False):
                        if not raw_line:
                            continue
                        line = (
                            raw_line.decode("utf-8", errors="replace").strip()
                            if isinstance(raw_line, (bytes, bytearray))
                            else str(raw_line).strip()
                        )
                        if not line.startswith("data:"):
                            continue
                        json_str = line[5:].strip()
                        if not json_str or json_str == "[DONE]":
                            continue

                        try:
                            chunk = json.loads(json_str)
                        except Exception:
                            continue

                        candidates = chunk.get("candidates") or []
                        if not candidates:
                            continue
                        content_obj = candidates[0].get("content") or {}
                        parts = content_obj.get("parts") or []

                        for part in parts:
                            fc = part.get("functionCall")
                            if fc:
                                fc_name = fc.get("name", "")
                                fc_args = fc.get("args", {})
                                call_id = fc.get("id") or uuid.uuid4().hex
                                yield None, [
                                    SimpleNamespace(
                                        id=call_id,
                                        type="function",
                                        function=SimpleNamespace(
                                            name=fc_name,
                                            arguments=json.dumps(fc_args, ensure_ascii=False),
                                        ),
                                    )
                                ]
                                return

                            txt = part.get("text")
                            if txt:
                                got_content = True
                                yield (txt, None) if is_function_call else txt

                    if got_content:
                        executed_successfully = True
                        return

                except Exception as e:
                    last_error = e
                    log.bind(tag=TAG).warning(f"Gemini SSE com '{cur_model}' falhou ({e}). Tentando fallback...")
                    continue

            # Fallback final non-streaming caso o streaming de todos tenha falhado
            if not executed_successfully:
                for fallback_model in ["gemini-2.5-flash", self.model_name]:
                    try:
                        non_stream_url = (
                            f"https://generativelanguage.googleapis.com/v1beta/models/"
                            f"{fallback_model}:generateContent?key={self.api_key}"
                        )
                        r2 = self.session.post(non_stream_url, json=payload, timeout=(5, self.timeout))
                        r2.encoding = "utf-8"
                        if r2.status_code != 200:
                            continue
                        data = json.loads(r2.content.decode("utf-8", errors="replace"))
                        candidates = data.get("candidates") or []
                        if candidates:
                            parts = (candidates[0].get("content") or {}).get("parts") or []
                            for part in parts:
                                fc = part.get("functionCall")
                                if fc:
                                    call_id = fc.get("id") or uuid.uuid4().hex
                                    yield None, [
                                        SimpleNamespace(
                                            id=call_id,
                                            type="function",
                                            function=SimpleNamespace(
                                                name=fc.get("name", ""),
                                                arguments=json.dumps(fc.get("args", {}), ensure_ascii=False),
                                            ),
                                        )
                                    ]
                                    return
                                txt = part.get("text")
                                if txt:
                                    executed_successfully = True
                                    yield (txt, None) if is_function_call else txt
                            if executed_successfully:
                                return
                    except Exception as ne:
                        last_error = ne

                if not executed_successfully and last_error:
                    raise last_error
        finally:
            if is_function_call:
                yield None, None
