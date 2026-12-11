import json
import os
import urllib.error
import urllib.request

DEFAULT_MODEL = 'gemini-flash-lite-latest'


# Gemini에 분석을 요청하고 JSON 문자열을 반환 (재시도는 main.run_pipeline에서 처리)
def analyze_json(prompt):
    model = os.getenv('GEMINI_MODEL') or DEFAULT_MODEL
    body = {
        'contents': [{'role': 'user', 'parts': [{'text': prompt}]}],
        'generationConfig': {
            'responseMimeType': 'application/json',
            'maxOutputTokens': 32768,
            'temperature': 0.2
        }
    }
    # 서버 혼잡·한도 초과면 가벼운 모델로 한 번 더 시도
    models = [model] if model == DEFAULT_MODEL else [model, DEFAULT_MODEL]
    for index, name in enumerate(models):
        request = urllib.request.Request(
            f'https://generativelanguage.googleapis.com/v1beta/models/{name}:generateContent',
            data=json.dumps(body).encode('utf-8'),
            headers={
                'Content-Type': 'application/json',
                'x-goog-api-key': os.environ['AI_API_KEY']
            }
        )
        try:
            with urllib.request.urlopen(request, timeout=70) as response:
                data = json.load(response)
            print('사용한 모델:', name)
            break
        except urllib.error.HTTPError as error:
            print(f'모델 호출 실패: {name}, HTTP {error.code}')
            if error.code not in (429, 500, 503) or index == len(models) - 1:
                raise

    candidates = data.get('candidates') or [{}]
    reason = candidates[0].get('finishReason')
    if reason and reason != 'STOP':
        print('응답이 정상 종료되지 않음:', reason)
        raise RuntimeError('Gemini 응답이 중간에 끊겼습니다.')
    parts = (candidates[0].get('content') or {}).get('parts') or []
    text = ''.join(p.get('text', '') for p in parts if not p.get('thought')).strip()
    if not text:
        raise RuntimeError('Gemini가 빈 응답을 보냈습니다.')
    return text
