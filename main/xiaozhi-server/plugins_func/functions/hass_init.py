from config.logger import setup_logging
from core.utils.util import check_model_key
import os
import requests

TAG = __name__
logger = setup_logging()


def append_devices_to_prompt(conn):
    if conn.intent_type == "function_call":
        funcs = conn.config["Intent"][conn.config["selected_module"]["Intent"]].get(
            "functions", []
        )

        plugins_config = conn.config.get("plugins", {})
        config_source = (
            "home_assistant"
            if plugins_config.get("home_assistant")
            else "hass_state"
        )

        if "hass_get_state" in funcs or "hass_set_state" in funcs or "hass_show_camera" in funcs:
            device_lines = []
            camera_lines = []
            ha_cfg = plugins_config.get(config_source, {})
            base_url = str(ha_cfg.get("base_url") or "http://homeassistant.local").rstrip("/")
            if "192.168.5.132" in base_url:
                base_url = "http://homeassistant.local"
            api_key = ha_cfg.get("api_key")
            
            # Tenta buscar dispositivos reais diretamente da API do Home Assistant
            if base_url and api_key:
                try:
                    r = requests.get(
                        f"{base_url}/api/states",
                        headers={"Authorization": f"Bearer {api_key}"},
                        timeout=3
                    )
                    if r.status_code == 200:
                        for e in r.json():
                            eid = e.get("entity_id", "")
                            fname = e.get("attributes", {}).get("friendly_name", eid)
                            if eid == "media_player.home":
                                fname = "Google Home da sala (Google Home Mini / Caixa de Som)"
                            elif eid == "media_player.tv":
                                fname = "TV da sala (Smart TV / Chromecast)"
                            if eid.startswith("camera."):
                                camera_lines.append(f"- {fname}: {eid}")
                            elif any(eid.startswith(p) for p in ["switch.", "light.", "fan.", "climate.", "media_player.", "cover."]):
                                device_lines.append(f"- {fname}: {eid} (estado atual: {e.get('state', 'desconhecido')})")
                except Exception as ex:
                    logger.bind(tag=TAG).warning(f"Erro ao buscar dispositivos no HA: {ex}")

            # Se não conseguiu obter via API ou lista vazia, usa o arquivo de configuração
            if not device_lines:
                devices = ha_cfg.get("devices", [])
                if isinstance(devices, list):
                    device_lines = [f"- {d}" for d in devices]
                elif isinstance(devices, str):
                    device_lines = [devices]

            # Garante que o alias geral para a Luz da Área / Garagem esteja sempre presente
            device_lines.insert(0, "- Luz da Área / Garagem Geral (aciona Frente, Meio e Fundo juntos): switch.luz_area")

            prompt = "\n[DISPOSITIVOS DA CASA INTELIGENTE (Home Assistant)]:\n"
            prompt += "Use as funções 'hass_set_state' ou 'hass_get_state' para ligar/desligar/consultar usando o entity_id correspondente:\n"
            prompt += "\n".join(device_lines) + "\n"
            prompt += "\n[REGRAS CRÍTICAS DE CONTROLE DA CASA]:\n"
            prompt += "- Ao receber ordem de ligar ou desligar qualquer luz ou aparelho, você DEVE EXECUTAR IMEDIATAMENTE a ferramenta 'hass_set_state'!\n"
            prompt += "- NUNCA responda fingindo que ligou ou desligou algo sem antes ter invocado a ferramenta 'hass_set_state'!\n"
            prompt += "- Se o Ricardo disser 'luz da área', 'luz da garagem', 'luz área', 'luzária' ou 'Arya': NUNCA ache que ele está te chamando pelo nome errado! Seu nome é Luquinhas, e 'luz da área' é o dispositivo da casa. Use entity_id='switch.luz_area' e acione 'hass_set_state' de imediato!\n"
            prompt += "\n[REPRODUÇÃO DE MÚSICAS E ÁUDIOS (Google Home & TV)]:\n"
            prompt += "Para tocar músicas, playlists, artistas ou áudios nos reprodutores de som, chame SEMPRE a função 'hass_play_music':\n"
            prompt += "- No Google Home da sala (Google Home Mini / caixa de som da sala): chame 'hass_play_music' com entity_id='media_player.home'!\n"
            prompt += "- Na TV da sala (Chromecast / Smart TV): chame 'hass_play_music' com entity_id='media_player.tv'!\n"
            prompt += "- Se o Ricardo pedir apenas para tocar música sem especificar o aparelho, você pode tocar no Google Home da sala ('media_player.home').\n"
            prompt += "- Para pausar ou parar: use 'hass_set_state' com state={'type': 'pause'} ou state={'type': 'turn_off'} no entity_id correspondente.\n"
            prompt += "\n[LISTA DE COMPRAS NO HOME ASSISTANT]:\n"
            prompt += "Você tem acesso integrado em tempo real à lista de compras do Ricardo (todo.shopping_list).\n"
            prompt += "- Quando o Ricardo perguntar o que tem na lista de compras, o que precisa comprar ou se falta algo: chame SEMPRE 'hass_get_shopping_list'.\n"
            prompt += "- Quando o Ricardo pedir para anotar, adicionar ou comprar algo: chame 'hass_add_to_shopping_list' com o nome do item.\n"
            prompt += "- Quando o Ricardo disser que já comprou, ou para riscar/remover algo: chame 'hass_remove_from_shopping_list' com o nome do item.\n"
            if "hass_show_camera" in funcs or "play_camera_on_tv" in funcs:
                prompt += "\n[CÂMERAS DE SEGURANÇA (Portão e Área)]:\n"
                prompt += "- Na sua telinha LCD (cabeça do robô) ou app: chame 'hass_show_camera' (ex: 'mostra a câmera', 'quem tá no portão', 'olha a área na sua tela').\n"
                prompt += "- Na TV da sala / televisão: chame SEMPRE 'play_camera_on_tv' (ex: 'mostra na TV', 'mostra uma imagem da câmera da área na TV da sala', 'mostra o vídeo da câmera na TV', 'passa o portão pra TV')! JAMAIS diga que não consegue mandar pra TV!\n"
                prompt += "- Para parar a transmissão na TV: chame 'stop_tv_stream'.\n"
                if camera_lines:
                    prompt += "\n".join(camera_lines) + "\n"
                else:
                    prompt += "- Câmera Portão: camera.garagem_camera_portao\n- Câmera da Área: camera.camera_da_area\n"
            conn.prompt += prompt
            conn.dialogue.update_system_message(conn.prompt)


def initialize_hass_handler(conn):
    ha_config = {}
    plugins_config = {}
    if conn and getattr(conn, "config", None):
        plugins_config = conn.config.get("plugins", {})
    else:
        try:
            import yaml
            cfg_path = "data/.config.yaml" if os.path.exists("data/.config.yaml") else "config.yaml"
            with open(cfg_path, "r", encoding="utf-8") as f:
                cfg = yaml.safe_load(f)
            plugins_config = cfg.get("plugins", {})
        except Exception:
            plugins_config = {}

    config_source = (
        "home_assistant" if plugins_config.get("home_assistant") else "hass_state"
    )
    plugin_config = plugins_config.get(config_source, {})
    base_url = str(plugin_config.get("base_url") or "http://homeassistant.local").rstrip("/")
    if "192.168.5.132" in base_url:
        base_url = "http://homeassistant.local"
    ha_config["base_url"] = base_url
    ha_config["api_key"] = plugin_config.get("api_key", "")

    model_key_msg = check_model_key("home_assistant", ha_config.get("api_key"))
    if model_key_msg:
        logger.bind(tag=TAG).error(model_key_msg)

    if not ha_config.get("api_key") or "你的" in str(ha_config.get("api_key")):
        if conn and getattr(conn, "config", None):
            llm_ha = conn.config.get("LLM", {}).get("HomeAssistant", {})
            if llm_ha.get("api_key"):
                ha_config["api_key"] = llm_ha.get("api_key")
            if llm_ha.get("base_url"):
                ha_config["base_url"] = str(llm_ha.get("base_url")).rstrip("/")

    return ha_config
