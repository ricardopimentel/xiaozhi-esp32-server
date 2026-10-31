
import os

file_path = "plugins_func/functions/get_news_from_newsnow.py"

new_code = """
import httpx
from typing import Dict, Any
import xml.etree.ElementTree as ET
from config.logger import setup_logging
from plugins_func.register import Action, ActionResponse, register_function
from core.providers.tools.base import ToolType

TAG = __name__
logger = setup_logging()

GET_NEWS_FUNCTION_DESC = {
    "type": "function",
    "function": {
        "name": "get_news_from_newsnow",
        "description": "Busca as ultimas noticias do Brasil (via G1 Globo). Use esta ferramenta quando o usuario pedir para ler as noticias.",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
}

@register_function(
    "get_news_from_newsnow",
    GET_NEWS_FUNCTION_DESC,
    ToolType.SYSTEM_CTL,
)
async def get_news_from_newsnow(conn, **kwargs) -> ActionResponse:
    try:
        url = "https://g1.globo.com/rss/g1/"
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(url)
            response.raise_for_status()
            
            root = ET.fromstring(response.content)
            items = root.findall(".//item")
            
            news_list = []
            for item in items[:5]:  # Get top 5 news
                title = item.find("title").text if item.find("title") is not None else ""
                desc = item.find("description").text if item.find("description") is not None else ""
                
                # Clean HTML tags from description
                import re
                desc = re.sub(r"<[^>]+>", "", desc)
                desc = re.sub(r"&[^;]+;", "", desc)
                
                if title:
                    news_list.append(f"Título: {title}\\nResumo: {desc}")
            
            if not news_list:
                return ActionResponse(action=Action.REQLLM, result="Nenhuma noticia encontrada.", response=None)
                
            formatted_news = "Ultimas noticias do G1 Brasil:\\n" + "\\n\\n".join(news_list)
            return ActionResponse(action=Action.REQLLM, result=formatted_news, response=None)
            
    except Exception as e:
        logger.bind(tag=TAG).error(f"Erro ao buscar noticias: {e}")
        return ActionResponse(action=Action.ERROR, result=str(e), response="Erro ao buscar noticias.")
"""

with open(file_path, "w", encoding="utf-8") as f:
    f.write(new_code)
print("Rewrote get_news_from_newsnow.py to use G1 RSS feed!")

