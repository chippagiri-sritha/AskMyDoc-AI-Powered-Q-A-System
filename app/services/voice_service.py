import io
from groq import Groq
from gtts import gTTS

from app.core.config import get_settings
from app.services.llm_service import generate_answer   # your existing RAG pipeline

settings = get_settings()
groq_client = Groq(api_key=settings.groq_api_key)


async def speech_to_text(audio_file):
    """
    Convert speech audio to text using Groq Whisper.
    """

    contents = await audio_file.read()

    transcription = groq_client.audio.transcriptions.create(
        file=(audio_file.filename, contents),
        model="whisper-large-v3-turbo",
    )

    return transcription.text.strip()


def text_to_speech(text: str, lang: str = "en"):
    """
    Convert text to speech using gTTS.
    """

    tts = gTTS(text=text, lang=lang, slow=False)

    buf = io.BytesIO()
    tts.write_to_fp(buf)
    buf.seek(0)

    return buf


async def voice_chat(audio_file):
    """
    Full voice interaction pipeline:
    Speech → Text → RAG → Text → Speech
    """

    # 1️⃣ Speech → Text
    query = await speech_to_text(audio_file)

    # 2️⃣ Send query to RAG system
    answer = await generate_answer(query)

    # 3️⃣ Convert answer to speech
    audio_buffer = text_to_speech(answer["answer"])   

    return {
        "query": query,
        "answer": answer,
        "audio": audio_buffer
    }