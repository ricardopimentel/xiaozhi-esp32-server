import httpx
from typing import Dict, Any
import xml.etree.ElementTree as ET
from config.logger import setup_logging
from plugins_func.register import Action, ActionResponse, register_function, ToolType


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
            import re
            for item in items[:3]:  # Top 3 headlines to stay compact and fast
                title = item.find("title").text if item.find("title") is not None else ""
                desc = item.find("description").text if item.find("description") is not None else ""
                
                title = re.sub(r"<[^>]+>", "", title).strip()
                desc = re.sub(r"<[^>]+>", "", desc)
                desc = re.sub(r"&[a-zA-Z0-9#]+;", " ", desc)
                desc = " ".join(desc.split())
                if len(desc) > 80:
                    desc = desc[:77] + "..."
                
                if title:
                    if desc:
                        news_list.append(f"{len(news_list) + 1}. {title} ({desc})")
                    else:
                        news_list.append(f"{len(news_list) + 1}. {title}")
            
            if not news_list:
                return ActionResponse(action=Action.REQLLM, result="Nenhuma noticia encontrada.", response=None)
                
            formatted_news = "Manchetes do Brasil (G1):\n" + "\n".join(news_list) + "\n(Leia ou resuma brevemente essas manchetes de forma natural em poucas frases)"
            return ActionResponse(action=Action.REQLLM, result=formatted_news, response=None)
            
    except Exception as e:
        logger.bind(tag=TAG).error(f"Erro ao buscar noticias: {e}")
        return ActionResponse(action=Action.ERROR, result=str(e), response="Erro ao buscar noticias.")
