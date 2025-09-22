# Prompt templates and tips

## JSON-structured prompt (example)

```json
{
  "instruction": "You are a security analyst... Return ONLY JSON following schema: {components, flows, threats, risk_summary}",
  "diagram": { "components": [...], "flows": [...] }
}
```

## Tips
- Use temperature 0–0.2 for deterministic output.
- Provide 1–2 few-shot examples if the model misformats JSON.
- Keep the diagram JSON concise (remove irrelevant OCR noise).
