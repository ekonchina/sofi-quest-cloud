from dataclasses import dataclass
from pathlib import Path
import json
import os
import secrets
import shutil

ROOT = Path(__file__).resolve().parent.parent


@dataclass
class Config:
    root: Path = ROOT
    host: str = "127.0.0.1"
    port: int = 8788
    codex_wait: float = 3.0
    codex_timeout: float = 50.0
    skill_name: str = "Небесная канцелярия"
    skill_id: str = ""
    alice_user: str = ""
    alice_application: str = ""
    public_url: str = ""
    scenario_id: str = ""
    stop_scenario_id: str = ""
    yandex_token: str = ""
    codex_path: str = ""
    codex_enabled: bool = True
    admin_password: str = ""
    local_access: bool = True
    webhook_secret: str = ""
    passkey_origin: str = ""
    runtime_dir: str = ""
    cloud_mode: bool = False

    @property
    def runtime(self):
        return Path(self.runtime_dir) if self.runtime_dir else self.root / ".runtime"

    @classmethod
    def load(cls, root=ROOT):
        root = Path(root)
        runtime = Path(os.environ.get("QUEST_RUNTIME_DIR") or root / ".runtime")
        runtime.mkdir(mode=0o700, parents=True, exist_ok=True)
        private = runtime / "config.json"
        settings = json.loads(private.read_text()) if private.exists() else {}
        defaults = {"admin_password": secrets.token_urlsafe(18), "webhook_secret": secrets.token_urlsafe(28)}
        changed = False
        for k, v in defaults.items():
            if not settings.get(k):
                settings[k] = v
                changed = True
        if changed:
            private.write_text(json.dumps(settings, ensure_ascii=False, indent=2) + "\n")
            private.chmod(0o600)
        known = {k: v for k, v in settings.items() if k in cls.__dataclass_fields__ and k != "root"}
        for k in cls.__dataclass_fields__:
            if k == "root":
                continue
            value = os.environ.get("QUEST_" + k.upper())
            if value is not None:
                known[k] = value
        for k in ["port"]:
            if k in known:
                known[k] = int(known[k])
        for k in ["codex_wait", "codex_timeout"]:
            if k in known:
                known[k] = float(known[k])
        for key in ['codex_enabled', 'local_access', 'cloud_mode']:
            if isinstance(known.get(key), str):
                known[key] = known[key].lower() in {"1", "true", "yes"}
        cfg = cls(root=root, **known)
        if cfg.cloud_mode:
            required = ('QUEST_ADMIN_PASSWORD', 'QUEST_WEBHOOK_SECRET', 'QUEST_PUBLIC_URL')
            missing = [name for name in required if not os.environ.get(name)]
            if not os.environ.get('QUEST_DATABASE_URL') and not (
                os.environ.get('QUEST_TURSO_DATABASE_URL') and os.environ.get('QUEST_TURSO_AUTH_TOKEN')
            ):
                missing.append('QUEST_DATABASE_URL')
            if cfg.codex_enabled and not (
                os.environ.get('QUEST_CODEX_AUTH_JSON') or os.environ.get('QUEST_CODEX_AUTH_B64')
            ):
                missing.append('QUEST_CODEX_AUTH_B64')
            if missing:
                raise ValueError('Облачный запуск: отсутствуют ' + ', '.join(missing))
            if cfg.local_access:
                raise ValueError('Облачный запуск требует QUEST_LOCAL_ACCESS=false.')
            if not cfg.public_url.startswith('https://'):
                raise ValueError('Облачному запуску нужен HTTPS адрес.')
        if not cfg.codex_path:
            cfg.codex_path = shutil.which("codex") or "/Applications/ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex"
        return cfg

