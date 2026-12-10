"""Passkey verification for a future HTTPS console; not enabled by default."""
import hashlib
import json
import os
import secrets
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

from webauthn import (generate_authentication_options, generate_registration_options,
                      options_to_json, verify_authentication_response,
                      verify_registration_response)
from webauthn.helpers import base64url_to_bytes, bytes_to_base64url
from webauthn.helpers.structs import (AuthenticatorSelectionCriteria,
                                      PublicKeyCredentialDescriptor,
                                      UserVerificationRequirement)


class Passkeys:
    """Keep only public keys on the server; challenges are single-use and expire."""

    def __init__(self, path, origin, user_secret, *, clock=time.monotonic):
        parsed = urlsplit(origin)
        if parsed.scheme != 'https' or not parsed.hostname or parsed.path not in ('', '/') or parsed.query or parsed.fragment or parsed.username or parsed.password:
            raise ValueError('Для входа по отпечатку нужен точный HTTPS-адрес пульта.')
        self.origin = origin.rstrip('/')
        self.rp_id = parsed.hostname
        self.path = Path(path)
        self.user_id = hashlib.sha256(user_secret.encode()).digest()
        self.clock = clock
        self.lock = threading.RLock()
        self.pending = {}

    def _credentials(self):
        if not self.path.exists():
            return []
        data = json.loads(self.path.read_text())
        if not isinstance(data, list):
            raise ValueError('Повреждены данные ключей входа.')
        return data

    def _save(self, credentials):
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        temporary = self.path.with_name(self.path.name + '.' + secrets.token_hex(8))
        try:
            fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, 'w') as file:
                json.dump(credentials, file)
            os.replace(temporary, self.path)
        finally:
            temporary.unlink(missing_ok=True)

    def has_credentials(self):
        with self.lock:
            return bool(self._credentials())

    def _new_challenge(self, kind):
        now = self.clock()
        self.pending = {key: item for key, item in self.pending.items() if item[2] > now}
        if len(self.pending) >= 100:
            raise ValueError('Слишком много попыток входа. Попробуйте позже.')
        token = secrets.token_urlsafe(32)
        challenge = secrets.token_bytes(32)
        self.pending[token] = (kind, challenge, now + 120)
        return token, challenge

    def _take_challenge(self, token, kind):
        item = self.pending.pop(token, None)
        if not item or item[0] != kind or item[2] <= self.clock():
            raise ValueError('Время подтверждения истекло. Попробуйте ещё раз.')
        return item[1]

    def registration_options(self):
        """Caller must first authorize the current console administrator."""
        with self.lock:
            token, challenge = self._new_challenge('register')
            excluded = [PublicKeyCredentialDescriptor(id=base64url_to_bytes(c['id'])) for c in self._credentials()]
            options = generate_registration_options(
                rp_id=self.rp_id, rp_name='Квест Софи', user_name='Ведущая',
                user_id=self.user_id, challenge=challenge, exclude_credentials=excluded,
                authenticator_selection=AuthenticatorSelectionCriteria(user_verification=UserVerificationRequirement.REQUIRED))
            return {'token': token, 'options': json.loads(options_to_json(options))}

    def finish_registration(self, token, credential):
        """Caller must again authorize the current console administrator."""
        with self.lock:
            challenge = self._take_challenge(token, 'register')
            result = verify_registration_response(
                credential=credential, expected_challenge=challenge, expected_rp_id=self.rp_id,
                expected_origin=self.origin, require_user_verification=True)
            credentials = self._credentials()
            identifier = bytes_to_base64url(result.credential_id)
            if any(c['id'] == identifier for c in credentials):
                raise ValueError('Этот ключ уже добавлен.')
            credentials.append({'id': identifier, 'public_key': bytes_to_base64url(result.credential_public_key),
                                'sign_count': result.sign_count})
            self._save(credentials)

    def authentication_options(self):
        with self.lock:
            credentials = self._credentials()
            if not credentials:
                raise ValueError('Вход по отпечатку ещё не настроен.')
            token, challenge = self._new_challenge('authenticate')
            options = generate_authentication_options(
                rp_id=self.rp_id, challenge=challenge,
                allow_credentials=[PublicKeyCredentialDescriptor(id=base64url_to_bytes(c['id'])) for c in credentials],
                user_verification=UserVerificationRequirement.REQUIRED)
            return {'token': token, 'options': json.loads(options_to_json(options))}

    def finish_authentication(self, token, credential):
        with self.lock:
            challenge = self._take_challenge(token, 'authenticate')
            credentials = self._credentials()
            item = next((c for c in credentials if c['id'] == credential.get('id')), None)
            if item is None:
                raise ValueError('Ключ входа не найден.')
            result = verify_authentication_response(
                credential=credential, expected_challenge=challenge, expected_rp_id=self.rp_id,
                expected_origin=self.origin, credential_public_key=base64url_to_bytes(item['public_key']),
                credential_current_sign_count=item['sign_count'], require_user_verification=True)
            item['sign_count'] = result.new_sign_count
            self._save(credentials)
