"""Publish only the authenticated dashboard response, never positions."""
import base64
import hashlib
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

URL = 'https://huatai-paper-feed.onrender.com/today'


def push():
    token = Path('state/token').read_text().strip()
    response = requests.get('http://127.0.0.1:18461/api/today',
                            headers={'Authorization': 'Bearer '+token}, timeout=9)
    response.raise_for_status()
    publish(URL, response.content)


def publish(url, payload):
    nonce = os.urandom(12)
    cipher = AESGCM(hashlib.sha256(b'key:'+Path('state/mobile').read_bytes()).digest())
    body = base64.b64encode(nonce + cipher.encrypt(nonce, payload, None))
    auth = 'Bearer '+Path('state/publish').read_text().strip()
    r = requests.post(url, headers={'Authorization': auth}, data=body,
                      timeout=25, allow_redirects=False)
    if r.status_code != 204:
        raise RuntimeError(r.status_code)


if __name__ == '__main__':
    if '--once' in sys.argv:
        push()
    else:
        while True:
            t = datetime.now(ZoneInfo('Asia/Shanghai')).strftime('%H:%M')
            if not ('09:31' <= t < '11:30' or '13:00' <= t < '14:55'):
                break
            try:
                push()
            except (requests.RequestException, RuntimeError) as exc:
                print(type(exc).__name__, flush=True)
            time.sleep(15)
