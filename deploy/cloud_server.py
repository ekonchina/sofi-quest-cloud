"""Run the complete game on Render, with durable state in PostgreSQL."""
import base64
import json
import os
from pathlib import Path


def main():
    runtime = Path(os.environ.get('QUEST_RUNTIME_DIR', '/tmp/sofi-quest-runtime'))
    runtime.mkdir(parents=True, exist_ok=True)
    os.environ['QUEST_RUNTIME_DIR'] = str(runtime)
    os.environ['QUEST_CLOUD_MODE'] = 'true'
    os.environ['QUEST_LOCAL_ACCESS'] = 'false'
    os.environ['QUEST_HOST'] = '0.0.0.0'
    os.environ['QUEST_PORT'] = os.environ.get('PORT', '10000')
    auth = os.environ.get('QUEST_CODEX_AUTH_JSON', '')
    if not auth and os.environ.get('QUEST_CODEX_AUTH_B64'):
        auth = base64.b64decode(os.environ['QUEST_CODEX_AUTH_B64'], validate=True).decode()
    if auth:
        value = json.loads(auth)
        if not isinstance(value, dict):
            raise ValueError('QUEST_CODEX_AUTH_JSON должен содержать JSON объект.')
        codex_home = runtime / 'codex-home'
        codex_home.mkdir(mode=0o700, exist_ok=True)
        target = codex_home / 'auth.json'
        target.write_text(auth)
        target.chmod(0o600)
        os.environ['CODEX_HOME'] = str(codex_home)
    from app.server import main as run_server
    run_server()


if __name__ == '__main__':
    main()
