import os
import io
import time
import json
import uuid
import wave
import numpy as np
import sherpa_onnx
import threading
from config.logger import setup_logging
from config.config_loader import get_project_dir

TAG = "SpeakerService"
logger = setup_logging()

class SpeakerService:
    def __init__(self, data_dir: str):
        self.data_dir = data_dir
        self.recordings_dir = os.path.join(self.data_dir, "recordings")
        os.makedirs(self.recordings_dir, exist_ok=True)
        
        self.speakers_file = os.path.join(self.data_dir, "speakers.json")
        self.recordings_index_file = os.path.join(self.data_dir, "recordings_index.json")
        
        self._extractor_lock = threading.Lock()
        self._file_lock = threading.Lock()
        self.similarity_threshold = 0.65  # Limiar ideal calibrado para o modelo neural CAM++
        self.margin_threshold = 0.05      # Margem de segurança sobre o segundo melhor locutor
        
        # Inicializa o extrator de embeddings neurais CAM++ (512-dim)
        model_path = os.path.join(get_project_dir(), "models", "speaker", "wespeaker_en_voxceleb_CAM++.onnx")
        if not os.path.exists(model_path):
            model_path = os.path.abspath("models/speaker/wespeaker_en_voxceleb_CAM++.onnx")
            
        try:
            if os.path.exists(model_path):
                config = sherpa_onnx.SpeakerEmbeddingExtractorConfig(
                    model=model_path,
                    num_threads=2,
                    provider="cpu"
                )
                self.extractor = sherpa_onnx.SpeakerEmbeddingExtractor(config)
                logger.bind(tag=TAG).info(f"Modelo neural CAM++ de biometria vocal carregado: dim={self.extractor.dim}")
            else:
                self.extractor = None
                logger.bind(tag=TAG).error(f"Arquivo do modelo neural CAM++ não encontrado em: {model_path}")
        except Exception as e:
            self.extractor = None
            logger.bind(tag=TAG).error(f"Falha ao carregar modelo CAM++: {e}")
        
        self._init_files()
        
    def _init_files(self):
        if not os.path.exists(self.speakers_file):
            # Cria com Ricardo como locutor padrão inicial (sem amostras ainda)
            initial_speakers = [
                {
                    "id": "spk_ricardo",
                    "name": "Ricardo",
                    "description": "Criador e dono do robô",
                    "samples": [],
                    "created_at": time.strftime("%Y-%m-%d %H:%M:%S")
                }
            ]
            self._save_speakers(initial_speakers)
            
        if not os.path.exists(self.recordings_index_file):
            self._save_recordings_index([])

    def _load_speakers(self):
        with self._file_lock:
            try:
                with open(self.speakers_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return []

    def _save_speakers(self, data):
        with self._file_lock:
            try:
                with open(self.speakers_file, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
            except Exception as e:
                logger.bind(tag=TAG).error(f"Erro ao salvar speakers.json: {e}")

    def _load_recordings_index(self):
        with self._file_lock:
            try:
                with open(self.recordings_index_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return []

    def _save_recordings_index(self, data):
        with self._file_lock:
            try:
                with open(self.recordings_index_file, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
            except Exception as e:
                logger.bind(tag=TAG).error(f"Erro ao salvar recordings_index.json: {e}")

    def extract_features_from_wav(self, wav_bytes: bytes):
        """Extrai vetor de embedding neural (512-D) do áudio WAV usando CAM++."""
        if not self.extractor or not wav_bytes:
            return None
        try:
            with io.BytesIO(wav_bytes) as wav_io:
                with wave.open(wav_io, "rb") as wf:
                    sr = wf.getframerate()
                    n_channels = wf.getnchannels()
                    sampwidth = wf.getsampwidth()
                    raw_frames = wf.readframes(wf.getnframes())

            # Mínimo de 0.35 segundos de áudio para confiabilidade biométrica
            if len(raw_frames) < sr * 0.35 * sampwidth * n_channels:
                return None

            if sampwidth == 2:
                samples = np.frombuffer(raw_frames, dtype=np.int16).astype(np.float32) / 32768.0
            else:
                samples = np.frombuffer(raw_frames, dtype=np.float32)

            if n_channels > 1:
                samples = samples[::n_channels]

            with self._extractor_lock:
                stream = self.extractor.create_stream()
                stream.accept_waveform(sample_rate=sr, waveform=samples)
                stream.input_finished()

                if self.extractor.is_ready(stream):
                    emb = np.array(self.extractor.compute(stream), dtype=np.float32)
                    norm = np.linalg.norm(emb)
                    if norm > 0:
                        return (emb / norm).tolist()
            return None
        except Exception as e:
            logger.bind(tag=TAG).warning(f"Erro ao extrair características acústicas: {e}")
            return None

    def identify_speaker(self, wav_bytes: bytes):
        """
        Compara o áudio atual com os locutores cadastrados usando similaridade de cosseno
        sobre embeddings neurais CAM++ com top-3 average e margem de segurança.
        Retorna (speaker_name, score, feature_vector)
        """
        features = self.extract_features_from_wav(wav_bytes)
        if not features:
            return "Desconhecido", 0.0, None

        feat_vec = np.array(features, dtype=np.float32)
        speakers = self._load_speakers()

        scores = {}
        for spk in speakers:
            samples = spk.get("samples", [])
            if not samples:
                continue
            spk_scores = []
            for sample in samples:
                sample_vec = np.array(sample, dtype=np.float32)
                dot = float(np.dot(feat_vec, sample_vec))
                norm_prod = float(np.linalg.norm(feat_vec) * np.linalg.norm(sample_vec))
                score = (dot / norm_prod) if norm_prod > 0 else 0.0
                spk_scores.append(score)

            if spk_scores:
                spk_scores.sort(reverse=True)
                max_s = spk_scores[0]
                if len(spk_scores) == 1 or max_s >= 0.78:
                    effective_score = max_s
                else:
                    # Pondera: 70% da melhor amostra + 30% da segunda melhor para alta robustez
                    effective_score = 0.70 * max_s + 0.30 * spk_scores[1]
                scores[spk["name"]] = float(effective_score)

        if not scores:
            return "Desconhecido", 0.0, features

        sorted_spks = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        best_speaker, best_score = sorted_spks[0]
        second_speaker, second_score = sorted_spks[1] if len(sorted_spks) > 1 else ("", 0.0)

        # Regras de decisão para identificação segura:
        # 1. Score deve superar o limiar calibrado (0.65)
        # 2. Margem de segurança de pelo menos 0.05 sobre o segundo colocado (ou certeza absoluta >= 0.75)
        is_identified = (
            best_score >= self.similarity_threshold
            and (best_score - second_score >= self.margin_threshold or best_score >= 0.75)
        )

        if is_identified:
            logger.bind(tag=TAG).info(
                f"Locutor IDENTIFICADO: {best_speaker} (Score: {best_score:.2f}, 2º: {second_speaker}={second_score:.2f})"
            )
            return best_speaker, best_score, features
        else:
            logger.bind(tag=TAG).info(
                f"Locutor DESCONHECIDO (Melhor foi {best_speaker} com {best_score:.2f}, limiar={self.similarity_threshold})"
            )
            return "Desconhecido", best_score, features

    def save_recording(self, wav_bytes: bytes, transcription_text: str = "", identified_speaker: str = "Desconhecido", score: float = 0.0, features: list = None):
        """Salva a gravação WAV da interação no disco e atualiza o índice de gravações."""
        try:
            rec_id = f"rec_{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}"
            filename = f"{rec_id}.wav"
            file_path = os.path.join(self.recordings_dir, filename)

            with open(file_path, "wb") as f:
                f.write(wav_bytes)

            duration_sec = 0.0
            try:
                with io.BytesIO(wav_bytes) as wav_io:
                    with wave.open(wav_io, "rb") as wf:
                        duration_sec = round(wf.getnframes() / float(wf.getframerate()), 1)
            except Exception:
                pass

            item = {
                "id": rec_id,
                "filename": filename,
                "timestamp": int(time.time() * 1000),
                "datetime": time.strftime("%d/%m/%Y %H:%M:%S"),
                "duration": duration_sec,
                "text": transcription_text,
                "identified_speaker": identified_speaker,
                "similarity_score": round(score, 3),
                "has_features": bool(features)
            }

            index = self._load_recordings_index()
            index.insert(0, item)
            # Mantém as últimas 100 gravações
            if len(index) > 100:
                removed = index[100:]
                index = index[:100]
                for old in removed:
                    try:
                        old_p = os.path.join(self.recordings_dir, old["filename"])
                        if os.path.exists(old_p):
                            os.remove(old_p)
                    except Exception:
                        pass

            self._save_recordings_index(index)
            return rec_id
        except Exception as e:
            logger.bind(tag=TAG).error(f"Erro ao salvar gravação de voz: {e}")
            return None

    def get_recordings(self, limit=50):
        index = self._load_recordings_index()
        return index[:limit]

    def get_recording_audio_path(self, rec_id: str):
        index = self._load_recordings_index()
        for item in index:
            if item["id"] == rec_id:
                p = os.path.join(self.recordings_dir, item["filename"])
                if os.path.exists(p):
                    return p
        return None

    def has_ha_permission(self, speaker_name: str) -> bool:
        """Verifica se o locutor tem permissão para usar o Home Assistant."""
        if not speaker_name:
            return False
        clean = speaker_name.strip().lower()
        speakers = self._load_speakers()
        for s in speakers:
            if s.get("name", "").strip().lower() == clean:
                return bool(s.get("has_ha_access", clean == "ricardo"))
        # Se for Ricardo mas não constar no json por algum motivo, mantém True
        if clean == "ricardo":
            return True
        return False

    def get_speakers(self):
        speakers = self._load_speakers()
        result = []
        for s in speakers:
            result.append({
                "id": s["id"],
                "name": s["name"],
                "description": s.get("description", ""),
                "has_ha_access": s.get("has_ha_access", s.get("name", "").lower() == "ricardo"),
                "sample_count": len(s.get("samples", [])),
                "created_at": s.get("created_at", "")
            })
        return result

    def assign_recording_to_speaker(self, recording_id: str = None, speaker_name: str = "", speaker_description: str = "", has_ha_access: bool = False):
        """
        Extrai as características do áudio da gravação e associa ao locutor informado
        (adicionando aos cadastrados ou atualizando um existente).
        """
        clean_name = speaker_name.strip()
        if not clean_name:
            return False, "Nome não informado"

        features = None
        if recording_id:
            rec_path = self.get_recording_audio_path(recording_id)
            if rec_path:
                try:
                    with open(rec_path, "rb") as f:
                        wav_bytes = f.read()
                    features = self.extract_features_from_wav(wav_bytes)
                except Exception as e:
                    logger.bind(tag=TAG).warning(f"Erro ao extrair características acústicas: {e}")

        speakers = self._load_speakers()
        found = False

        for spk in speakers:
            if spk["name"].lower() == clean_name.lower():
                # Locutor já existe, adiciona nova amostra de voz para refinar o perfil
                if features:
                    spk.setdefault("samples", []).append(features)
                    if len(spk["samples"]) > 10:
                        spk["samples"] = spk["samples"][-10:]
                if speaker_description:
                    spk["description"] = speaker_description
                if has_ha_access is not None:
                    spk["has_ha_access"] = bool(has_ha_access)
                found = True
                break

        if not found:
            is_ricardo = (clean_name.lower() == "ricardo")
            new_spk = {
                "id": f"spk_{int(time.time())}_{uuid.uuid4().hex[:4]}",
                "name": clean_name,
                "description": speaker_description or ("Criador e dono do robô" if is_ricardo else "Convidado(a) do robô"),
                "has_ha_access": True if is_ricardo else bool(has_ha_access),
                "samples": [features] if features else [],
                "created_at": time.strftime("%Y-%m-%d %H:%M:%S")
            }
            speakers.append(new_spk)

        self._save_speakers(speakers)

        # Atualiza a gravação no índice para marcar que agora é dessa pessoa
        if recording_id:
            index = self._load_recordings_index()
            for item in index:
                if item["id"] == recording_id:
                    item["identified_speaker"] = clean_name
                    item["similarity_score"] = 1.0
                    break
            self._save_recordings_index(index)

            # Sincroniza o histórico de conversas (chat_history.json)
            try:
                from core.console.chat_service import get_chat_service
                chat_svc = get_chat_service(self.data_dir)
                chats = chat_svc._load_chats()
                c_dirty = False
                for c in chats:
                    if c.get("recording_id") == recording_id:
                        c["speaker"] = clean_name
                        c_dirty = True
                if c_dirty:
                    chat_svc._save_chats(chats)
            except Exception as e:
                logger.bind(tag=TAG).debug(f"Erro ao sincronizar chat com locutor: {e}")

        return True, f"Voz e usuário associados a {clean_name} com sucesso!"

    def update_speaker(self, speaker_id: str, name: str = None, description: str = None, has_ha_access: bool = None):
        """
        Atualiza as informações de um locutor existente (nome, descrição e permissão do Home Assistant).
        Também atualiza o índice de gravações e histórico de conversas se o nome tiver sido alterado.
        """
        speakers = self._load_speakers()
        target = None
        old_name = None

        for s in speakers:
            if s.get("id") == speaker_id:
                target = s
                old_name = s.get("name", "")
                break

        if not target:
            return False, "Locutor não encontrado"

        new_name = name.strip() if name is not None else old_name
        if not new_name:
            return False, "Nome não pode ser vazio"

        # Verifica se o novo nome colide com outro locutor cadastrado
        for s in speakers:
            if s.get("id") != speaker_id and s.get("name", "").strip().lower() == new_name.lower():
                return False, f"Já existe outro locutor cadastrado com o nome '{new_name}'"

        target["name"] = new_name
        if description is not None:
            target["description"] = description.strip()
        if has_ha_access is not None:
            target["has_ha_access"] = bool(has_ha_access)

        self._save_speakers(speakers)

        # Se o nome mudou, sincroniza gravações e histórico de conversas
        if old_name and old_name.lower() != new_name.lower():
            try:
                index = self._load_recordings_index()
                idx_dirty = False
                for item in index:
                    if item.get("identified_speaker", "").strip().lower() == old_name.lower():
                        item["identified_speaker"] = new_name
                        idx_dirty = True
                if idx_dirty:
                    self._save_recordings_index(index)
            except Exception as e:
                logger.bind(tag=TAG).warning(f"Erro ao atualizar gravações para novo nome de locutor: {e}")

            try:
                from core.console.chat_service import get_chat_service
                chat_svc = get_chat_service(self.data_dir)
                chat_svc.rename_speaker_chat(old_name, new_name)
            except Exception as e:
                logger.bind(tag=TAG).warning(f"Erro ao renomear conversas de chat: {e}")

        logger.bind(tag=TAG).info(f"Locutor {speaker_id} atualizado com sucesso: nome='{new_name}', HA={target.get('has_ha_access')}")
        return True, "Locutor atualizado com sucesso!"

    def delete_speaker(self, speaker_id: str):
        speakers = self._load_speakers()
        new_list = [s for s in speakers if s["id"] != speaker_id]
        if len(new_list) < len(speakers):
            self._save_speakers(new_list)
            return True
        return False

# Instância Singleton compartilhada
_speaker_service_instance = None

def get_speaker_service(data_dir: str = None):
    global _speaker_service_instance
    if _speaker_service_instance is None:
        if data_dir is None:
            from config.config_loader import get_project_dir
            data_dir = os.path.join(get_project_dir(), "data")
        _speaker_service_instance = SpeakerService(data_dir)
    return _speaker_service_instance
