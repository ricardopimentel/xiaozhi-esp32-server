import httpx
import urllib.parse
from config.logger import setup_logging
from plugins_func.register import (
    register_function,
    ToolType,
    ActionResponse,
    Action,
)
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from core.connection import ConnectionHandler

TAG = __name__
logger = setup_logging()

_DEFAULT_DESCRIPTION = (
    "Ferramenta de pesquisa na web em tempo real. Use para buscar fatos, notícias, definições, personalidades, "
    "história, resultados e conhecimentos da internet atualizados."
)

WEB_SEARCH_FUNCTION_DESC = {
    "type": "function",
    "function": {
        "name": "web_search",
        "description": _DEFAULT_DESCRIPTION,
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Termo de busca ou pergunta para pesquisar na internet",
                }
            },
            "required": ["query"],
        },
    },
}


async def _search_free(query: str, max_results: int) -> str:
    """Busca gratuita na Wikipedia e DuckDuckGo sem necessidade de chave de API."""
    headers = {"User-Agent": "XiaoZhiCompanionBot/1.0 (https://github.com/ricardopimentel/RoboArduinoMega)"}
    lines = [f"【Resultados da Pesquisa Web para: '{query}'】"]
    found = False

    async with httpx.AsyncClient(timeout=10.0, follow_redirects=True, headers=headers) as client:
        # 1. Wikipedia Summary em Português
        try:
            url = (
                f"https://pt.wikipedia.org/w/api.php?action=query&generator=search&"
                f"gsrsearch={urllib.parse.quote(query)}&gsrlimit={max_results}&"
                f"prop=extracts&exintro=1&explaintext=1&exchars=400&format=json"
            )
            r = await client.get(url)
            if r.status_code == 200:
                pages = r.json().get("query", {}).get("pages", {})
                for idx, (pid, pdata) in enumerate(pages.items(), 1):
                    title = pdata.get("title", "")
                    extract = pdata.get("extract", "")
                    if extract:
                        lines.append(f"{idx}. Título: {title}\n   Resumo: {extract}")
                        found = True
        except Exception as e:
            logger.bind(tag=TAG).debug(f"Erro na busca Wikipedia free: {e}")

        # 2. DuckDuckGo Instant Answer
        try:
            ddg_url = f"https://api.duckduckgo.com/?q={urllib.parse.quote(query)}&format=json&no_html=1&skip_disambig=1"
            r_ddg = await client.get(ddg_url)
            if r_ddg.status_code == 200:
                ddg_data = r_ddg.json()
                abstract = ddg_data.get("AbstractText", "")
                if abstract and abstract not in "\n".join(lines):
                    lines.append(f"Fonte DuckDuckGo: {abstract}")
                    found = True
        except Exception as e:
            logger.bind(tag=TAG).debug(f"Erro na busca DuckDuckGo free: {e}")

    if not found:
        return f"Não foram encontrados resultados públicos detalhados para '{query}'."

    return "\n".join(lines)


async def _search_metaso(api_key: str, query: str, max_results: int) -> str:
    """调用秘塔搜索API"""
    url = "https://metaso.cn/api/v1/search"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "q": query,
        "size": max_results,
        "stream": False,
        "scope": "webpage",
        "includeSummary": True,
        "includeRawContent": False,
        "conciseSnippet": False,
    }
    async with httpx.AsyncClient(timeout=httpx.Timeout(15.0, connect=3.0)) as client:
        response = await client.post(url, json=payload, headers=headers)
    data = response.json()
    webpages = data.get("webpages", [])
    if not webpages:
        return "未找到相关搜索结果。"

    lines = ["【联网搜索结果】"]
    for i, item in enumerate(webpages, 1):
        title = item.get("title", "无标题")
        snippet = item.get("summary", "")
        lines.append(f"{i}. 标题：{title}\n   摘要：{snippet}")

    return "\n".join(lines)


async def _search_tavily(api_key: str, query: str, max_results: int) -> str:
    """调用Tavily搜索API"""
    url = "https://api.tavily.com/search"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "query": query,
        "max_results": max_results,
        "search_depth": "advanced",
        "include_answer": "advanced",
    }
    async with httpx.AsyncClient(timeout=httpx.Timeout(15.0, connect=3.0)) as client:
        response = await client.post(url, json=payload, headers=headers)
    data = response.json()
    answer = data.get("answer", "")
    return f"【Resultados da Pesquisa Web】\nResumo: {answer}" if answer else "Nenhum resultado encontrado."


@register_function("web_search", WEB_SEARCH_FUNCTION_DESC, ToolType.SYSTEM_CTL)
async def web_search(conn: "ConnectionHandler", query: str = None):
    logger.bind(tag=TAG).info(f"web_search chamado | query={query}")
    if not query:
        return ActionResponse(Action.REQLLM, "Por favor, informe o que você deseja pesquisar.", None)

    web_search_config = conn.config.get("plugins", {}).get("web_search", {}) if getattr(conn, "config", None) else {}
    provider = web_search_config.get("provider", "").lower()
    max_results = int(web_search_config.get("max_results", 3))
    api_key = web_search_config.get("api_key", "")

    try:
        if api_key and provider == "metaso":
            result_text = await _search_metaso(api_key, query, max_results)
        elif api_key and provider == "tavily":
            result_text = await _search_tavily(api_key, query, max_results)
        else:
            result_text = await _search_free(query, max_results)

        logger.bind(tag=TAG).info(f"Busca web concluída com sucesso para '{query}'")
    except Exception as e:
        logger.bind(tag=TAG).error(f"Exceção na pesquisa web: {e}")
        result_text = await _search_free(query, max_results)

    return ActionResponse(Action.REQLLM, result_text, None)
