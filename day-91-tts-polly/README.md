# About this tts project

python backend providing an api to extract text from a pdf file,
using AWS polly to convert it to a mp3 file.
Also provides an api to get the mp3 stream.
The file is saved in the backend.
There is a simple frontend to upload the pdf file and play the speech

# Install

```bash
cd /project-path
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Provide ~/.aws/credentials to your aws account

# Run

```bash
cd /project-path
source .venv/bin/activate
fastapi dev main.py
```

point your browse to http://127.0.0.1:8000
