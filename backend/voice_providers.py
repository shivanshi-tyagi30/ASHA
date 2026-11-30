"""Google Cloud TTS via HTTPS. Credentials stay on the server; browsers can fall back locally."""
import base64
import os
from functools import lru_cache
import httpx


class SpeechUnavailable(Exception):
    pass


def capabilities():
    from ai_interpreter import interpreter_status
    return {
        'ai_configured': bool(os.getenv('OPENAI_API_KEY')),
        'ai_model': os.getenv('OPENAI_MODEL') or 'gpt-4.1-mini',
        'ai_connection': interpreter_status(),
        'cloud_speech_configured': bool(os.getenv('GOOGLE_TTS_API_KEY') or os.getenv('GOOGLE_APPLICATION_CREDENTIALS')),
        'fallback': 'browser',
    }


@lru_cache(maxsize=1)
def _credentials():
    import google.auth
    credentials, _ = google.auth.default(scopes=['https://www.googleapis.com/auth/cloud-platform'])
    return credentials


def synthesize(text: str, language: str, rate: float = 1.0) -> bytes:
    key = os.getenv('GOOGLE_TTS_API_KEY')
    if not key and not os.getenv('GOOGLE_APPLICATION_CREDENTIALS'):
        raise SpeechUnavailable('Cloud speech is not configured')
    headers = {}
    if key:
        headers['X-Goog-Api-Key'] = key
    else:
        try:
            from google.auth.transport.requests import Request
            credentials = _credentials()
            if not credentials.valid:
                credentials.refresh(lambda *args, **kwargs: Request()(*args, **{**kwargs, 'timeout': 4}))
            headers['Authorization'] = f'Bearer {credentials.token}'
        except Exception:
            raise SpeechUnavailable('Cloud speech authentication is unavailable') from None
    try:
        response = httpx.post('https://texttospeech.googleapis.com/v1/text:synthesize', headers=headers,
            json={'input': {'text': text}, 'voice': {'languageCode': 'en-IN' if language == 'English' else 'hi-IN'},
                  'audioConfig': {'audioEncoding': 'MP3', 'speakingRate': rate}}, timeout=5.0)
        response.raise_for_status()
        audio = base64.b64decode(response.json()['audioContent'], validate=True)
        if not audio:
            raise ValueError('Empty audio')
        return audio
    except Exception:
        raise SpeechUnavailable('Cloud speech is temporarily unavailable') from None
