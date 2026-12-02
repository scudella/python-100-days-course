import re
import uuid
from pathlib import Path
import boto3
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from pypdf import PdfReader

app = FastAPI()

AUDIO_DIR = Path("generated_audio")
AUDIO_DIR.mkdir(exist_ok=True)

# Uses ~/.aws/credentials or AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY env vars
polly = boto3.client("polly", region_name="us-east-1")


def extract_text_from_pdf(file_obj) -> str:
    reader = PdfReader(file_obj)
    pages = [page.extract_text() or "" for page in reader.pages]
    return "\n".join(pages).strip()


def chunk_text(text: str, max_chars: int = 2800) -> list[str]:
    """Splits text on sentence boundaries to stay safely under Polly's 3,000-char limit."""
    sentences = re.split(r"(?<=[.!?])\s+", text)
    chunks, current = [], ""

    for sentence in sentences:
        if len(current) + len(sentence) + 1 <= max_chars:
            current = f"{current} {sentence}".strip()
        else:
            if current:
                chunks.append(current)
            # Hard-split fallback if a single sentence exceeds max_chars
            for i in range(0, len(sentence), max_chars):
                chunks.append(sentence[i : i + max_chars])
            current = ""

    if current:
        chunks.append(current)
    return chunks


@app.post("/api/pdf-to-speech")
async def pdf_to_speech(
    file: UploadFile = File(...),
    voice_id: str = "Joanna",
    engine: str = "neural",  # Use "standard" for 5M free chars/mo; "neural" for 1M
):
    if file.content_type != "application/pdf":
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    text = extract_text_from_pdf(file.file)
    if not text:
        raise HTTPException(status_code=422, detail="No readable text found in PDF.")

    chunks = chunk_text(text)
    file_id = f"{uuid.uuid4()}.mp3"
    output_path = AUDIO_DIR / file_id

    # Synthesize each chunk and append raw MP3 frames to the same file
    with open(output_path, "wb") as out_file:
        for chunk in chunks:
            response = polly.synthesize_speech(
                Text=chunk,
                OutputFormat="mp3",
                VoiceId=voice_id,
                Engine=engine,
            )
            with response["AudioStream"] as stream:
                out_file.write(stream.read())

    return {
        "file_id": file_id,
        "chunks_processed": len(chunks),
        "characters_billed": len(text),
        "audio_url": f"/api/audio/{file_id}",
    }


@app.get("/api/audio/{file_id}")
async def get_audio(file_id: str):
    # Prevent path traversal
    safe_name = Path(file_id).name
    file_path = AUDIO_DIR / safe_name

    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Audio file not found.")

    # FileResponse automatically supports HTTP Range requests for audio scrubbing
    return FileResponse(
        path=file_path,
        media_type="audio/mpeg",
        filename=safe_name,
    )

@app.get("/", response_class=HTMLResponse)
async def index():
    return Path("index.html").read_text(encoding="utf-8")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)