
from fastapi import FastAPI, File, UploadFile, HTTPException
from pydantic import BaseModel
from typing import List, Dict, Any
from dotenv import load_dotenv
import os
import io
from PIL import Image
import pytesseract
import cv2
import numpy as np
import requests
import json

load_dotenv()

AZURE_OPENAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT")
AZURE_OPENAI_KEY = os.getenv("AZURE_OPENAI_KEY")
AZURE_OPENAI_DEPLOYMENT = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME")  # deployed model name
AZURE_API_VERSION = os.getenv("AZURE_OPENAI_API_VERSION", "2023-05-15")

app = FastAPI(title="STRIDE Diagram Analyzer")

class Component(BaseModel):
    id: str
    type: str
    label: str = None
    notes: str = None

class Flow(BaseModel):
    from_id: str
    to_id: str
    type: str = None
    notes: str = None

class AnalyzeResponse(BaseModel):
    components: List[Component]
    flows: List[Flow]
    threats: List[Dict[str, Any]]
    risk_summary: Dict[str, int]

def extract_diagram_representation(image: Image.Image) -> Dict:
    # Simple heuristic extractor: finds text via OCR and returns dummy nodes/edges.
    # This is a placeholder — in a production system you'd run shape detection, line/arrow tracking,
    # and better grouping to build nodes and flows.
    np_img = np.array(image.convert('RGB'))[:, :, ::-1].copy()
    gray = cv2.cvtColor(np_img, cv2.COLOR_BGR2GRAY)
    # basic threshold to improve OCR
    _, th = cv2.threshold(gray, 200, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    text = pytesseract.image_to_string(th)
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    components = []
    flows = []
    # heuristics: every OCR line becomes a component (id generated)
    for i, l in enumerate(lines):
        comp = {"id": f"c{i+1}", "type": "Unknown", "label": l}
        components.append(comp)
    # very naive flow generation (chain them)
    for i in range(len(components)-1):
        flows.append({"from": components[i]['id'], "to": components[i+1]['id'], "type": "data", "notes": "inferred"})
    return {"components": components, "flows": flows, "ocr_lines": lines}

def build_prompt_for_stride(diagram_json: Dict) -> str:
    # Builds a structured prompt for the LLM to produce STRIDE analysis in JSON.
    template = {
        "instruction": (
            "You are a security analyst. Given the architecture description below, "
            "identify threats following the STRIDE model (Spoofing, Tampering, Repudiation, "
            "Information Disclosure, Denial of Service, Elevation of Privilege). "
            "For each threat return: id, component_id (or flow), stride, severity (Low/Medium/High), description, impact, likelihood, recommendation. "
            "Return ONLY valid JSON following the schema: {components: [...], flows: [...], threats: [...], risk_summary: {...}}."
        ),
        "diagram": diagram_json
    }
    prompt = json.dumps(template, ensure_ascii=False)
    return prompt

def call_azure_openai(prompt: str) -> Dict:
    # Calls Azure OpenAI chat completions endpoint using the configured deployment.
    if not (AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_KEY and AZURE_OPENAI_DEPLOYMENT):
        raise RuntimeError("Azure OpenAI configuration not provided. Set AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_KEY and AZURE_OPENAI_DEPLOYMENT_NAME in the environment.")

    url = AZURE_OPENAI_ENDPOINT.rstrip('/') + f"/openai/deployments/{AZURE_OPENAI_DEPLOYMENT}/chat/completions?api-version={AZURE_API_VERSION}"
    headers = {
        "Content-Type": "application/json",
        "api-key": AZURE_OPENAI_KEY
    }
    payload = {
        "messages": [
            {"role": "system", "content": "You are a helpful security analyst that outputs strict JSON."},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.0,
        "max_tokens": 1500
    }
    resp = requests.post(url, headers=headers, json=payload, timeout=60)
    try:
        resp.raise_for_status()
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Azure OpenAI request failed: {e} - {resp.text}")
    data = resp.json()
    content = data.get('choices', [{}])[0].get('message', {}).get('content')
    if not content:
        raise HTTPException(status_code=502, detail="No content returned from Azure OpenAI")
    try:
        parsed = json.loads(content)
    except Exception:
        parsed = {"raw_content": content}
    return parsed

@app.get('/health')
def health():
    return {"status": "ok"}

@app.post('/analyze-image', response_model=AnalyzeResponse)
async def analyze_image(file: UploadFile = File(...)):
    contents = await file.read()
    try:
        image = Image.open(io.BytesIO(contents))
    except Exception:
        raise HTTPException(status_code=400, detail="Cannot open image file")

    diagram = extract_diagram_representation(image)
    prompt = build_prompt_for_stride(diagram)

    # call Azure OpenAI
    result = call_azure_openai(prompt)

    # Basic validation & normalization
    components = result.get('components', diagram.get('components', []))
    flows = result.get('flows', diagram.get('flows', []))
    threats = result.get('threats', [])
    risk_summary = result.get('risk_summary', {"high": 0, "medium": 0, "low": 0})

    return {"components": components, "flows": flows, "threats": threats, "risk_summary": risk_summary}
