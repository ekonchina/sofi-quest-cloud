import hashlib
import json
import re
import threading
import time
from .content import normalize
from .friends_gifts import GIFT_ORIGIN, gift_requester_question, OBSOLETE_AUDIO


def answer(text, *, tts=None, end=False):
    result = {"version": "1.0", "response": {"text": text[:1000], "end_session": end}}
    if tts:
        result["response"]["tts"] = tts
    return result


class Dialog:
    def __init__(self, cfg, store, content, brain):
        self.cfg, self.store, self.content, self.brain = cfg, store, content, brain
        self.delivery_lock = threading.Lock()
        self.request_locks = {}
        self.request_locks_guard = threading.Lock()

    def handle(self, payload, respond=None):
        started = time.monotonic()
        session = payload.get("session", {})
        if session.get("skill_id") != self.cfg.skill_id or not self.cfg.skill_id:
            return answer("Навык ещё подключается. Обратитесь к ведущей.", end=True)
        user = session.get("user", {}).get("user_id") or session.get("user_id", "")
        application = session.get("application", {}).get("application_id", "")
        if (self.cfg.alice_user and user != self.cfg.alice_user) or (self.cfg.alice_application and application != self.cfg.alice_application):
            return answer("Этот канал предназначен для другой игры.", end=True)
        delivery = hashlib.sha256(json.dumps([session.get("session_id"), session.get("message_id"), user, application]).encode()).hexdigest()
        with self.request_locks_guard:
            lock = self.request_locks.setdefault(delivery, threading.Lock())
        if not lock.acquire(timeout=max(0, self.cfg.codex_wait-(time.monotonic()-started))):
            return answer("Сверяю этот запрос. Через несколько секунд спросите: «Ответ готов?».")
        try:
            cached = self.store.cached(delivery)
            if cached:
                return cached
            result = (respond or self._handle)(payload, delivery, started)
            self.store.cache(delivery, result)
            return result
        finally:
            lock.release()

    def _handle(self, payload, key, started):
        request = payload.get("request", {})
        if request.get("type", "SimpleUtterance") != "SimpleUtterance":
            return answer("Скажите, что нужно проверить.")
        raw = str(request.get("original_utterance") or request.get("command") or "")[:1200]
        text = normalize(raw)
        game = self.store.get()
        clarification = game.get("clarification") or {}
        if clarification.get("epoch") != game["epoch"] or clarification.get("expires", 0) < time.time():
            clarification = {}
        if "передать сообщение" in text or "передай сообщение" in text:
            pending = game["pending"]
            if not pending:
                return answer("Новых сообщений пока нет. Я на связи.")
            clip_id = pending["clip"]
            if clip_id in OBSOLETE_AUDIO:
                return answer('Эта реплика заменена. Продолжайте по согласованному тексту в прогоне.')
            try:
                tts = self.content.tts(clip_id)
            except ValueError:
                return answer("Запись ещё подготавливается. Ведущая может включить её со своего устройства.")
            clip = self.content.clips[clip_id]
            # Запас на две полные реплики Алисы вокруг послания глашатая.
            claimed = self.store.claim_pending(key, clip["duration"] + (40 if clip_id == "A01" else 0), expected_id=pending["id"])
            return answer(clip["text"], tts=tts) if claimed else answer("Это сообщение уже передано. Я слушаю вас.")
        if not text:
            if game["intro_played"] or game["phase"] != "idle":
                return answer("Я на связи. Продолжаем с сохранённого места. Что вы хотите проверить?")
            return answer("Небесная канцелярия на связи. Личное сообщение запустит ведущая, а я помогу с вопросами и уликами.")
        if text in {"выход", "выйти", "хватит", "закрой навык"}:
            return answer("Прогресс сохранён. Возвращайтесь, когда понадобится моя помощь.", end=True)
        if text in {"пауза", "остановить игру", "мы идем в чан", "мы пошли в чан"}:
            return answer("Игру может поставить на паузу ведущая с пульта на Mac.")
        if text in {"продолжить", "мы вернулись", "продолжаем"}:
            return answer("Игру продолжит ведущая с пульта на Mac.")
        if text in {"ответ готов", "готово", "готов ответ", "повтори ответ"}:
            return self._job_reply()
        if gift_requester_question(raw):return answer(GIFT_ORIGIN)
        if re.search(r"\b(кажется|предполагаем|думаем|возможно|версия)\b", text):
            self.store.act("hypothesis", key, text=raw)
            return answer("Сохраняю это как вашу версию. Назовите документ или наблюдение, которым хотите её проверить.")
        observation = re.search(r"\b(нашли|нашла|нашел|найден|найдена|получили|достали|обнаружили|запомни|отметь)\b", text)
        observation = observation or re.fullmatch(r"на бабочке (?:есть )?метка 17", text)
        observation = observation or (clarification.get("kind") == "evidence" and len(text.split()) <= 5)
        negated = re.search(r"\bне\s+(нашли|нашла|нашел|найден|найдена|найдено|найдены|получили|достали|обнаружили)\b", text)
        if observation and not negated:
            matches = self.content.evidence_matches(text)
            if len(matches) > 1:
                scores = {e["id"]: max((len(normalize(a)) for a in e["aliases"] if normalize(a) in text), default=0) for e in matches}
                best = max(scores.values())
                matches = [e for e in matches if scores[e["id"]] == best]
            if len(matches) == 1:
                e = matches[0]
                self.store.act("evidence", key, evidence=e["id"])
                self.store.clarify()
                return answer("Отмечено: " + e["title"] + ". Что хотите проверить?")
            self.store.clarify("evidence")
            return answer("Уточните название находки. Например: пропуск, корешок архива или талон получателя.")
        if negated:
            return answer("Поняла: эту находку пока не отмечаю. Могу дать намёк — назовите задачу.")
        hint_reply = clarification.get("kind") == "hint" and (
            self.content.hint_match(text) or any(w in text for w in ["намек", "подсказ", "прям", "разгадк", "полный ответ"]))
        if hint_reply or any(w in text for w in ["подсказ", "намек", "прямой ответ", "разгадк", "кто украл", "кто винов"]):
            topic = self.content.hint_match(text)
            if not topic and clarification.get("kind") == "hint":
                topic = next((h for h in self.content.case["hints"] if h["id"] == clarification.get("topic")), None)
            if not topic:
                self.store.clarify("hint")
                return answer("По какой задаче нужна помощь: пропуск, бабочка, торговля, мотив, маршрут, шифр, встреча, личность или оригинал?")
            direct = any(w in text for w in ["прямой ответ", "прямую", "разгадк", "без намек", "скажи прямо", "полный ответ"])
            if topic["id"] == "H08" and not direct and ("кто украл" in text or "кто винов" in text):
                self.store.clarify("hint", topic["id"])
                return answer("Хотите намёк для доказательств или прямо назвать виновника с основаниями?")
            level = 3 if direct else min(3, game["hints"].get(topic["id"], 0) + 1)
            self.store.act("hint", key, evidence=topic["id"], chapter=level)
            self.store.clarify()
            clip = self.content.clips[f"{topic['id']}_L{level}"]
            try:
                tts = self.content.tts(clip["id"])
            except ValueError:
                tts = None
            return answer(clip["text"], tts=tts)
        job, event = self.brain.submit(raw)
        if job["question"] != raw:
            return answer("Ещё проверяю предыдущий вопрос. Спросите «Ответ готов?», затем задайте следующий.")
        budget = max(0, self.cfg.codex_wait - (time.monotonic() - started))
        event.wait(budget)
        return self._job_reply(job["id"])

    def _job_reply(self, job_id=None):
        job = self.store.job(job_id)
        if not job:
            return answer("Вопроса на проверке пока нет. Скажите, что вы хотите узнать.")
        if job["status"] == "cancelled":
            return answer("Мы уже перешли к другому действию. Задайте вопрос ещё раз с учётом найденного.")
        if job["status"] == "ready":
            return answer(job["result"]["reply"])
        return answer("Сверяю сведения архива. Через несколько секунд спросите: «Ответ готов?».")
