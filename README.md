# Krira — Speech-to-Deadline Extractor

Quick troubleshooting steps if you get an error that looks like an API / billing problem:

1. Confirm your API key is set. You have a `.env` file and `stt.py` loads it via `python-dotenv`.
   - Do NOT share your API key publicly. If you think the key is leaked, rotate it on your OpenAI account.

2. Run the small diagnostic script to confirm the key is valid and the account can connect:

```powershell
python check_openai_key.py
```

3. If the diagnostic shows an authentication error or a billing/quota message, check the OpenAI dashboard (https://platform.openai.com/account/billing) to ensure your account has an active payment method and available quota.

4. Common error text and what they usually mean:
   - "Invalid API Key" or "Authentication failed": the key is wrong or revoked.
   - "You exceeded your current quota, please check your plan and billing details": billing/credits issue.
   - "Not authorized to access model": your account lacks access to the model you requested.

5. If you confirm the key and billing are OK and errors persist, capture the full exception text and paste it here — I'll help interpret it.

---

## Free alternatives & using other providers (Gemini, Hugging Face, local)

If your OpenAI key has no quota or you don't want to add a payment method, here are legitimate *free* or low-cost options:

- Google Gemini / Vertex AI
   - Google Cloud offers an initial free credit for new accounts (often $300) — you can create a project and use Vertex AI or the Gemini endpoints. You still need to enable billing for the project, but new users can use their free credits.
   - To use Gemini in code you must create a Google Cloud project, enable the Vertex AI / API, and create credentials. Follow Google's docs: https://cloud.google.com/vertex-ai/docs/generative-ai/overview

- Hugging Face (hosted & open-source models)
   - Hugging Face provides many open models you can run locally or via their Inference API. Free tiers exist for small test usage (create a free account).
   - For heavier usage, their hosted inference or Inference Endpoints may cost money.

- Run a local open-source LLM or transcription model (no API key needed)
   - You can run local models like Llama 2, Mistral, Falcon, and open-source Whisper editions. This avoids API billing but needs compute resources and local disk storage.
   - Example local transcription tools: `openai-whisper` (pip), `faster-whisper` (pip) — these are what `stt.py` will try automatically when the OpenAI API runs out of quota.

---

If you want me to add a provider selector to your app (OpenAI / Vertex-AI / Hugging Face / local), I can implement it and wire the backends — tell me which providers you'd like to support first and whether you want the app to default to the free/local path when the API fails.

---

If you want the app to work locally (no cloud billing), you can install a local transcription tool such as `openai-whisper` or `faster-whisper` and ensure `ffmpeg` is available. After installing, restart the app:

```powershell
streamlit run app.py
```

The app includes a provider selector (OpenAI / Local). If you choose Local and have `openai-whisper` or `faster-whisper` installed it will transcribe audio locally using the `tiny` model by default.

---

Deadline extraction improvements

I improved `agent.py` so deadline phrases like "in 4 days", "4 days from now", "by Friday" and absolute dates are parsed and normalized. The extractor now returns a DataFrame with these columns:

- `Task` — cleaned short text describing the task
- `Detected Deadline` — original phrase found in the sentence
- `Parsed Deadline` — ISO date (YYYY-MM-DD) where dateparser could resolve it
- `Sentence` — the full sentence the extractor parsed from

Quick local test (run in Python REPL or script)

```python
from agent import extract_deadlines

text = "Submit project report in 4 days. We also have a meeting on 12/01/2025. Call Alice by Friday to confirm." 
df = extract_deadlines(text)
print(df)
```

Expect rows with parsed dates for "in 4 days" and "12/01/2025" (the actual parsed ISO for "in 4 days" depends on today's date) and the detected phrases.

If dateparser is not installed in your venv, install it now:

```powershell
# Krira — Speech-to-Deadline Extractor

Krira extracts tasks and deadlines from audio transcripts. The app supports OpenAI cloud transcription, but that requires a paid API key. To avoid charges and keep the app fully usable offline, the app defaults to local transcription backends (openai-whisper or faster-whisper).

Table of contents
- Requirements
- Quick setup (venv, deps, run)
- Local transcription (recommended)
- Optional: OpenAI cloud (paid)
- Tests
- Files you should NOT commit

Requirements
- Python 3.10+ (3.11/3.12 recommended)
- ffmpeg installed and available on PATH

Quick setup (Windows PowerShell)
1) Create and activate a venv inside the repo root:

```powershell
python -m venv venv
& .\venv\Scripts\Activate.ps1
```

2) Install dependencies:

```powershell
pip install -U -r requirements.txt
```

3) Run the Streamlit app:

```powershell
streamlit run app.py
```

4) In the UI select the provider "Local" and upload an audio file (MP3 / WAV / M4A).

Local transcription (no billing)
1) Install ffmpeg and confirm it's on PATH.
2) Install a local transcription backend; `faster-whisper` is recommended:

```powershell
pip install -U faster-whisper
# OR (alternative):
pip install -U openai-whisper
```

3) Re-open the app; when using the Local provider the app transcribes audio offline using a small model by default.

Using OpenAI cloud (optional, costs apply)
1) OpenAI transcription requires an API key and incurs costs. If you want to use it, create a `.env` file (local-only) and add:

```text
OPENAI_API_KEY=sk-<your_key_here>
```

2) Choose the OpenAI provider in the UI. If your account lacks billing or quota you'll see a clear error — in that case switch to Local provider.

Run tests
1) With venv active:

```powershell
pip install -U -r requirements.txt
pytest -q
```

Files you should NOT commit
- `.env` (contains API keys)
- `venv/` (virtual environment)
- `__pycache__/`, `.pytest_cache/`, `*.log`
- audio recordings (audio_*.mp3) — keep them local
- model checkpoints, large uploaded models (e.g. `models/`, `*.ckpt`, `*.pth`)

Use `.gitignore` provided in this repo to prevent committing these files.

Troubleshooting
- If OpenAI raises authentication/quota errors: either add billing/rotate key, or switch to Local provider to avoid charges.
- If local transcription fails: ensure ffmpeg is installed and the chosen package (openai-whisper or faster-whisper) is installed and compatible.

Want me to do more?
- I can add a GitHub Actions CI to run tests automatically.
- I can remove helper/debug scripts or keep them but mark them for local usage only.
- I can wire a second provider (Hugging Face or Vertex) if you want a cloud fallback.

Tell me which next step you'd like and I will implement it.
