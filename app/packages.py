"""Подписи игровых пакетов из общей карты подготовки."""
import json
from pathlib import Path


_source = Path(__file__).resolve().parents[1] / 'materials/house/packages.json'
PACKAGES = {p['label']: {'number':p['label'], 'title':p['title'], 'contents':p['contents'],
                        'display_label':p.get('display_label') or f"Свёрток {p['label']} ({p['contents'].rstrip('.')})"}
            for p in json.loads(_source.read_text())['packages']}


def package_label(number):
    return PACKAGES[number]['display_label']


def game_package_label(number, contents=False):
    package=PACKAGES[number]
    return package['title'] + (' ('+package['contents'].rstrip('.')+')' if contents else '')
