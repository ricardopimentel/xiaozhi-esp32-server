import os
import wave
import uuid
import numpy as np
from datetime import datetime
from config.logger import setup_logging
from core.providers.tts.base import TTSProviderBase

TAG = __name__
logger = setup_logging()

# Cache global do modelo carregado em memória para não recarregar a cada frase
_CACHED_TTS_INSTANCES = {}

class TTSProvider(TTSProviderBase):
    TTS_PARAM_CONFIG = [
        ("ttsSpeed", "speed", 0.5, 2.0, 1.0, float),
    ]

    MODELS_DIR = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "..", "..", "data", "tts_models")
    )

    # Catálogo de modelos Piper PT-BR suportados
    VOICE_CATALOG = {
        "faber": {
            "folder": "vits-piper-pt_BR-faber-medium",
            "model_file": "pt_BR-faber-medium.onnx",
            "json_file": "pt_BR-faber-medium.onnx.json",
        },
        "cadu": {
            "folder": "vits-piper-pt_BR-cadu-medium",
            "model_file": "pt_BR-cadu-medium.onnx",
            "json_file": "pt_BR-cadu-medium.onnx.json",
        },
        "edresson": {
            "folder": "vits-piper-pt_BR-edresson-low",
            "model_file": "pt_BR-edresson-low.onnx",
            "json_file": "pt_BR-edresson-low.onnx.json",
        },
        "jeff": {
            "folder": "vits-piper-pt_BR-jeff-medium",
            "model_file": "pt_BR-jeff-medium.onnx",
            "json_file": "pt_BR-jeff-medium.onnx.json",
        },
    }

    def __init__(self, config, delete_audio_file):
        super().__init__(config, delete_audio_file)
        raw_voice = config.get("voice", "faber")
        # Normalizar nome da voz
        self.voice_key = "faber"
        for k in self.VOICE_CATALOG.keys():
            if k in raw_voice.lower():
                self.voice_key = k
                break

        self.audio_file_type = config.get("format", "wav")
        self.speed = float(config.get("speed", 1.0))
        self.output_file = config.get("output_dir", "tmp/")
        self._ensure_model_loaded()

    def _ensure_model_loaded(self):
        global _CACHED_TTS_INSTANCES
        if self.voice_key in _CACHED_TTS_INSTANCES:
            self.tts = _CACHED_TTS_INSTANCES[self.voice_key]
            return

        import sherpa_onnx

        meta = self.VOICE_CATALOG.get(self.voice_key, self.VOICE_CATALOG["faber"])
        folder_path = os.path.join(self.MODELS_DIR, meta["folder"])
        model_path = os.path.join(folder_path, meta["model_file"])
        tokens_path = os.path.join(folder_path, "tokens.txt")
        data_dir = os.path.join(folder_path, "espeak-ng-data")

        if not os.path.exists(model_path):
            raise FileNotFoundError(f"Modelo Piper não encontrado em: {model_path}")

        tts_config = sherpa_onnx.OfflineTtsConfig(
            model=sherpa_onnx.OfflineTtsModelConfig(
                vits=sherpa_onnx.OfflineTtsVitsModelConfig(
                    model=model_path,
                    tokens=tokens_path,
                    data_dir=data_dir,
                ),
                num_threads=2,
                provider="cpu",
                debug=0,
            )
        )
        logger.bind(tag=TAG).info(f"Carregando modelo Piper TTS local ({self.voice_key})...")
        tts_instance = sherpa_onnx.OfflineTts(tts_config)
        _CACHED_TTS_INSTANCES[self.voice_key] = tts_instance
        self.tts = tts_instance

    def generate_filename(self, extension=".wav"):
        return os.path.join(
            self.output_file,
            f"tts-{datetime.now().date()}@{uuid.uuid4().hex}{extension}",
        )

    async def text_to_speak(self, text, output_file):
        try:
            # Síntese offline de alta velocidade
            audio = self.tts.generate(text, sid=0, speed=self.speed)
            sample_rate = self.tts.sample_rate

            # Converter float32 [-1.0, 1.0] em PCM int16
            samples_arr = np.array(audio.samples, dtype=np.float32)
            # Clip para evitar clipping
            samples_arr = np.clip(samples_arr, -1.0, 1.0)
            int16_samples = (samples_arr * 32767.0).astype(np.int16)
            pcm_bytes = int16_samples.tobytes()

            if output_file:
                os.makedirs(os.path.dirname(output_file), exist_ok=True)
                with wave.open(output_file, "wb") as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)
                    wf.setframerate(sample_rate)
                    wf.writeframes(pcm_bytes)
                return None
            else:
                import io
                buf = io.BytesIO()
                with wave.open(buf, "wb") as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)
                    wf.setframerate(sample_rate)
                    wf.writeframes(pcm_bytes)
                return buf.getvalue()

        except Exception as e:
            logger.bind(tag=TAG).error(f"Erro na síntese Piper TTS ({self.voice_key}): {e}")
            raise e
