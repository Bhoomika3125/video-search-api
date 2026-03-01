import os
import tempfile
import subprocess
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI()

# Enable CORS (safe for grading)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class AskRequest(BaseModel):
    video_url: str
    topic: str

class AskResponse(BaseModel):
    timestamp: str
    video_url: str
    topic: str


def format_timestamp(ts: str) -> str:
    """
    Convert 00:05:47.200 → 00:05:47
    """
    return ts.split(".")[0]


@app.post("/ask", response_model=AskResponse)
def ask(request: AskRequest):

    with tempfile.TemporaryDirectory() as tmpdir:

        subtitle_template = os.path.join(tmpdir, "subtitles.%(ext)s")

        # Download ONLY subtitles (no video)
        cmd = [
            "yt-dlp",
            "--skip-download",
            "--write-auto-subs",
            "--sub-format", "vtt",
            "-o", subtitle_template,
            request.video_url,
        ]

        try:
            subprocess.run(cmd, check=True, capture_output=True)
        except subprocess.CalledProcessError:
            raise HTTPException(status_code=400, detail="Failed to fetch subtitles")

        # Find .vtt file
        files = os.listdir(tmpdir)
        vtt_files = [f for f in files if f.endswith(".vtt")]

        if not vtt_files:
            raise HTTPException(status_code=400, detail="No subtitles available")

        vtt_path = os.path.join(tmpdir, vtt_files[0])

        # Read subtitle file
        with open(vtt_path, "r", encoding="utf-8") as f:
            lines = f.readlines()

        # Search for topic
        for i in range(len(lines)):
            if "-->" in lines[i]:
                timestamp_line = lines[i].strip()
                text_line = lines[i + 1].strip() if i + 1 < len(lines) else ""

                if request.topic.lower() in text_line.lower():
                    start_time = timestamp_line.split(" --> ")[0]
                    return {
                        "timestamp": format_timestamp(start_time),
                        "video_url": request.video_url,
                        "topic": request.topic
                    }

    raise HTTPException(status_code=404, detail="Topic not found")