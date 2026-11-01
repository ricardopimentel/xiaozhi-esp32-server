import os
import uuid
import aiohttp
from datetime import datetime
from config.logger import setup_logging
from core.providers.tts.base import TTSProviderBase

TAG = __name__
logger = setup_logging()

class TTSProvider(TTSProviderBase):
    TTS_PARAM_CONFIG = [
        ("ttsRate", "rate", -50, 100, 0, int),
        ("ttsPitch", "pitch", -50, 50, 0, int),
    ]

    def __init__(self, config, delete_audio_file):
        super().__init__(config, delete_audio_file)
        self.api_key = config.get("api_key", "").strip()
        self.region = config.get("region", "eastus").strip()
        self.voice = config.get("voice", "pt-BR-AntonioNeural").strip()
        self.rate = config.get("rate", "0")
        self.pitch = config.get("pitch", "0")
        self.audio_file_type = config.get("format", "mp3")
        self.output_file = config.get("output_dir", "tmp/")

    def generate_filename(self, extension=".mp3"):
        return os.path.join(
            self.output_file,
            f"tts-{datetime.now().date()}@{uuid.uuid4().hex}{extension}",
        )

    def _build_ssml(self, text: str) -> str:
        # Extrai idioma base (ex: pt-BR ou en-US)
        lang = "pt-BR"
        if "-" in self.voice:
            parts = self.voice.split("-")
            lang = f"{parts[0]}-{parts[1]}"

        # Formata rate e pitch
        rate_val = int(self.rate) if str(self.rate).replace("-", "").isdigit() else 0
        pitch_val = int(self.pitch) if str(self.pitch).replace("-", "").isdigit() else 0

        rate_str = f"{rate_val:+}%"
        pitch_str = f"{pitch_val:+}Hz"

        # Se for voz multilíngue não nativa pt-BR, forçamos <lang xml:lang="pt-BR">
        # No Azure oficial, isso trava a pronúncia 100% no português brasileiro!
        inner_content = text
        if not self.voice.startswith("pt-BR"):
            inner_content = f'<lang xml:lang="pt-BR">{text}</lang>'

        ssml = (
            f"<speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' "
            f"xmlns:mstts='https://www.w3.org/2001/mstts' xml:lang='{lang}'>"
            f"<voice name='{self.voice}'>"
            f"<prosody rate='{rate_str}' pitch='{pitch_str}'>"
            f"{inner_content}"
            f"</prosody></voice></speak>"
        )
        return ssml

    async def text_to_speak(self, text, output_file):
        if not self.api_key or "你的" in self.api_key:
            raise ValueError("Chave de API do Azure Speech não configurada.")

        endpoint = f"https://{self.region}.tts.speech.microsoft.com/cognitiveservices/v1"
        headers = {
            "Ocp-Apim-Subscription-Key": self.api_key,
            "Content-Type": "application/ssml+xml",
            "X-Microsoft-OutputFormat": "audio-24khz-48kbitrate-mono-mp3",
            "User-Agent": "XiaozhiServer-AzureTTS",
        }

        ssml = self._build_ssml(text)

        async with aiohttp.ClientSession() as session:
            async with session.post(endpoint, headers=headers, data=ssml.encode("utf-8"), timeout=self.tts_timeout) as resp:
                if resp.status != 200:
                    err_txt = await resp.text()
                    logger.bind(tag=TAG).error(f"Azure Speech TTS erro HTTP {resp.status}: {err_txt}")
                    raise Exception(f"Azure TTS HTTP {resp.status}: {err_txt}")

                audio_data = await resp.read()
                if output_file:
                    os.makedirs(os.path.dirname(output_file), exist_ok=True)
                    with open(output_file, "wb") as f:
                        f.write(audio_data)
                    return None
                else:
                    return audio_data
