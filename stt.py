import os
import uuid
import logging
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("OPENAI_API_KEY")
client = None
try:
    if API_KEY:
        from openai import OpenAI
        client = OpenAI(api_key=API_KEY)
except Exception:
    client = None

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


def save_audio_temp(uploaded_file):
    temp_name = f"audio_{uuid.uuid4()}.mp3"
    with open(temp_name, "wb") as f:
        f.write(uploaded_file.read())
    return temp_name


def transcribe_audio(path: str, provider: str = "auto") -> str:
    if provider.lower() in ("local", "whisper", "faster-whisper"):
        return local_transcribe(path)

    if client is None:
        raise RuntimeError("OPENAI_API_KEY is not configured. Set OPENAI_API_KEY or use Local provider")

    try:
        with open(path, "rb") as f:
            resp = client.audio.transcriptions.create(model="whisper-1", file=f)
        if hasattr(resp, "text"):
            return resp.text
        try:
            return resp["text"]
        except Exception:
            return str(resp)
    except Exception as exc:
        msg = str(exc)
        logger.exception("Error transcribing audio: %s", msg)
        if any(k in msg.lower() for k in ("quota", "billing", "payment", "not authorized", "permission", "insufficient_quota")):
            logger.warning("Detected billing/quota issue; attempting local fallback")
            try:
                return local_transcribe(path)
            except Exception as local_exc:
                raise RuntimeError(f"OpenAI error: {msg}; Local fallback error: {local_exc}") from exc
        if "invalid" in msg.lower() or "api key" in msg.lower() or "authentication" in msg.lower():
            raise RuntimeError("Authentication failed for the provided OPENAI_API_KEY.") from exc
        raise


def local_transcribe(path: str) -> str:
    try:
        import whisper
        model = whisper.load_model("tiny")
        result = model.transcribe(path)
        return result.get("text", "")
    except Exception:
        pass

    try:
        from faster_whisper import WhisperModel
        model = WhisperModel("tiny")
        segments, info = model.transcribe(path)
        text = "".join([s.text for s in segments])
        return text
    except Exception:
        raise RuntimeError("No local transcription backend available. Install openai-whisper or faster-whisper.")


def clean_temp(path: str):
    try:
        os.remove(path)
    except Exception:
        pass
