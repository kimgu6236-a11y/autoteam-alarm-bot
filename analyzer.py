import json
import os
import urllib.request

DEFAULT_MODEL = 'gemini-flash-lite-latest'


# Gemini에 분석을 요청하고 JSON 문자열을 반환 (재시도는 main.run_pipeline에서 처리)
def analyze_json(prompt):
    model = os.getenv('GEMINI_MODEL') or DEFAULT_MODEL
    body = {
        'contents': [{'role': 'user', 'parts': [{'text': prompt}]}],
        'generationConfig': {
            'responseMimeType': 'application/json',
            'maxOutputTokens': 8192,
            'temperature': 0.2
        }
    }
    request = urllib.request.Request(
        f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',
        data=json.dumps(body).encode('utf-8'),
        headers={
            'Content-Type': 'application/json',
            'x-goog-api-key': os.environ['AI_API_KEY']
        }
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        data = json.load(response)

    candidates = data.get('candidates') or [{}]
    parts = (candidates[0].get('content') or {}).get('parts') or []
    text = ''.join(p.get('text', '') for p in parts if not p.get('thought')).strip()
    if not text:
        raise RuntimeError('Gemini가 빈 응답을 보냈습니다.')
    return text
