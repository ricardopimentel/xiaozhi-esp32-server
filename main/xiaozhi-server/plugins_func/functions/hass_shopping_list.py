import httpx
import re
from config.logger import setup_logging
from plugins_func.functions.hass_init import initialize_hass_handler
from plugins_func.register import register_function, ToolType, ActionResponse, Action
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from core.connection import ConnectionHandler

TAG = __name__
logger = setup_logging()

hass_get_shopping_list_desc = {
    "type": "function",
    "function": {
        "name": "hass_get_shopping_list",
        "description": "Consulta os itens pendentes na lista de compras do Home Assistant. Use sempre que o usuário perguntar o que precisa comprar, o que tem na lista de compras, ou se falta alguma coisa.",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
}

hass_add_to_shopping_list_desc = {
    "type": "function",
    "function": {
        "name": "hass_add_to_shopping_list",
        "description": "Adiciona um ou mais itens à lista de compras do Home Assistant. Use quando o usuário pedir para anotar, adicionar ou colocar produtos na lista de compras (ex: 'adiciona leite na lista', 'anota pão pra comprar').",
        "parameters": {
            "type": "object",
            "properties": {
                "item": {
                    "type": "string",
                    "description": "O nome do item ou produtos a adicionar na lista de compras (ex: 'leite integral', 'pão de forma', 'café'). Se forem vários itens, pode separar por vírgula.",
                }
            },
            "required": ["item"],
        },
    },
}

hass_remove_from_shopping_list_desc = {
    "type": "function",
    "function": {
        "name": "hass_remove_from_shopping_list",
        "description": "Remove ou marca como comprado um item da lista de compras do Home Assistant. Use quando o usuário disser que já comprou algo, que pode riscar ou para apagar um item da lista de compras (ex: 'comprei o leite', 'remove a carne da lista').",
        "parameters": {
            "type": "object",
            "properties": {
                "item": {
                    "type": "string",
                    "description": "O nome do item a ser removido ou concluído da lista de compras (ex: 'carne', 'leite').",
                }
            },
            "required": ["item"],
        },
    },
}


def _get_ha_credentials(conn: "ConnectionHandler"):
    ha_config = initialize_hass_handler(conn)
    base_url = str(ha_config.get("base_url") or "http://homeassistant.local").rstrip("/")
    api_key = ha_config.get("api_key", "")
    return base_url, api_key


@register_function("hass_get_shopping_list", hass_get_shopping_list_desc, ToolType.SYSTEM_CTL)
async def hass_get_shopping_list(conn: "ConnectionHandler"):
    try:
        base_url, api_key = _get_ha_credentials(conn)
        if not api_key:
            return ActionResponse(Action.REQLLM, "Não foi possível acessar a lista de compras: chave de API do Home Assistant não configurada.", None)

        url = f"{base_url}/api/services/todo/get_items?return_response"
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        payload = {"entity_id": "todo.shopping_list", "status": "needs_action"}

        async with httpx.AsyncClient(timeout=httpx.Timeout(5.0, connect=3.0)) as client:
            resp = await client.post(url, headers=headers, json=payload)

        if resp.status_code == 200:
            data = resp.json()
            items_raw = data.get("service_response", {}).get("todo.shopping_list", {}).get("items", [])
            active_items = [i.get("summary") for i in items_raw if i.get("summary")]
            
            if not active_items:
                result_text = "A lista de compras no Home Assistant está vazia no momento."
            else:
                result_text = f"Itens pendentes na lista de compras do Home Assistant ({len(active_items)} itens):\n- " + "\n- ".join(active_items)
            
            logger.bind(tag=TAG).info(f"Consulta de lista de compras realizada com sucesso: {len(active_items)} itens encontrados.")
            return ActionResponse(Action.REQLLM, result_text, None)
        else:
            # Fallback para endpoint legado shopping_list
            fallback_url = f"{base_url}/api/shopping_list"
            async with httpx.AsyncClient(timeout=httpx.Timeout(5.0, connect=3.0)) as client:
                resp2 = await client.get(fallback_url, headers=headers)
            if resp2.status_code == 200:
                items_raw = resp2.json()
                active_items = [i.get("name") for i in items_raw if not i.get("complete") and i.get("name")]
                if not active_items:
                    result_text = "A lista de compras no Home Assistant está vazia no momento."
                else:
                    result_text = f"Itens na lista de compras ({len(active_items)} itens):\n- " + "\n- ".join(active_items)
                return ActionResponse(Action.REQLLM, result_text, None)

            error_msg = f"Falha ao consultar lista de compras no Home Assistant, código HTTP {resp.status_code}."
            logger.bind(tag=TAG).error(error_msg)
            return ActionResponse(Action.REQLLM, error_msg, None)

    except httpx.TimeoutException:
        logger.bind(tag=TAG).error("Tempo esgotado ao consultar lista de compras no Home Assistant")
        return ActionResponse(Action.REQLLM, "Não consegui falar com o Home Assistant a tempo para ver a lista de compras.", None)
    except Exception as e:
        logger.bind(tag=TAG).error(f"Erro ao consultar lista de compras: {e}")
        return ActionResponse(Action.REQLLM, f"Ocorreu um erro ao consultar a lista de compras: {e}", None)


@register_function("hass_add_to_shopping_list", hass_add_to_shopping_list_desc, ToolType.SYSTEM_CTL)
async def hass_add_to_shopping_list(conn: "ConnectionHandler", item: str = ""):
    if not item or not item.strip():
        return ActionResponse(Action.REQLLM, "Nenhum item informado para adicionar à lista de compras.", None)

    try:
        base_url, api_key = _get_ha_credentials(conn)
        if not api_key:
            return ActionResponse(Action.REQLLM, "Chave de API do Home Assistant não encontrada.", None)

        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        
        # Divide múltiplos itens se informados por vírgula ou ' e '
        raw_items = re.split(r",\s*|\s+e\s+", item.strip())
        items_to_add = [i.strip() for i in raw_items if i.strip()]
        if not items_to_add:
            items_to_add = [item.strip()]

        added = []
        async with httpx.AsyncClient(timeout=httpx.Timeout(5.0, connect=3.0)) as client:
            for it in items_to_add:
                url = f"{base_url}/api/services/todo/add_item"
                payload = {"entity_id": "todo.shopping_list", "item": it}
                resp = await client.post(url, headers=headers, json=payload)
                if resp.status_code == 200:
                    added.append(it)
                else:
                    # Fallback para endpoint legado
                    fallback_url = f"{base_url}/api/services/shopping_list/add"
                    resp2 = await client.post(fallback_url, headers=headers, json={"name": it})
                    if resp2.status_code == 200:
                        added.append(it)

        if added:
            msg = f"Item(ns) adicionado(s) com sucesso à sua lista de compras no Home Assistant: {', '.join(added)}."
            logger.bind(tag=TAG).info(msg)
            return ActionResponse(Action.REQLLM, msg, None)
        else:
            msg = f"Não consegui adicionar o item '{item}' na lista de compras do Home Assistant."
            logger.bind(tag=TAG).error(msg)
            return ActionResponse(Action.REQLLM, msg, None)

    except httpx.TimeoutException:
        logger.bind(tag=TAG).error("Tempo esgotado ao adicionar item na lista de compras")
        return ActionResponse(Action.REQLLM, "Tempo limite esgotado ao tentar adicionar o item no Home Assistant.", None)
    except Exception as e:
        logger.bind(tag=TAG).error(f"Erro ao adicionar item na lista de compras: {e}")
        return ActionResponse(Action.REQLLM, f"Ocorreu um erro ao adicionar à lista de compras: {e}", None)


@register_function("hass_remove_from_shopping_list", hass_remove_from_shopping_list_desc, ToolType.SYSTEM_CTL)
async def hass_remove_from_shopping_list(conn: "ConnectionHandler", item: str = ""):
    if not item or not item.strip():
        return ActionResponse(Action.REQLLM, "Nenhum item informado para remover da lista de compras.", None)

    try:
        base_url, api_key = _get_ha_credentials(conn)
        if not api_key:
            return ActionResponse(Action.REQLLM, "Chave de API do Home Assistant não encontrada.", None)

        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        clean_item = item.strip()

        # Primeiro busca os itens na lista para encontrar o nome ou UID exato correspondente
        get_url = f"{base_url}/api/services/todo/get_items?return_response"
        payload_get = {"entity_id": "todo.shopping_list", "status": "needs_action"}
        
        async with httpx.AsyncClient(timeout=httpx.Timeout(5.0, connect=3.0)) as client:
            resp_get = await client.post(get_url, headers=headers, json=payload_get)
            
            matched_summary = clean_item
            if resp_get.status_code == 200:
                data = resp_get.json()
                items_raw = data.get("service_response", {}).get("todo.shopping_list", {}).get("items", [])
                for i in items_raw:
                    sum_txt = i.get("summary", "")
                    if clean_item.lower() in sum_txt.lower() or sum_txt.lower() in clean_item.lower():
                        matched_summary = sum_txt
                        break

            # Tenta marcar como concluído ou remover
            del_url = f"{base_url}/api/services/todo/remove_item"
            resp_del = await client.post(del_url, headers=headers, json={"entity_id": "todo.shopping_list", "item": matched_summary})
            
            if resp_del.status_code == 200:
                msg = f"O item '{matched_summary}' foi removido com sucesso da lista de compras do Home Assistant!"
                logger.bind(tag=TAG).info(msg)
                return ActionResponse(Action.REQLLM, msg, None)
            else:
                # Tenta marcar como completed via update_item
                upd_url = f"{base_url}/api/services/todo/update_item"
                resp_upd = await client.post(upd_url, headers=headers, json={"entity_id": "todo.shopping_list", "item": matched_summary, "status": "completed"})
                if resp_upd.status_code == 200:
                    msg = f"O item '{matched_summary}' foi marcado como comprado na lista de compras do Home Assistant!"
                    logger.bind(tag=TAG).info(msg)
                    return ActionResponse(Action.REQLLM, msg, None)

        return ActionResponse(Action.REQLLM, f"Não consegui localizar ou remover '{item}' da lista de compras.", None)

    except httpx.TimeoutException:
        logger.bind(tag=TAG).error("Tempo esgotado ao remover item da lista de compras")
        return ActionResponse(Action.REQLLM, "Tempo esgotado ao comunicar com o Home Assistant.", None)
    except Exception as e:
        logger.bind(tag=TAG).error(f"Erro ao remover item da lista de compras: {e}")
        return ActionResponse(Action.REQLLM, f"Ocorreu um erro ao remover da lista de compras: {e}", None)
