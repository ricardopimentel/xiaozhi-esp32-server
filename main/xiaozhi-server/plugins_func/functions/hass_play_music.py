import httpx
import urllib.parse
import re
import json
import asyncio
import random
from config.logger import setup_logging
from plugins_func.functions.hass_init import initialize_hass_handler
from plugins_func.register import register_function, ToolType, ActionResponse, Action
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from core.connection import ConnectionHandler

TAG = __name__
logger = setup_logging()

# ---------------------------------------------------------------------------
# Definição da função para a LLM
# ---------------------------------------------------------------------------

hass_play_music_function_desc = {
    "type": "function",
    "function": {
        "name": "hass_play_music",
        "description": (
            "Toca músicas, playlists, artistas, gêneros ou áudios nos reprodutores de som da casa. "
            "Dispositivos suportados: "
            "1. Google Home da sala (Google Home Mini / caixinha de som): 'media_player.home' (IP 192.168.5.115). "
            "2. TV da sala (Chromecast / Smart TV): 'media_player.tv' (IP 192.168.5.122). "
            "Se o Ricardo pedir para tocar no Google Home, na caixinha ou som da sala, use SEMPRE entity_id='media_player.home'. "
            "Se pedir para tocar na TV, use entity_id='media_player.tv'."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "media_content_id": {
                    "type": "string",
                    "description": "Nome da música, álbum, playlist, artista ou gênero desejado (ex: 'rock', 'Queen', 'sertanejo', 'lofi'). Se não especificado, use 'random'",
                },
                "entity_id": {
                    "type": "string",
                    "description": "O reprodutor onde tocar: 'media_player.home' (Google Home da sala) ou 'media_player.tv' (TV da sala).",
                },
            },
            "required": ["media_content_id"],
        },
    },
}

# ---------------------------------------------------------------------------
# Mapeamento de hosts e gêneros
# ---------------------------------------------------------------------------

KNOWN_CAST_HOSTS = {
    "media_player.home": "192.168.5.115",
    "home": "192.168.5.115",
    "google home": "192.168.5.115",
    "google_home": "192.168.5.115",
    "google": "192.168.5.115",
    "mini": "192.168.5.115",
    "caixa": "192.168.5.115",
    "som": "192.168.5.115",
    "media_player.tv": "192.168.5.122",
    "tv": "192.168.5.122",
    "televisao": "192.168.5.122",
}

GENRE_MAP = {
    "rock": "rock",
    "rock nacional": "rock brasileiro",
    "rock br": "rock brasileiro",
    "rock brasileiro": "rock brasileiro",
    "pop": "pop",
    "sertanejo": "sertanejo",
    "forró": "forro",
    "forro": "forro",
    "forrozinho": "forro",
    "pagode": "pagode",
    "samba": "samba",
    "mpb": "mpb",
    "jazz": "jazz",
    "blues": "blues",
    "eletrônico": "electronic",
    "eletronico": "electronic",
    "eletronica": "electronic",
    "dance": "dance",
    "clássica": "classical",
    "classica": "classical",
    "lofi": "lofi",
    "lo-fi": "lofi",
    "hip hop": "hip-hop",
    "hip-hop": "hip-hop",
    "funk": "funk",
    "gospel": "gospel",
    "news": "news",
    "noticias": "news",
    "notícias": "news",
    "alternativo": "alternative",
    "alternative": "alternative",
    "metal": "metal",
    "heavy metal": "metal",
    "country": "country",
    "reggae": "reggae",
    "soul": "soul",
    "r&b": "rnb",
    "indie": "indie",
    "random": "pop",
}

RADIO_BROWSER_BASE = "https://de1.api.radio-browser.info/json"

# ---------------------------------------------------------------------------
# Utilitários de Extração e Cast Direto de Áudio
# ---------------------------------------------------------------------------

def extract_youtube_audio_stream(query_or_url: str) -> tuple[str | None, str | None]:
    """Extrai stream direto de áudio AAC/M4A do YouTube usando yt-dlp e Node.js para validação de assinaturas."""
    try:
        import yt_dlp
        import shutil
        import os

        node_path = shutil.which("node") or r"C:\Program Files\nodejs\node.exe"
        js_runtimes = {'node': {'path': node_path}} if (node_path and os.path.exists(node_path)) else {'node': {}}

        target = query_or_url.strip() if query_or_url.startswith("http") else f"ytsearch1:{query_or_url}"

        # Se for uma playlist do YouTube, extrai o primeiro vídeo com extract_flat para não iterar dezenas de faixas
        if "list=" in target:
            try:
                ydl_opts_flat = {
                    'quiet': True,
                    'no_warnings': True,
                    'skip_download': True,
                    'extract_flat': True,
                    'js_runtimes': js_runtimes,
                }
                with yt_dlp.YoutubeDL(ydl_opts_flat) as ydl:
                    pl_info = ydl.extract_info(target, download=False)
                    entries = pl_info.get('entries') or []
                    for e in entries:
                        eid = e.get('id') if e else None
                        eurl = e.get('url') if e else None
                        if eurl and 'watch' in eurl:
                            target = eurl
                            break
                        elif eid:
                            target = f"https://www.youtube.com/watch?v={eid}"
                            break
            except Exception as pl_err:
                logger.bind(tag=TAG).debug(f"Falha na extração rápida de playlist: {pl_err}")

        ydl_opts = {
            'format': 'bestaudio[ext=m4a]/bestaudio/best',
            'quiet': True,
            'no_warnings': True,
            'skip_download': True,
            'noplaylist': True,
            'js_runtimes': js_runtimes,
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(target, download=False)
            if 'entries' in info and info['entries']:
                entry = info['entries'][0]
            else:
                entry = info
            if entry and entry.get('url'):
                title = entry.get('title') or query_or_url
                stream_url = entry.get('url')
                logger.bind(tag=TAG).info(f"yt-dlp extraiu áudio para '{query_or_url}': '{title}'")
                return stream_url, title
    except Exception as e:
        logger.bind(tag=TAG).warning(f"Erro ao extrair áudio com yt-dlp para '{query_or_url}': {e}")
    return None, None


def find_chromecast_device(chromecasts, target_ip: str = None, target_type: str = "home"):
    """Encontra o dispositivo Cast correto por IP estrito ou palavra-chave ('home' ou 'tv')."""
    if not chromecasts:
        return None
    # 1. Correspondência exata por IP
    if target_ip:
        for c in chromecasts:
            cast_host = getattr(getattr(c, "cast_info", None), "host", None) or getattr(c, "host", None)
            if cast_host and str(cast_host) == str(target_ip):
                return c

    # 2. Correspondência estrita por nome/modelo
    for c in chromecasts:
        name = (getattr(c, "name", "") or "").lower()
        model = (getattr(c, "model_name", "") or "").lower()
        if target_type == "home":
            if any(k in name or k in model for k in ["home", "mini", "google home"]):
                return c
        elif target_type == "tv":
            if any(k in name or k in model for k in ["tv", "chromecast"]):
                return c

    # 3. Fallback apenas se houver exatamente um único dispositivo descoberto
    if len(chromecasts) == 1:
        return chromecasts[0]
    return None


def stop_chromecast_direct(target_ip: str) -> bool:
    """Para qualquer reprodução em andamento diretamente no Chromecast via IP."""
    try:
        import pychromecast
        chromecasts, browser = pychromecast.get_chromecasts(known_hosts=[target_ip])
        cast = find_chromecast_device(chromecasts, target_ip=target_ip)
        if cast:
            cast.wait()
            cast.quit_app()
            pychromecast.discovery.stop_discovery(browser)
            logger.bind(tag=TAG).info(f"Direct Cast interrompido com sucesso em {cast.name} ({target_ip})")
            return True
        pychromecast.discovery.stop_discovery(browser)
    except Exception as ex:
        logger.bind(tag=TAG).debug(f"Aviso ao parar Direct Cast em {target_ip}: {ex}")
    return False


def play_chromecast_audio_direct(target_ip: str, stream_url: str, title: str = "Música") -> bool:
    """Toca o stream de áudio diretamente no Google Home Mini via pychromecast,
    evitando o timeout e erros 500 do Home Assistant."""
    try:
        import pychromecast
        chromecasts, browser = pychromecast.get_chromecasts(known_hosts=[target_ip])
        if not chromecasts:
            return False
        cast = find_chromecast_device(chromecasts, target_ip=target_ip, target_type="home")
        if not cast:
            pychromecast.discovery.stop_discovery(browser)
            logger.bind(tag=TAG).warning(f"Google Home ({target_ip}) não encontrado nos dispositivos Cast disponíveis")
            return False
        cast.wait()
        mc = cast.media_controller
        mc.play_media(
            stream_url,
            content_type="audio/mp4",
            title=title,
            stream_type="BUFFERED"
        )
        mc.block_until_active(timeout=5)
        pychromecast.discovery.stop_discovery(browser)
        cast_ip = getattr(getattr(cast, "cast_info", None), "host", target_ip)
        logger.bind(tag=TAG).info(
            f"Direct Cast Áudio enviado com sucesso ao {cast.name} ({cast_ip}): {title}"
        )
        return True
    except Exception as ex:
        logger.bind(tag=TAG).warning(f"Falha no Direct Cast Áudio em {target_ip}: {ex}")
        return False


def play_chromecast_direct(entity_id: str, video_id: str, playlist_id: str = None) -> bool:
    """Usa pychromecast + YouTubeController para reproduzir vídeo diretamente na TV."""
    try:
        import pychromecast
        from pychromecast.controllers.youtube import YouTubeController
        target_ip = None
        for key, ip in KNOWN_CAST_HOSTS.items():
            if key in entity_id.lower():
                target_ip = ip
                break
        hosts = [target_ip] if target_ip else list(set(KNOWN_CAST_HOSTS.values()))
        chromecasts, browser = pychromecast.get_chromecasts(known_hosts=hosts)
        target_cast = find_chromecast_device(chromecasts, target_ip=target_ip, target_type="tv")
        if not target_cast:
            pychromecast.discovery.stop_discovery(browser)
            logger.bind(tag=TAG).warning(f"TV ({target_ip}) não encontrada nos dispositivos Cast disponíveis")
            return False
        target_cast.wait()
        yt = YouTubeController()
        target_cast.register_handler(yt)
        if playlist_id:
            yt.play_video(video_id or "", playlist_id=playlist_id)
        else:
            yt.play_video(video_id)
        pychromecast.discovery.stop_discovery(browser)
        cast_ip = getattr(getattr(target_cast, "cast_info", None), "host", target_ip)
        logger.bind(tag=TAG).info(
            f"Direct Cast YouTube executado em {target_cast.name} ({cast_ip}): video_id={video_id}, playlist_id={playlist_id}"
        )
        return True
    except Exception as ex:
        logger.bind(tag=TAG).warning(f"Falha no Direct Cast via pychromecast: {ex}")
        return False


async def search_youtube(query: str):
    """Busca no YouTube e devolve video_id, playlist_id e URL completo (ou None)."""
    try:
        encoded = urllib.parse.quote_plus(query)
        url = f"https://www.youtube.com/results?search_query={encoded}"
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
        async with httpx.AsyncClient(timeout=httpx.Timeout(8.0, connect=3.0)) as client:
            resp = await client.get(url, headers=headers)
            if resp.status_code == 200:
                html = resp.text
                playlist_id = None
                video_id = None

                playlists = re.findall(r"list=([a-zA-Z0-9_-]{10,})", html)
                valid_playlists = [p for p in playlists if p.startswith("PL") or p.startswith("OLAK5uy_")]
                if valid_playlists:
                    playlist_id = valid_playlists[0]

                videos = re.findall(r"watch\?v=([a-zA-Z0-9_-]{11})", html)
                if videos:
                    video_id = videos[0]

                if video_id:
                    return video_id, playlist_id, f"https://www.youtube.com/watch?v={video_id}"
                elif playlist_id:
                    return None, playlist_id, f"https://www.youtube.com/playlist?list={playlist_id}"
    except Exception as e:
        logger.bind(tag=TAG).warning(f"Erro ao buscar no YouTube: {e}")
    return None, None, None


async def search_radio_stream(query: str) -> tuple[str | None, str | None]:
    """Busca uma estação de rádio exclusivamente brasileira usando a API Radio Browser."""
    q = query.lower().strip()
    tag = GENRE_MAP.get(q, q)
    async with httpx.AsyncClient(timeout=httpx.Timeout(6.0, connect=3.0)) as client:
        headers = {"User-Agent": "RoboTamagotchi/1.0"}
        # 1. Por tag com filtro estrito de país Brasil
        try:
            url = f"{RADIO_BROWSER_BASE}/stations/bytag/{urllib.parse.quote_plus(tag)}?limit=25&hidebroken=true&order=votes&reverse=true&countrycode=BR"
            resp = await client.get(url, headers=headers)
            if resp.status_code == 200:
                stations = resp.json()
                good = [s for s in stations if s.get("url_resolved") and s.get("codec", "").lower() in ["mp3", "aac", "ogg", ""]]
                if good:
                    chosen = random.choice(good[:10])
                    return chosen["url_resolved"], chosen["name"]
        except Exception as e:
            logger.bind(tag=TAG).warning(f"Erro ao buscar rádio por tag '{tag}': {e}")

        # 2. Por nome no Brasil
        try:
            url = f"{RADIO_BROWSER_BASE}/stations/byname/{urllib.parse.quote_plus(q)}?limit=15&hidebroken=true&order=votes&reverse=true&countrycode=BR"
            resp = await client.get(url, headers=headers)
            if resp.status_code == 200:
                stations = resp.json()
                good = [s for s in stations if s.get("url_resolved") and s.get("codec", "").lower() in ["mp3", "aac", "ogg", ""]]
                if good:
                    chosen = good[0]
                    return chosen["url_resolved"], chosen["name"]
        except Exception as e:
            logger.bind(tag=TAG).warning(f"Erro ao buscar rádio por nome '{q}': {e}")

        # 3. Fallback estritamente brasileiro (MPB / Pop BR)
        try:
            url = f"{RADIO_BROWSER_BASE}/stations/bytag/mpb?limit=10&hidebroken=true&order=votes&reverse=true&countrycode=BR"
            resp = await client.get(url, headers=headers)
            if resp.status_code == 200:
                stations = resp.json()
                good = [s for s in stations if s.get("url_resolved") and s.get("codec", "").lower() in ["mp3", "aac", "ogg", ""]]
                if good:
                    chosen = random.choice(good[:5])
                    return chosen["url_resolved"], chosen["name"]
        except Exception as e:
            logger.bind(tag=TAG).warning(f"Erro ao buscar rádio fallback BR: {e}")

    return None, None

# ---------------------------------------------------------------------------
# Função Principal Registrada
# ---------------------------------------------------------------------------

@register_function("hass_play_music", hass_play_music_function_desc, ToolType.SYSTEM_CTL)
async def hass_play_music(conn: "ConnectionHandler", entity_id="media_player.home", media_content_id="random"):
    try:
        result = await handle_hass_play_music(conn, entity_id, media_content_id)
        return ActionResponse(action=Action.REQLLM, result=result, response=result)
    except Exception as e:
        logger.bind(tag=TAG).error(f"Erro ao tocar música no HA: {e}")
        return ActionResponse(action=Action.REQLLM, result=f"Erro ao tocar música: {e}", response=None)


async def handle_hass_play_music(conn: "ConnectionHandler", entity_id, media_content_id):
    raw = (entity_id or "").strip().lower()
    is_google_home = any(k in raw for k in ["home", "google", "mini", "caixa", "som"])
    is_tv = any(k in raw for k in ["tv", "televisao", "tela"])

    if is_google_home:
        norm_entity_id = "media_player.home"
        device_label = "Google Home da sala"
        target_ip = KNOWN_CAST_HOSTS.get("media_player.home", "192.168.5.115")
    elif is_tv:
        norm_entity_id = "media_player.tv"
        device_label = "TV da sala"
        target_ip = KNOWN_CAST_HOSTS.get("media_player.tv", "192.168.5.122")
    else:
        norm_entity_id = entity_id or "media_player.home"
        is_google_home = "home" in norm_entity_id
        device_label = "Google Home da sala" if is_google_home else "TV da sala"
        target_ip = KNOWN_CAST_HOSTS.get(norm_entity_id, "192.168.5.115" if is_google_home else "192.168.5.122")

    ha_conf = initialize_hass_handler(conn)
    api_key = ha_conf.get("api_key")
    base_url = ha_conf.get("base_url")

    # Garante que o player está ligado no Home Assistant
    if base_url and api_key:
        try:
            headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
            async with httpx.AsyncClient(timeout=2.0) as client:
                await client.post(
                    f"{base_url}/api/services/media_player/turn_on",
                    headers=headers,
                    json={"entity_id": norm_entity_id},
                )
        except Exception:
            pass

    # ===================================================================
    # ESTRATÉGIA A: GOOGLE HOME MINI (Dispositivo de Áudio)
    # ===================================================================
    if is_google_home:
        # 1. Tentativa via Music Assistant (MASS) caso a integração esteja ativa no HA
        if base_url and api_key:
            headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
            for srv_domain in ["mass", "music_assistant"]:
                url_ma = f"{base_url}/api/services/{srv_domain}/play_media"
                data_ma = {
                    "entity_id": norm_entity_id,
                    "media_id": media_content_id,
                }
                try:
                    async with httpx.AsyncClient(timeout=httpx.Timeout(2.5, connect=1.0)) as client:
                        resp_ma = await client.post(url_ma, headers=headers, json=data_ma)
                    if resp_ma.status_code == 200:
                        logger.bind(tag=TAG).info(f"Music Assistant ({srv_domain}) aceitou a reprodução de '{media_content_id}'")
                        return f"Reproduzindo '{media_content_id}' no {device_label} via Music Assistant (YouTube Music)."
                except Exception:
                    pass

        # 2. Extração de Áudio Puro do YouTube via yt-dlp + Node.js
        stream_url, title = await asyncio.to_thread(extract_youtube_audio_stream, media_content_id)
        if stream_url:
            track_name = title or media_content_id
            
            # 2.1 PRIORIDADE MÁXIMA: Direct Cast via pychromecast (sem intermediário HA, sem erro 500)
            direct_ok = await asyncio.to_thread(play_chromecast_audio_direct, target_ip, stream_url, track_name)
            if direct_ok:
                return f"Reproduzindo '{track_name}' no {device_label} com sucesso via áudio do YouTube."

            # 2.2 Fallback para HA media_player.play_media se direct cast falhar
            if base_url and api_key:
                headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
                fallback_url = f"{base_url}/api/services/media_player/play_media"
                fb_data = {
                    "entity_id": norm_entity_id,
                    "media_content_id": stream_url,
                    "media_content_type": "music",
                }
                try:
                    async with httpx.AsyncClient(timeout=httpx.Timeout(8.0, connect=3.0)) as client:
                        fb_res = await client.post(fallback_url, headers=headers, json=fb_data)
                    if fb_res.status_code == 200:
                        logger.bind(tag=TAG).info(f"Áudio do YouTube ({track_name}) enviado com sucesso ao Google Home via HA.")
                        return f"Reproduzindo '{track_name}' no {device_label} via áudio do YouTube."
                    else:
                        logger.bind(tag=TAG).warning(f"HA retornou {fb_res.status_code} ao tocar áudio no Google Home: {fb_res.text}")
                except Exception as err:
                    logger.bind(tag=TAG).warning(f"Erro ao enviar stream do YouTube ao Google Home via HA: {err}")

        # 3. Fallback: Rádio Online Brasileira (apenas se o YouTube não puder ser extraído)
        stream_url, station_name = await search_radio_stream(media_content_id)
        if stream_url:
            # Tenta Direct Cast da rádio primeiro
            direct_ok = await asyncio.to_thread(play_chromecast_audio_direct, target_ip, stream_url, station_name or "Rádio")
            if direct_ok:
                return f"Reproduzindo rádio '{station_name}' no {device_label}."
            
            # Se falhar, tenta via HA
            if base_url and api_key:
                headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
                fallback_url = f"{base_url}/api/services/media_player/play_media"
                fb_data = {
                    "entity_id": norm_entity_id,
                    "media_content_id": stream_url,
                    "media_content_type": "music",
                }
                try:
                    async with httpx.AsyncClient(timeout=httpx.Timeout(8.0, connect=3.0)) as client:
                        fb_res = await client.post(fallback_url, headers=headers, json=fb_data)
                    if fb_res.status_code == 200:
                        logger.bind(tag=TAG).info(f"Rádio '{station_name}' enviada ao Google Home via HA.")
                        return f"Reproduzindo rádio '{station_name}' no {device_label}."
                except Exception as err:
                    logger.bind(tag=TAG).warning(f"Erro ao enviar rádio ao Google Home: {err}")

        return f"Não foi possível iniciar a reprodução de áudio para '{media_content_id}' no {device_label}."

    # ===================================================================
    # ESTRATÉGIA B: TV / CHROMECAST VÍDEO
    # ===================================================================
    target_url = media_content_id
    video_id = None
    playlist_id = None
    is_youtube = False

    if not (media_content_id.startswith("http://") or media_content_id.startswith("https://") or media_content_id.startswith("spotify:")):
        vid, pid, yt_link = await search_youtube(media_content_id)
        if yt_link:
            target_url = yt_link
            video_id = vid
            playlist_id = pid
            is_youtube = True
            logger.bind(tag=TAG).info(
                f"Link do YouTube resolvido para TV '{media_content_id}': {target_url} (video_id={video_id}, playlist_id={playlist_id})"
            )
    elif "youtube.com" in media_content_id or "youtu.be" in media_content_id:
        is_youtube = True
        v_match = re.search(r"v=([a-zA-Z0-9_-]{11})", media_content_id)
        if not v_match:
            v_match = re.search(r"youtu\.be/([a-zA-Z0-9_-]{11})", media_content_id)
        if v_match:
            video_id = v_match.group(1)
        p_match = re.search(r"list=([a-zA-Z0-9_-]{10,})", media_content_id)
        if p_match:
            cand = p_match.group(1)
            if cand.startswith("PL") or cand.startswith("OLAK5uy_"):
                playlist_id = cand
        if not video_id and playlist_id:
            try:
                import yt_dlp
                import shutil
                import os
                node_path = shutil.which("node") or r"C:\Program Files\nodejs\node.exe"
                js_runtimes = {'node': {'path': node_path}} if (node_path and os.path.exists(node_path)) else {'node': {}}
                with yt_dlp.YoutubeDL({'quiet': True, 'no_warnings': True, 'skip_download': True, 'extract_flat': True, 'js_runtimes': js_runtimes}) as ydl:
                    pl_info = ydl.extract_info(media_content_id, download=False)
                    if pl_info and 'entries' in pl_info and pl_info['entries']:
                        cand_id = pl_info['entries'][0].get('id')
                        if cand_id:
                            video_id = cand_id
            except Exception as ex:
                logger.bind(tag=TAG).debug(f"Falha ao extrair primeiro vídeo da playlist: {ex}")

    # 1. Cast direto via pychromecast (YouTube App na TV)
    if is_youtube and (video_id or playlist_id):
        cast_ok = await asyncio.to_thread(play_chromecast_direct, norm_entity_id, video_id, playlist_id)
        if cast_ok:
            return f"Reproduzindo '{media_content_id}' na {device_label} ({norm_entity_id}) via Cast."

    # 2. Caso falhe, tenta Music Assistant (para TV)
    if base_url and api_key:
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        for srv_domain in ["mass", "music_assistant"]:
            url_ma = f"{base_url}/api/services/{srv_domain}/play_media"
            data_ma = {"entity_id": norm_entity_id, "media_id": target_url}
            try:
                async with httpx.AsyncClient(timeout=httpx.Timeout(3.0, connect=1.5)) as client:
                    resp_ma = await client.post(url_ma, headers=headers, json=data_ma)
                if resp_ma.status_code == 200:
                    return f"Reproduzindo '{media_content_id}' na {device_label} via Music Assistant."
            except Exception:
                pass

    # 3. Fallback genérico via media_player.play_media do Home Assistant
    if not base_url or not api_key:
        return f"Não foi possível conectar ao dispositivo {device_label} ({norm_entity_id})."
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    fallback_url = f"{base_url}/api/services/media_player/play_media"
    content_types = ["cast", "music", "video"] if is_youtube else ["music", "video"]
    for ct in content_types:
        payload = {
            "entity_id": norm_entity_id,
            "media_content_id": target_url,
            "media_content_type": ct,
        }
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(5.0, connect=2.0)) as client:
                fb_res = await client.post(fallback_url, headers=headers, json=payload)
            if fb_res.status_code == 200:
                logger.bind(tag=TAG).info(f"Mídia enviada à TV com tipo '{ct}'.")
                return f"Reproduzindo '{media_content_id}' na {device_label} ({norm_entity_id})."
        except Exception as err:
            logger.bind(tag=TAG).warning(f"Tentativa com tipo {ct} falhou: {err}")

    return f"Não foi possível reproduzir a mídia na {device_label} ({norm_entity_id})."
