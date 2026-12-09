import os

import re

import hashlib

import json

import time

import asyncio

import urllib.parse

from typing import Dict, Any, List, Optional

from config.logger import setup_logging



TAG = "MediaService"

logger = setup_logging()



# Tenta importar Pillow

try:

    from PIL import Image, ImageOps, ImageSequence

    HAS_PIL = True

except ImportError:

    HAS_PIL = False

    logger.bind(tag=TAG).warning("Pillow não instalado. Otimização de imagens usará modo cru.")



import httpx



GIPHY_API_KEY = "GlVGYHkr3WSBnllca54iNt0yFbjz7L65"

USER_AGENT = "XiaoZhiRobotAssistant/1.0 (contact: ricardo.pimentel@gmail.com; https://github.com/ricardopimentel/RoboArduinoMega) httpx/0.28"





class MediaService:

    _instance = None



    def __init__(self, data_dir: str):

        self.data_dir = data_dir

        self.media_dir = os.path.join(self.data_dir, "media_cache")

        os.makedirs(self.media_dir, exist_ok=True)

        self.history_file = os.path.join(self.data_dir, "media_history.json")

        self.history: List[Dict[str, Any]] = self._load_history()



    @classmethod

    def get_instance(cls, data_dir: str = None) -> "MediaService":

        if cls._instance is None:

            if data_dir is None:

                from config.config_loader import get_project_dir

                data_dir = os.path.join(get_project_dir(), "data")

            cls._instance = cls(data_dir)

        return cls._instance



    def _load_history(self) -> List[Dict[str, Any]]:

        if os.path.exists(self.history_file):

            try:

                with open(self.history_file, "r", encoding="utf-8") as f:

                    return json.load(f)

            except Exception:

                return []

        return []



    def _save_history(self):

        try:

            with open(self.history_file, "w", encoding="utf-8") as f:

                json.dump(self.history[:50], f, ensure_ascii=False, indent=2)

        except Exception as e:

            logger.bind(tag=TAG).warning(f"Erro ao salvar histórico de mídia: {e}")



    def add_to_history(self, item: Dict[str, Any]):

        if self.history and self.history[0].get("url") == item.get("url"):

            return

        item["timestamp"] = int(time.time())

        self.history.insert(0, item)

        if len(self.history) > 50:

            self.history = self.history[:50]

        self._save_history()



    def get_recent_history(self, limit: int = 15) -> List[Dict[str, Any]]:

        return self.history[:limit]



    def clean_query(self, query: str) -> str:

        """Limpa prefixos comuns de conversação em pedidos de imagens."""

        q = re.sub(r'^(me\s+)?(mostra|mostre|veja|pesquisa|pesquise|coloque|quero\s+ver)\s+', '', query, flags=re.IGNORECASE)

        q = re.sub(r'^(uma\s+|um\s+)?(foto|imagem|desenho|ilustracao|ilustração|figura)\s+(de\s+|do\s+|da\s+|dum\s+|duma\s+|de\s+um\s+|de\s+uma\s+)?', '', q, flags=re.IGNORECASE)

        q = re.sub(r'^(como\s+é\s+(o\s+|a\s+|um\s+|uma\s+)?|o\s+que\s+é\s+(o\s+|a\s+|um\s+|uma\s+)?)', '', q, flags=re.IGNORECASE)

        return q.strip() or query



    async def translate_to_en(self, text: str) -> str:

        """Traduz termo para inglês para pesquisa ampla e precisa de fotos no Wikimedia Commons."""

        clean_q = self.clean_query(text)

        url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=en&dt=t&q={urllib.parse.quote(clean_q)}"

        headers = {"User-Agent": USER_AGENT}

        try:

            async with httpx.AsyncClient(timeout=4.0, headers=headers) as client:

                r = await client.get(url)

                if r.status_code == 200:

                    data = r.json()

                    trans = data[0][0][0]

                    if trans and isinstance(trans, str):

                        return trans.strip()

        except Exception as e:

            logger.bind(tag=TAG).debug(f"Erro na tradução para '{clean_q}': {e}")

        return clean_q



    def is_valid_photo(self, title: str, url: str, mime: str = "") -> bool:

        """Verifica se o resultado é uma foto/imagem bitmap real e descarta SVGs, logos, mapas e ícones."""

        if not url or not url.startswith("http"):

            return False

        lower = f"{url} {title}".lower()

        if lower.endswith(".svg") or ".svg" in lower or "svg" in mime.lower():

            return False

        if any(lower.endswith(ext) for ext in [".pdf", ".djvu", ".tif", ".tiff"]):

            return False

        bad_terms = [

            "logo", "icon", "flag", "coat of arms", "brasão", "brasao", "bandeira",

            "map", "mapa", "chart", "diagram", "stamp", "selo", "coin", "moeda",

            "currency", "symbol", "símbolo", "simbolo", "insignia", "insígnia"

        ]

        if any(b in lower for b in bad_terms):

            return False

        return True



    async def search_wikimedia_commons(self, query: str, limit: int = 8) -> Optional[Dict[str, Any]]:

        """Pesquisa fotográfica no Wikimedia Commons com filtro estrito de fotos de alta resolução."""

        headers = {"User-Agent": USER_AGENT}

        search_q = f"filetype:bitmap {query}"

        url = (

            f"https://commons.wikimedia.org/w/api.php?action=query&format=json&"

            f"generator=search&gsrsearch={urllib.parse.quote(search_q)}&gsrnamespace=6&gsrlimit={limit}&"

            f"prop=imageinfo&iiprop=url|size|mime&iiurlwidth=600"

        )

        try:

            async with httpx.AsyncClient(headers=headers, timeout=6.0, follow_redirects=True) as client:

                r = await client.get(url)

                if r.status_code == 200:

                    pages = r.json().get("query", {}).get("pages", {})

                    for _, p in pages.items():

                        title = p.get("title", "").replace("File:", "").split(".")[0]

                        info_list = p.get("imageinfo", [])

                        if not info_list:

                            continue

                        info = info_list[0]

                        thumb = info.get("thumburl") or info.get("url")

                        mime = info.get("mime", "")

                        if self.is_valid_photo(title, thumb, mime):

                            return {

                                "source": "wikimedia",

                                "title": title,

                                "extract": "",

                                "image_url": thumb,

                            }

        except Exception as e:

            logger.bind(tag=TAG).debug(f"Erro na busca Wikimedia Commons para '{query}': {e}")

        return None



    async def search_wikipedia_rest(self, query: str) -> Optional[Dict[str, Any]]:

        """Busca página exata e resumo na Wikipedia em português via REST API."""

        headers = {"User-Agent": USER_AGENT}

        clean_q = self.clean_query(query)

        url = f"https://pt.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(clean_q)}"

        try:

            async with httpx.AsyncClient(headers=headers, timeout=5.0, follow_redirects=True) as client:

                r = await client.get(url)

                if r.status_code == 200:

                    data = r.json()

                    thumb = data.get("originalimage", {}).get("source") or data.get("thumbnail", {}).get("source")

                    title = data.get("title") or clean_q

                    extract = data.get("extract", "")

                    if thumb and self.is_valid_photo(title, thumb):

                        return {

                            "source": "wikipedia",

                            "title": title,

                            "extract": extract,

                            "image_url": thumb,

                        }

        except Exception as e:

            logger.bind(tag=TAG).debug(f"Erro na busca Wikipedia REST para '{clean_q}': {e}")

        return None



    async def search_image(self, query: str) -> Optional[Dict[str, Any]]:

        """Pesquisa imagem em múltiplas fontes com tradução inteligente e fallback robusto."""

        clean_q = self.clean_query(query)



        # 1. Tenta traduzir para inglês e buscar no Wikimedia Commons (melhor cobertura e precisão fotográfica)

        en_q = await self.translate_to_en(clean_q)

        if en_q and en_q.lower() != clean_q.lower():

            logger.bind(tag=TAG).info(f"Buscando Wikimedia Commons (EN): '{en_q}'")

            res = await self.search_wikimedia_commons(en_q)

            if res and res.get("image_url"):

                processed = await self.process_image_url(res["image_url"], title=clean_q)

                if processed:

                    self.add_to_history(processed)

                    return processed



        # 2. Busca no Wikimedia Commons com termo original (ideal para termos locais, figuras brasileiras e cidades)

        logger.bind(tag=TAG).info(f"Buscando Wikimedia Commons (Original): '{clean_q}'")

        res = await self.search_wikimedia_commons(clean_q)

        if res and res.get("image_url"):

            processed = await self.process_image_url(res["image_url"], title=res.get("title") or clean_q)

            if processed:

                self.add_to_history(processed)

                return processed



        # 3. Fallback: Wikipedia REST API (artigo enciclopédico exato em português)

        logger.bind(tag=TAG).info(f"Buscando Wikipedia REST (PT): '{clean_q}'")

        res = await self.search_wikipedia_rest(clean_q)

        if res and res.get("image_url"):

            processed = await self.process_image_url(res["image_url"], title=res.get("title") or clean_q)

            if processed:

                processed["extract"] = res.get("extract", "")

                self.add_to_history(processed)

                return processed



        return None



    async def search_giphy(self, tag: str) -> Optional[Dict[str, Any]]:

        """Pesquisa GIF animado no Giphy por palavras-chave/humor."""

        headers = {"User-Agent": USER_AGENT}

        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True, headers=headers) as client:

            url = "https://api.giphy.com/v1/gifs/search"

            params = {

                "api_key": GIPHY_API_KEY,

                "q": tag,

                "limit": 5,

                "rating": "g",

            }

            try:

                r = await client.get(url, params=params)

                if r.status_code == 200:

                    data = r.json().get("data", [])

                    if data:

                        item = data[0]

                        images = item.get("images", {})

                        gif_url = (

                            images.get("fixed_height_small", {}).get("url")

                            or images.get("fixed_height", {}).get("url")

                            or images.get("original", {}).get("url")

                        )

                        mp4_url = (

                            images.get("fixed_height", {}).get("mp4")

                            or images.get("original", {}).get("mp4")

                        )

                        title = item.get("title") or tag



                        processed = await self.process_gif_url(gif_url, title=title, mp4_url=mp4_url)

                        if processed:

                            self.add_to_history(processed)

                            return processed

            except Exception as e:

                logger.bind(tag=TAG).warning(f"Erro ao buscar Giphy para '{tag}': {e}")

        return None



    async def process_image_url(self, raw_url: str, title: str = "", target_w: int = 256, target_h: int = 256) -> Optional[Dict[str, Any]]:

        """Baixa e redimensiona a imagem para o tamanho do display LCD."""

        headers = {"User-Agent": USER_AGENT}

        try:

            async with httpx.AsyncClient(timeout=15.0, follow_redirects=True, headers=headers) as client:

                r = await client.get(raw_url)

                if r.status_code != 200:

                    return None

                img_bytes = r.content



            h = hashlib.md5(img_bytes).hexdigest()[:12]

            filename = f"img_{h}.jpg"

            dest_path = os.path.join(self.media_dir, filename)



            if HAS_PIL:

                import io

                img = Image.open(io.BytesIO(img_bytes))

                if img.mode in ("RGBA", "P"):

                    img = img.convert("RGB")

                img.thumbnail((target_w, target_h), Image.Resampling.LANCZOS)

                img.save(dest_path, "JPEG", quality=85, optimize=True)

                final_w, final_h = img.size

            else:

                with open(dest_path, "wb") as f:

                    f.write(img_bytes)

                final_w, final_h = target_w, target_h



            return {

                "media_type": "image",

                "id": h,

                "title": title or "Imagem da Web",

                "filename": filename,

                "local_path": dest_path,

                "url": f"/api/companion/media/view/{filename}",

                "original_url": raw_url,

                "width": final_w,

                "height": final_h,

            }

        except Exception as e:

            logger.bind(tag=TAG).error(f"Erro ao processar imagem de '{raw_url}': {e}")

            return None



    async def process_gif_url(self, raw_url: str, title: str = "", mp4_url: str = "", target_w: int = 240, target_h: int = 240) -> Optional[Dict[str, Any]]:

        """Baixa e otimiza o GIF animado para preencher a tela inteira (240x240) do visor LCD."""

        headers = {"User-Agent": USER_AGENT}

        try:

            async with httpx.AsyncClient(timeout=15.0, follow_redirects=True, headers=headers) as client:

                r = await client.get(raw_url)

                if r.status_code != 200:

                    return None

                gif_bytes = r.content



            h = hashlib.md5(gif_bytes).hexdigest()[:12]

            filename = f"gif_{h}.gif"

            dest_path = os.path.join(self.media_dir, filename)



            if HAS_PIL:

                import io

                from PIL import ImageOps

                im = Image.open(io.BytesIO(gif_bytes))

                all_raw_frames = [f.copy() for f in ImageSequence.Iterator(im)]
                total_frames = len(all_raw_frames)

                # Amostragem inteligente para fluidez em 20 FPS (50ms por frame)
                # Mantém no máximo 24 frames para não sobrecarregar memória da PSRAM do ESP32
                max_target_frames = 24
                if total_frames > max_target_frames:
                    step = total_frames / float(max_target_frames)
                    selected_indices = [int(i * step) for i in range(max_target_frames)]
                    chosen_frames = [all_raw_frames[idx] for idx in selected_indices if idx < total_frames]
                else:
                    chosen_frames = all_raw_frames

                frames = []
                durations = []

                for frame in chosen_frames:
                    # 50ms = 20 FPS para renderização suave e acelerada no LCD
                    durations.append(50)
                    f_rgb = frame.convert("RGB")
                    f_fit = ImageOps.fit(f_rgb, (target_w, target_h), Image.Resampling.BILINEAR)
                    # Quantização com 128 cores: reduz blocos LZW e acelera descompressão no gifdec do ESP32
                    f_quant = f_fit.quantize(colors=128, method=Image.Quantize.MEDIANCUT)
                    frames.append(f_quant)

                if frames:

                    frames[0].save(

                        dest_path,

                        save_all=True,

                        append_images=frames[1:],

                        loop=0,

                        duration=durations,

                        optimize=True,

                    )

                else:

                    with open(dest_path, "wb") as f:

                        f.write(gif_bytes)

            else:

                with open(dest_path, "wb") as f:

                    f.write(gif_bytes)



            return {

                "media_type": "gif",

                "id": h,

                "title": title or "GIF Animado",

                "filename": filename,

                "local_path": dest_path,

                "url": f"/api/companion/media/gif/{filename}",

                "original_url": raw_url,

                "mp4_url": mp4_url,

                "width": target_w,

                "height": target_h,

            }

        except Exception as e:

            logger.bind(tag=TAG).error(f"Erro ao processar GIF de '{raw_url}': {e}")

            return None





    def process_image_bytes(self, img_bytes: bytes, title: str = "", target_w: int = 240, target_h: int = 240, prefix: str = "img") -> Optional[Dict[str, Any]]:
        """Otimiza bytes de imagem e salva no formato adequado para o display LCD."""
        try:
            if not img_bytes or len(img_bytes) < 100:
                return None
            h = hashlib.md5(img_bytes).hexdigest()[:12]
            filename = f"{prefix}_{h}.jpg"
            dest_path = os.path.join(self.media_dir, filename)

            if HAS_PIL:
                import io
                img = Image.open(io.BytesIO(img_bytes))
                if img.mode in ("RGBA", "P"):
                    img = img.convert("RGB")
                img.thumbnail((target_w, target_h), Image.Resampling.LANCZOS)
                img.save(dest_path, "JPEG", quality=85, optimize=True)
                final_w, final_h = img.size
            else:
                with open(dest_path, "wb") as f:
                    f.write(img_bytes)
                final_w, final_h = target_w, target_h

            return {
                "media_type": "image",
                "id": h,
                "title": title or "Câmera ao Vivo",
                "filename": filename,
                "local_path": dest_path,
                "url": f"/api/companion/media/view/{filename}",
                "width": final_w,
                "height": final_h,
            }
        except Exception as e:
            logger.bind(tag=TAG).error(f"Erro ao processar bytes de imagem: {e}")
            return None

    async def capture_home_assistant_camera(self, entity_id: str, title: str = "", target_w: int = 240, target_h: int = 240) -> Optional[Dict[str, Any]]:
        """Obtém um frame estático ou extrai do stream de uma câmera do Home Assistant de forma híbrida e resiliente."""
        try:
            from core.companion.companion_service import get_companion_service
            import subprocess
            cs = get_companion_service()
            base_url, api_key = cs.get_ha_credentials()
            if not base_url or not api_key:
                logger.bind(tag=TAG).warning("Home Assistant não configurado para captura de câmera.")
                return None

            clean_entity = entity_id if entity_id.startswith("camera.") else f"camera.{entity_id}"

            # Captura de frame em tempo real via stream HLS + FFmpeg (compatível com RTSP/HEVC/H.264)
            logger.bind(tag=TAG).info(f"Iniciando captura via stream HLS + FFmpeg para {clean_entity}...")
            import websockets
            import shutil
            ffmpeg_bin = r"C:\Users\ifto\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0.2-full_build\bin\ffmpeg.exe"
            if not os.path.exists(ffmpeg_bin):
                ffmpeg_bin = shutil.which("ffmpeg") or "ffmpeg"

            ws_url = base_url.replace("http://", "ws://").replace("https://", "wss://") + "/api/websocket"
            hls_url = None

            async with websockets.connect(ws_url, ping_interval=10, ping_timeout=10) as ws:
                await ws.recv() # auth_required
                await ws.send(json.dumps({"type": "auth", "access_token": api_key}))
                auth_res = json.loads(await ws.recv())
                if auth_res.get("type") == "auth_ok":
                    await ws.send(json.dumps({"id": 1, "type": "camera/stream", "entity_id": clean_entity}))
                    res = json.loads(await ws.recv())
                    if res.get("success") and res.get("result", {}).get("url"):
                        hls_url = f"{base_url}{res['result']['url']}"

                if not hls_url:
                    logger.bind(tag=TAG).warning(f"Não foi possível obter URL de stream HLS para {clean_entity}.")
                    return None

                try:
                    import socket
                    if "homeassistant.local" in hls_url:
                        ha_ip = socket.gethostbyname("homeassistant.local")
                        if ha_ip:
                            hls_url = hls_url.replace("homeassistant.local", ha_ip)
                except Exception:
                    pass

                temp_out = os.path.normpath(os.path.join(self.media_dir, f"tmp_{int(time.time()*1000)}.jpg"))
                cmd = [
                    ffmpeg_bin, "-y", "-nostdin",
                    "-loglevel", "fatal",
                    "-headers", f"Authorization: Bearer {api_key}\r\n",
                    "-i", hls_url,
                    "-vframes", "1",
                    "-q:v", "2",
                    temp_out
                ]

                proc = await asyncio.create_subprocess_exec(
                    *cmd,
                    stdin=asyncio.subprocess.DEVNULL,
                    stdout=asyncio.subprocess.DEVNULL,
                    stderr=asyncio.subprocess.DEVNULL
                )
                try:
                    await asyncio.wait_for(proc.wait(), timeout=30.0)
                except asyncio.TimeoutError:
                    proc.kill()
                    logger.bind(tag=TAG).warning(f"FFmpeg excedeu timeout de 30s para {clean_entity}")

                if proc.returncode == 0 and os.path.exists(temp_out) and os.path.getsize(temp_out) > 500:
                    with open(temp_out, "rb") as f:
                        captured_bytes = f.read()
                    try:
                        os.remove(temp_out)
                    except Exception:
                        pass
                    processed = self.process_image_bytes(captured_bytes, title=title or clean_entity, target_w=target_w, target_h=target_h, prefix="cam")
                    if processed:
                        self.add_to_history(processed)
                        return processed
                else:
                    logger.bind(tag=TAG).warning(f"FFmpeg falhou ao capturar frame de {clean_entity} (código {proc.returncode})")

        except Exception as e:
            logger.bind(tag=TAG).error(f"Erro em capture_home_assistant_camera: {e}")

        return None


    async def capture_rtsp_camera_frame(
        self,
        rtsp_url: str,
        title: str = "",
        target_w: int = 240,
        target_h: int = 240,
        timeout_sec: float = 6.0,
    ) -> Optional[Dict[str, Any]]:
        """Captura um frame estático diretamente do fluxo RTSP via FFmpeg com ultra-baixa latência (<100ms)."""
        try:
            import shutil
            ffmpeg_bin = r"C:\Users\ifto\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0.2-full_build\bin\ffmpeg.exe"
            if not os.path.exists(ffmpeg_bin):
                ffmpeg_bin = shutil.which("ffmpeg") or "ffmpeg"

            temp_out = os.path.normpath(os.path.join(self.media_dir, f"tmp_rtsp_{int(time.time()*1000)}.jpg"))

            cmd = [
                ffmpeg_bin, "-y", "-nostdin",
                "-loglevel", "error",
                "-timeout", "5000000",
                "-i", rtsp_url,
                "-frames:v", "1",
                "-vf", f"scale={target_w}:{target_h}:force_original_aspect_ratio=decrease,pad={target_w}:{target_h}:(ow-iw)/2:(oh-ih)/2:black",
                "-q:v", "2",
                "-update", "1",
                temp_out,
            ]

            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
            try:
                await asyncio.wait_for(proc.wait(), timeout=timeout_sec)
            except asyncio.TimeoutError:
                try:
                    proc.kill()
                except Exception:
                    pass
                logger.bind(tag=TAG).warning(f"FFmpeg RTSP excedeu timeout de {timeout_sec}s para '{title}'")
                return None

            if proc.returncode == 0 and os.path.exists(temp_out) and os.path.getsize(temp_out) > 500:
                with open(temp_out, "rb") as f:
                    captured_bytes = f.read()
                try:
                    os.remove(temp_out)
                except Exception:
                    pass
                processed = self.process_image_bytes(
                    captured_bytes,
                    title=title or "Câmera de Segurança",
                    target_w=target_w,
                    target_h=target_h,
                    prefix="cam_rtsp",
                )
                if processed:
                    self.add_to_history(processed)
                    return processed
            else:
                logger.bind(tag=TAG).warning(f"FFmpeg RTSP falhou para '{title}' (código {proc.returncode})")
        except Exception as e:
            logger.bind(tag=TAG).error(f"Erro em capture_rtsp_camera_frame: {e}")

        return None


def get_media_service(data_dir: str = None) -> MediaService:

    return MediaService.get_instance(data_dir)

