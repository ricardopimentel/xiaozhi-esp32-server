import os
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
USER_AGENT = "XiaoZhiCompanionBot/1.0 (https://github.com/ricardopimentel/RoboArduinoMega)"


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

    async def search_wikipedia_image_and_summary(self, query: str) -> Optional[Dict[str, Any]]:
        """Pesquisa na Wikipedia e retorna resumo + imagem em alta qualidade."""
        headers = {"User-Agent": USER_AGENT}
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True, headers=headers) as client:
            search_url = (
                f"https://pt.wikipedia.org/w/api.php?action=query&generator=search&"
                f"gsrsearch={urllib.parse.quote(query)}&gsrlimit=1&prop=pageimages|extracts&"
                f"piprop=original|thumbnail&pithumbsize=600&exintro=1&explaintext=1&exchars=300&format=json"
            )
            try:
                r = await client.get(search_url)
                if r.status_code == 200:
                    pages = r.json().get("query", {}).get("pages", {})
                    for _, pdata in pages.items():
                        title = pdata.get("title")
                        extract = pdata.get("extract", "")
                        img_url = pdata.get("original", {}).get("source") or pdata.get("thumbnail", {}).get("source")
                        if img_url:
                            return {
                                "source": "wikipedia",
                                "title": title,
                                "extract": extract,
                                "image_url": img_url,
                            }
            except Exception as e:
                logger.bind(tag=TAG).debug(f"Erro na busca Wikipedia para '{query}': {e}")
        return None

    async def search_wikimedia_commons(self, query: str) -> Optional[Dict[str, Any]]:
        """Pesquisa fotográfica ampla no Wikimedia Commons."""
        headers = {"User-Agent": USER_AGENT}
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True, headers=headers) as client:
            url = (
                f"https://commons.wikimedia.org/w/api.php?action=query&generator=search&"
                f"gsrnamespace=6&gsrsearch={urllib.parse.quote(query)}&gsrlimit=3&"
                f"prop=imageinfo&iiprop=url|size&iiurlwidth=600&format=json"
            )
            try:
                r = await client.get(url)
                if r.status_code == 200:
                    pages = r.json().get("query", {}).get("pages", {})
                    for _, pdata in pages.items():
                        title = pdata.get("title", "").replace("File:", "").split(".")[0]
                        info = pdata.get("imageinfo", [{}])[0]
                        thumb = info.get("thumburl") or info.get("url")
                        if thumb:
                            return {
                                "source": "wikimedia",
                                "title": title,
                                "extract": "",
                                "image_url": thumb,
                            }
            except Exception as e:
                logger.bind(tag=TAG).debug(f"Erro na busca Wikimedia Commons para '{query}': {e}")
        return None

    async def search_image(self, query: str) -> Optional[Dict[str, Any]]:
        """Pesquisa imagem em múltiplas fontes com fallback robusto."""
        # 1. Tenta Wikipedia (traz imagem e contexto)
        res = await self.search_wikipedia_image_and_summary(query)
        if res and res.get("image_url"):
            processed = await self.process_image_url(res["image_url"], title=res.get("title") or query)
            if processed:
                processed["extract"] = res.get("extract", "")
                self.add_to_history(processed)
                return processed

        # 2. Tenta Wikimedia Commons
        res2 = await self.search_wikimedia_commons(query)
        if res2 and res2.get("image_url"):
            processed = await self.process_image_url(res2["image_url"], title=res2.get("title") or query)
            if processed:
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

    async def process_gif_url(self, raw_url: str, title: str = "", mp4_url: str = "", target_w: int = 160, target_h: int = 160) -> Optional[Dict[str, Any]]:
        """Baixa e otimiza o GIF animado."""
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
                im = Image.open(io.BytesIO(gif_bytes))
                frames = []
                durations = []
                for i, frame in enumerate(ImageSequence.Iterator(im)):
                    if i >= 16:
                        break
                    durations.append(frame.info.get("duration", 100))
                    f_rgb = frame.convert("RGBA")
                    f_rgb.thumbnail((target_w, target_h), Image.Resampling.LANCZOS)
                    frames.append(f_rgb)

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


def get_media_service(data_dir: str = None) -> MediaService:
    return MediaService.get_instance(data_dir)
