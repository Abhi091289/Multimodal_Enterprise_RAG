from pathlib import Path
from typing import Optional
from loguru import logger


SUPPORTED_AUDIO = {".mp3", ".wav", ".m4a", ".mp4", ".ogg", ".flac", ".webm"}


def transcribe_audio(file_path: str, language: Optional[str] = None) -> str:
    """
    Transcribe audio/video file using faster-whisper (runs 100% locally, free).
    Model: large-v3 for best accuracy, or base for faster processing.
    """
    path = Path(file_path)
    if path.suffix.lower() not in SUPPORTED_AUDIO:
        raise ValueError(f"Unsupported audio format: {path.suffix}")

    logger.info(f"Transcribing audio: {path.name}")

    try:
        from faster_whisper import WhisperModel

        # Use 'base' for faster demo, 'large-v3' for production accuracy
        model = WhisperModel(
            "base",
            device="cpu",
            compute_type="int8",  # Faster on CPU
        )

        segments, info = model.transcribe(
            file_path,
            language=language,
            beam_size=5,
            vad_filter=True,         # Filter out silence
            vad_parameters={"min_silence_duration_ms": 500},
        )

        # Collect all segments
        transcript_parts = []
        for segment in segments:
            transcript_parts.append(f"[{segment.start:.1f}s] {segment.text.strip()}")

        transcript = "\n".join(transcript_parts)
        logger.info(f"Transcription complete: {info.duration:.1f}s audio, language={info.language}")
        return transcript

    except ImportError:
        logger.error("faster-whisper not installed. Run: pip install faster-whisper")
        raise
    except Exception as e:
        logger.error(f"Transcription error: {e}")
        raise


def transcribe_to_document(file_path: str, department: str = "public") -> dict:
    """
    Transcribe audio and return a document dict ready for ingestion pipeline.
    """
    path = Path(file_path)
    transcript = transcribe_audio(file_path)

    return {
        "page_content": f"[Audio Transcript: {path.name}]\n\n{transcript}",
        "metadata": {
            "source": path.name,
            "file_path": str(file_path),
            "content_type": "audio_transcript",
            "department": department,
        }
    }
