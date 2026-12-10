"""Official Yandex Smart Home scenario execution; no home server dependency."""
import json
import urllib.error
import urllib.request


class Transport:
    def __init__(self, cfg, opener=None):
        self.cfg = cfg
        self.opener = opener or urllib.request.urlopen

    @property
    def configured(self):
        return bool(self.cfg.scenario_id and self.cfg.yandex_token)

    def launch(self, stop=False):
        scenario = self.cfg.stop_scenario_id if stop else self.cfg.scenario_id
        if not scenario or not self.cfg.yandex_token:
            raise ValueError("Запуск колонки пока не подключён")
        return self._run_scenario(scenario)

    def quest_scenario(self):
        if not self.cfg.yandex_token:
            raise ValueError("Подключи в пульте доступ к умному дому Яндекса.")
        data = self._request("user/info")
        matches = [s for s in data.get("scenarios", [])
                   if " ".join(s.get("name", "").casefold().split()) == "квест софи"]
        if not matches:
            raise ValueError("Создай сценарий «Квест Софи» в приложении «Дом с Алисой».")
        if len(matches) != 1:
            raise ValueError("В Доме с Алисой несколько сценариев «Квест Софи». Оставь это название у одного.")
        if matches[0].get("is_active") is False:
            raise ValueError("Включи сценарий «Квест Софи» в приложении «Дом с Алисой».")
        return matches[0]["id"]

    def launch_quest(self):
        return self._run_scenario(self.quest_scenario())

    def _run_scenario(self, scenario):
        if not all(c.isalnum() or c in "-_" for c in scenario):
            raise ValueError("Неверный идентификатор сценария")
        return self._request(f"scenarios/{scenario}/actions", data=b"")

    def _request(self, path, data=None):
        req = urllib.request.Request("https://api.iot.yandex.net/v1.0/" + path, data=data,
                                     headers={"Authorization": "Bearer " + self.cfg.yandex_token})
        try:
            with self.opener(req, timeout=5) as response:
                result = json.loads(response.read())
                if response.status == 200 and result.get("status") == "ok":
                    return result
        except urllib.error.HTTPError as exc:
            raise ValueError(f"Яндекс отклонил запрос к умному дому (код {exc.code}).") from exc
        except (OSError, ValueError) as exc:
            raise ValueError("Умный дом Яндекса не ответил. Проверь подключение Mac к интернету.") from exc
        raise ValueError("Яндекс не подтвердил команду умного дома.")

