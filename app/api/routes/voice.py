from fastapi import APIRouter, UploadFile, File
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from app.services.voice_service import speech_to_text, text_to_speech, voice_chat

router = APIRouter(prefix="/voice", tags=["Voice"])

@router.post("/ask", summary="Voice Question → Voice Answer")
async def ask_with_voice(audio: UploadFile = File(...)):
    """
    Full voice pipeline endpoint.
    """

    result = await voice_chat(audio)

    return StreamingResponse(
        result["audio"],
        media_type="audio/mpeg",
        headers={
            "X-Query-Text": result["query"],
            "X-Answer-Text": result["answer"]
        }
    )

@router.post("/stt")
async def stt(audio: UploadFile = File(...)):

    text = await speech_to_text(audio)

    return {"text": text}


class TTSRequest(BaseModel):
    text: str
    lang: str = "en"


@router.post("/tts")
async def tts(payload: TTSRequest):

    audio_buffer = text_to_speech(payload.text, payload.lang)

    return StreamingResponse(
        audio_buffer,
        media_type="audio/mpeg",
        headers={"Content-Disposition": "attachment; filename=response.mp3"},
    )