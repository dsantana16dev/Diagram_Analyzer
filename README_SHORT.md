# STRIDE Diagram Analyzer (short)

Quick start:

1. Copy `.env.example` to `.env` and fill values.
2. Create a virtualenv and install requirements:
   ```bash
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
3. Run the app:
   ```bash
   uvicorn app:app --reload
   ```
4. POST an image to `http://localhost:8000/analyze-image` using `multipart/form-data` key `file`.

Notes:
- This project includes a simple OCR-based extractor. For production, replace with robust diagram parsing.
- Azure OpenAI is required for threat generation. See `.env.example` for configuration.
