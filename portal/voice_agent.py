#!/usr/bin/env python3
"""
Voice-task agent (separate, on-demand).
Pipeline: audio file -> xAI Grok STT (transcribe) -> xAI Grok chat (extract tasks).
Stdlib only (no pip deps). Reads XAI_API_KEY / XAI_CHAT_MODEL from ./.env or environment.

Usage:
  voice_agent.py <audio_file>            # full pipeline, prints JSON {transcript, tasks}
  voice_agent.py --stt <audio_file>      # transcription only, prints the text

Output JSON: {"transcript": "...", "tasks": [{"title","details","due","priority"}]}
All network calls go to api.x.ai with the chat-scoped key. No secrets are printed.
"""
import os, sys, json, uuid, mimetypes, urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))

def load_env(p):
    if os.path.exists(p):
        for line in open(p, encoding='utf-8'):
            s = line.strip()
            if s and not s.startswith('#') and '=' in s:
                k, v = s.split('=', 1)
                os.environ.setdefault(k.strip(), v.strip())

load_env(os.path.join(HERE, '.env'))
KEY = os.environ.get('XAI_API_KEY')
CHAT_MODEL = os.environ.get('XAI_CHAT_MODEL', 'grok-4.3')
STT_URL = 'https://api.x.ai/v1/stt'
CHAT_URL = 'https://api.x.ai/v1/chat/completions'


def _post(url, data, headers, timeout=180):
    req = urllib.request.Request(url, data=data, method='POST')
    for k, v in headers.items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        raise RuntimeError('xAI HTTP %s: %s' % (e.code, e.read().decode('utf-8', 'replace')[:300]))


def transcribe(path):
    boundary = '----xai' + uuid.uuid4().hex
    fname = os.path.basename(path)
    ctype = mimetypes.guess_type(path)[0] or 'application/octet-stream'
    with open(path, 'rb') as f:
        content = f.read()
    body = b''.join([
        ('--%s\r\n' % boundary).encode(),
        ('Content-Disposition: form-data; name="file"; filename="%s"\r\n' % fname).encode(),
        ('Content-Type: %s\r\n\r\n' % ctype).encode(),
        content, b'\r\n',
        ('--%s--\r\n' % boundary).encode(),
    ])
    res = _post(STT_URL, body, {
        'Authorization': 'Bearer %s' % KEY,
        'Content-Type': 'multipart/form-data; boundary=%s' % boundary,
    })
    return res.get('text', '')


def extract_tasks(transcript):
    if not transcript.strip():
        return []
    sysmsg = (
        "Ты — парсер задач из голосовых сообщений. На вход — расшифровка речи (рус/англ). "
        "Выдели конкретные задачи/поручения. Верни СТРОГО валидный JSON-массив, где КАЖДЫЙ элемент — ОБЪЕКТ в фигурных скобках {}. "
        'Формат строго такой: [{"title":"...","details":"...","due":null,"priority":"med"}]. '
        'Поля: title (кратко), details (детали или ""), due (срок текстом если упомянут иначе null), priority ("low"|"med"|"high"). '
        "Если задач нет — верни []. Верни ТОЛЬКО JSON, без markdown и пояснений."
    )
    payload = json.dumps({
        'model': CHAT_MODEL,
        'messages': [{'role': 'system', 'content': sysmsg}, {'role': 'user', 'content': transcript}],
        'temperature': 0,
    }).encode('utf-8')
    res = _post(CHAT_URL, payload, {
        'Authorization': 'Bearer %s' % KEY,
        'Content-Type': 'application/json',
    })
    txt = res['choices'][0]['message']['content'].strip()
    if txt.startswith('```'):
        txt = txt.strip('`')
        if txt.lower().startswith('json'):
            txt = txt[4:]
        txt = txt.strip()
    parsed = _parse_tasks(txt)
    if parsed is not None:
        return parsed
    return [{'title': transcript[:140], 'details': '(extractor returned non-JSON)',
             'due': None, 'priority': 'med', 'raw': txt[:500]}]


def _repair(t):
    """Fix the common malformed case: array brackets wrapping object key-values without braces."""
    t = t.strip()
    if t.startswith('[') and '"title"' in t:
        end = t.rfind(']')
        inner = t[1:end] if end > 0 else t[1:]
        if not inner.lstrip().startswith('{'):
            return '[{' + inner + '}]'
    return t


def _parse_tasks(txt):
    for cand in (txt, _repair(txt)):
        try:
            v = json.loads(cand)
            if isinstance(v, list):
                return v
            if isinstance(v, dict):
                return [v]
        except Exception:
            continue
    return None


def main():
    args = sys.argv[1:]
    if not KEY:
        print(json.dumps({'error': 'XAI_API_KEY not set (see voice-tasks/.env)'})); sys.exit(1)
    if not args:
        print(json.dumps({'error': 'usage: voice_agent.py [--stt] <audio_file>'})); sys.exit(1)
    stt_only = args[0] == '--stt'
    audio = args[1] if stt_only else args[0]
    if not os.path.exists(audio):
        print(json.dumps({'error': 'file not found: %s' % audio})); sys.exit(1)
    transcript = transcribe(audio)
    if stt_only:
        print(transcript); return
    print(json.dumps({'transcript': transcript, 'tasks': extract_tasks(transcript)},
                     ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
