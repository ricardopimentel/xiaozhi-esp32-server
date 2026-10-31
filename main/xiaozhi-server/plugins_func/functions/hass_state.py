import httpx
from config.logger import setup_logging
from plugins_func.functions.hass_init import initialize_hass_handler
from plugins_func.register import register_function, ToolType, ActionResponse, Action
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from core.connection import ConnectionHandler

TAG = __name__
logger = setup_logging()

hass_get_state_function_desc = {
    "type": "function",
    "function": {
        "name": "hass_get_state",
        "description": "Obtém o estado atual de um dispositivo no Home Assistant (lâmpadas, interruptores, tomadas, ar-condicionado, media_player, etc.)",
        "parameters": {
            "type": "object",
            "properties": {
                "entity_id": {
                    "type": "string",
                    "description": "O entity_id exato do dispositivo no Home Assistant (ex: switch.ventilador_socket_1, light.pendente3)",
                }
            },
            "required": ["entity_id"],
        },
    },
}

hass_set_state_function_desc = {
    "type": "function",
    "function": {
        "name": "hass_set_state",
        "description": "Controla ou altera o estado de um dispositivo no Home Assistant (ligar, desligar, ajustar brilho, volume, etc.)",
        "parameters": {
            "type": "object",
            "properties": {
                "state": {
                    "type": "object",
                    "properties": {
                        "type": {
                            "type": "string",
                            "description": "Ação a executar: ligar dispositivo: turn_on, desligar dispositivo: turn_off, aumentar brilho: brightness_up, diminuir brilho: brightness_down, definir brilho: brightness_value, aumentar volume: volume_up, diminuir volume: volume_down, definir volume: volume_set, pausar: pause, continuar: continue, mutar: volume_mute",
                        },
                        "input": {
                            "type": "integer",
                            "description": "Valor numérico para brilho ou volume (1 a 100)",
                        },
                        "is_muted": {
                            "type": "string",
                            "description": "Para ação de mudo: 'true' para mutar ou 'false' para desmutar",
                        },
                        "rgb_color": {
                            "type": "array",
                            "items": {"type": "integer"},
                            "description": "Lista com 3 inteiros [R, G, B] para cor da luz",
                        },
                    },
                    "required": ["type"],
                },
                "entity_id": {
                    "type": "string",
                    "description": "O entity_id exato do dispositivo no Home Assistant (ex: switch.ventilador_socket_1, light.pendente3)",
                },
            },
            "required": ["state", "entity_id"],
        },
    },
}


@register_function("hass_get_state", hass_get_state_function_desc, ToolType.SYSTEM_CTL)
async def hass_get_state(conn: "ConnectionHandler", entity_id=""):
    try:
        ha_response = await handle_hass_get_state(conn, entity_id)
        return ActionResponse(Action.REQLLM, ha_response, None)
    except httpx.TimeoutException:
        logger.bind(tag=TAG).error("Tempo esgotado ao consultar Home Assistant")
        return ActionResponse(Action.ERROR, "Tempo de resposta esgotado", None)
    except Exception as e:
        error_msg = f"Falha ao consultar Home Assistant: {e}"
        logger.bind(tag=TAG).error(error_msg)
        return ActionResponse(Action.ERROR, error_msg, None)


@register_function("hass_set_state", hass_set_state_function_desc, ToolType.SYSTEM_CTL)
async def hass_set_state(conn: "ConnectionHandler", entity_id="", state=None):
    if state is None:
        state = {}
    try:
        ha_response = await handle_hass_set_state(conn, entity_id, state)
        return ActionResponse(Action.REQLLM, ha_response, None)
    except httpx.TimeoutException:
        logger.bind(tag=TAG).error("Tempo esgotado ao enviar comando ao Home Assistant")
        return ActionResponse(Action.ERROR, "Tempo de resposta esgotado", None)
    except Exception as e:
        error_msg = f"Falha ao executar ação no Home Assistant: {e}"
        logger.bind(tag=TAG).error(error_msg)
        return ActionResponse(Action.ERROR, error_msg, None)


AREA_ALL_SWITCHES = [
    "switch.luz_area_sonoff_1000e9c246_1",
    "switch.luz_area_sonoff_1000e9c246_2",
    "switch.luz_area_sonoff_1000e9c246_3",
]


async def handle_hass_get_state(conn: "ConnectionHandler", entity_id):
    clean_ent = (entity_id or "").strip().lower()
    if any(k in clean_ent for k in ["home", "google", "mini", "caixa", "som"]):
        entity_id = "media_player.home"
    elif any(k in clean_ent for k in ["tv", "televisao"]):
        entity_id = "media_player.tv"
    elif any(k in clean_ent for k in ["area", "área", "garagem", "luzária", "luzaria", "arya", "aria"]):
        if "frente" in clean_ent:
            entity_id = "switch.luz_area_sonoff_1000e9c246_1"
        elif "meio" in clean_ent:
            entity_id = "switch.luz_area_sonoff_1000e9c246_2"
        elif "fundo" in clean_ent:
            entity_id = "switch.luz_area_sonoff_1000e9c246_3"
        elif "pendente" in clean_ent:
            entity_id = "light.pendentes_area"
        else:
            ha_config = initialize_hass_handler(conn)
            api_key = ha_config.get("api_key")
            base_url = ha_config.get("base_url")
            headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
            async with httpx.AsyncClient(timeout=httpx.Timeout(10.0, connect=5.0)) as client:
                res = []
                labels = ["Frente", "Meio", "Fundo"]
                for i, sw in enumerate(AREA_ALL_SWITCHES):
                    try:
                        r = await client.get(f"{base_url}/api/states/{sw}", headers=headers)
                        st = r.json().get("state", "desconhecido") if r.status_code == 200 else "erro"
                        res.append(f"{labels[i]}: {st}")
                    except Exception:
                        res.append(f"{labels[i]}: erro")
            return f"As luzes da área/garagem estão: {', '.join(res)}."

    ha_config = initialize_hass_handler(conn)
    api_key = ha_config.get("api_key")
    base_url = ha_config.get("base_url")
    url = f"{base_url}/api/states/{entity_id}"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

    async with httpx.AsyncClient(timeout=httpx.Timeout(10.0, connect=5.0)) as client:
        response = await client.get(url, headers=headers)

    if response.status_code == 200:
        data = response.json()
        st = data.get("state", "desconhecido")
        attrs = data.get("attributes", {})
        responsetext = f"O dispositivo {entity_id} está atualmente: {st}. "

        if "media_title" in attrs:
            responsetext += f"Tocando no momento: {attrs['media_title']}. "
        if "volume_level" in attrs:
            responsetext += f"Volume: {int(attrs['volume_level'] * 100)}%. "
        if "brightness" in attrs:
            responsetext += f"Brilho: {attrs['brightness']}. "
        
        logger.bind(tag=TAG).info(f"Retorno estado HA: {responsetext}")
        return responsetext
    else:
        return f"Não foi possível obter o estado de {entity_id}, código de erro: {response.status_code}"


async def handle_hass_set_state(conn: "ConnectionHandler", entity_id, state):
    clean_ent = (entity_id or "").strip().lower()
    target_entities = None

    if any(k in clean_ent for k in ["home", "google", "mini", "caixa", "som"]):
        entity_id = "media_player.home"
    elif any(k in clean_ent for k in ["tv", "televisao"]):
        entity_id = "media_player.tv"
    elif any(k in clean_ent for k in ["area", "área", "garagem", "luzária", "luzaria", "arya", "aria"]):
        if "frente" in clean_ent:
            entity_id = "switch.luz_area_sonoff_1000e9c246_1"
        elif "meio" in clean_ent:
            entity_id = "switch.luz_area_sonoff_1000e9c246_2"
        elif "fundo" in clean_ent:
            entity_id = "switch.luz_area_sonoff_1000e9c246_3"
        elif "pendente" in clean_ent:
            entity_id = "light.pendentes_area"
        else:
            target_entities = AREA_ALL_SWITCHES
            entity_id = "switch.luz_area"

    ha_config = initialize_hass_handler(conn)
    api_key = ha_config.get("api_key")
    base_url = ha_config.get("base_url")

    st_type = state.get("type", "turn_on")

    if target_entities:
        domain = "switch"
        action = "turn_on" if st_type == "turn_on" else "turn_off"
        verbo = "ligadas" if st_type == "turn_on" else "desligadas"
        description = f"Luzes da área (frente, meio e fundo) {verbo} com sucesso."
        data = {"entity_id": target_entities}
    else:
        domains = entity_id.split(".")
        if len(domains) > 1:
            domain = domains[0]
        else:
            return "Erro: entity_id inválido"

        action = ""
        arg = ""
        value = ""

        if st_type == "turn_on":
            description = f"Dispositivo {entity_id} ligado com sucesso."
            if domain == "cover":
                action = "open_cover"
            elif domain == "vacuum":
                action = "start"
            else:
                action = "turn_on"
        elif st_type == "turn_off":
            description = f"Dispositivo {entity_id} desligado com sucesso."
            if domain == "cover":
                action = "close_cover"
            elif domain == "vacuum":
                action = "stop"
            else:
                action = "turn_off"
        elif st_type == "brightness_up":
            description = f"Brilho de {entity_id} aumentado."
            action = "turn_on"
            arg = "brightness_step_pct"
            value = 10
        elif st_type == "brightness_down":
            description = f"Brilho de {entity_id} diminuído."
            action = "turn_on"
            arg = "brightness_step_pct"
            value = -10
        elif st_type == "brightness_value":
            description = f"Brilho de {entity_id} ajustado para {state.get('input')}%."
            action = "turn_on"
            arg = "brightness_pct"
            value = state.get("input", 50)
        elif st_type == "set_color":
            description = f"Cor de {entity_id} ajustada para {state.get('rgb_color')}."
            action = "turn_on"
            arg = "rgb_color"
            value = state.get("rgb_color")
        elif st_type == "volume_up":
            description = f"Volume de {entity_id} aumentado."
            action = "volume_up"
        elif st_type == "volume_down":
            description = f"Volume de {entity_id} diminuído."
            action = "volume_down"
        elif st_type == "volume_set":
            inp = state.get("input", 50)
            description = f"Volume de {entity_id} ajustado para {inp}%."
            action = "volume_set"
            arg = "volume_level"
            value = inp / 100.0 if inp >= 1 else inp
        elif st_type == "volume_mute":
            description = f"Mudo alterado em {entity_id}."
            action = "volume_mute"
            arg = "is_volume_muted"
            value = state.get("is_muted", "true") == "true"
        elif st_type == "pause":
            description = f"Reprodução pausada em {entity_id}."
            action = "media_pause" if domain == "media_player" else "pause"
        elif st_type == "continue":
            description = f"Reprodução retomada em {entity_id}."
            action = "media_play" if domain == "media_player" else "start"
        else:
            return f"Ação {st_type} não suportada para {entity_id}"

        if arg == "":
            data = {"entity_id": entity_id}
        else:
            data = {"entity_id": entity_id, arg: value}

    url = f"{base_url}/api/services/{domain}/{action}"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

    async with httpx.AsyncClient(timeout=httpx.Timeout(12.0, connect=5.0)) as client:
        response = await client.post(url, headers=headers, json=data)

    logger.bind(tag=TAG).info(
        f"Comando HA enviado: {description}, url: {url}, status: {response.status_code}"
    )
    if response.status_code == 200:
        return description
    else:
        return f"Falha ao executar ação no dispositivo {entity_id}, código de retorno HTTP: {response.status_code}"
