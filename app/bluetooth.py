"""Local Mac playback pinned to a paired Bluetooth output, independently of Alice."""
import json
from pathlib import Path
import re
import subprocess
import threading
import tempfile


class StationAudio:
    def __init__(self, cfg):
        self.source = Path(__file__).with_name("station_audio.m")
        self.helper = cfg.runtime / "bin" / "station-audio"
        self.settings = cfg.runtime / "station-output.json"
        self.lock = threading.RLock()
        self.process = None
        self.play_id = None
        self.stopped = False

    def _binary(self):
        if not self.helper.exists() or self.helper.stat().st_mtime < self.source.stat().st_mtime:
            self.helper.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=self.helper.parent) as directory:
                binary = Path(directory) / "station-audio"
                result = subprocess.run(
                    ["/usr/bin/clang", "-fobjc-arc", str(self.source), "-framework", "Foundation",
                     "-framework", "AVFAudio", "-framework", "CoreAudio", "-o", str(binary)],
                    capture_output=True, timeout=60)
                if result.returncode:
                    raise ValueError("Не удалось подготовить проигрыватель Bluetooth на Mac.")
                binary.replace(self.helper)
        return self.helper

    def _devices(self):
        result = subprocess.run([self._binary(), "list"], capture_output=True, timeout=6, check=True)
        return json.loads(result.stdout)

    def _selected(self):
        return json.loads(self.settings.read_text()) if self.settings.exists() else None

    def _remember(self, device):
        temp = self.settings.with_suffix(".tmp")
        temp.write_text(json.dumps(device, ensure_ascii=False))
        temp.replace(self.settings)

    def outputs(self, select=None):
        with self.lock:
            devices = self._devices()
            saved = self._selected()
            if select is not None:
                target = next((item for item in devices if item["uid"] == select), None)
                if not target:
                    raise ValueError("Колонка отключилась. Подключи её к Mac по Bluetooth.")
                if self.process and self.process.poll() is None:
                    raise ValueError("Сначала останови воспроизведение.")
                self._remember(target)
                saved = target
            elif not saved:
                # macOS commonly adds a short pairing suffix to the product name.
                models = [d for d in devices if re.fullmatch(
                    r"(?:(?:яндекс|yandex)[ ._-]*)?(?:станция|station)[ _-]*(?:мини|mini)[ _-]*3[ _-]*(?:про|pro)(?:[ _-][a-z0-9]{2,8})?",
                    d["name"], re.IGNORECASE)]
                if len(models) == 1:
                    saved = models[0]
                    self._remember(saved)
            return {"devices": devices, "selected": saved,
                    "connected": bool(saved and any(d["uid"] == saved["uid"] for d in devices))}

    def status(self, play_id):
        with self.lock:
            if play_id != self.play_id or self.stopped or not self.process:
                return {"status": "stopped"}
            code = self.process.poll()
            return {"status": {None: "playing", 0: "ended", 2: "disconnected"}.get(code, "error")}

    def play(self, play_id, path):
        if not isinstance(play_id, str) or not re.fullmatch(r"[a-zA-Z0-9-]{12,80}", play_id):
            raise ValueError("Неверный идентификатор воспроизведения.")
        with self.lock:
            if play_id == self.play_id:
                return self.status(play_id)
            if self.process and self.process.poll() is None:
                raise ValueError("На Станции уже звучит запись из пульта.")
            output = self.outputs()
            if not output["connected"]:
                raise ValueError("Подключи Станцию Мини 3 Про в настройках Bluetooth на Mac.")
            self.process = subprocess.Popen([self._binary(), "play", output["selected"]["uid"], path],
                                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                            stderr=subprocess.DEVNULL)
            self.play_id = play_id
            self.stopped = False
            return self.status(play_id)

    def stop(self, play_id):
        with self.lock:
            if play_id == self.play_id and self.process and self.process.poll() is None:
                self.process.terminate()
                try:
                    self.process.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait()
                self.stopped = True
            return self.status(play_id)
