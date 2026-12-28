"""Check GitHub Releases for a newer ÆRx Player version."""

import json
from . import netsafe
import re
import threading
from typing import Callable

_USER_AGENT = 'AERxPlayer-UpdateCheck/1.0 (+https://github.com/fredycibersec/aerx-player)'

try:
    import requests as _requests
    _SESSION = _requests.Session()
    _SESSION.headers['User-Agent'] = _USER_AGENT

    def _get_json(url):
        netsafe.require_remote(url)
        r = _SESSION.get(url, timeout=6)
        r.raise_for_status()
        return r.json()
except ImportError:
    import urllib.request

    def _get_json(url):
        netsafe.require_remote(url)
        req = urllib.request.Request(url, headers={'User-Agent': _USER_AGENT})
        with urllib.request.urlopen(req, timeout=6) as r:
            return json.loads(r.read())


GITHUB_REPO       = 'fredycibersec/aerx-player'
RELEASES_API_URL  = f'https://api.github.com/repos/{GITHUB_REPO}/releases/latest'
RELEASES_PAGE_URL = f'https://github.com/{GITHUB_REPO}/releases/latest'


_LEADING_DIGITS = re.compile(r'^\d+')


def _parse_version(v: str) -> tuple:
    """Extrae solo el prefijo numérico de cada segmento separado por ".".

    Coger TODOS los dígitos del segmento (aunque estén tras un sufijo como
    "-beta2") mezclaría el número de versión real con el del sufijo (p.ej.
    "5-post3" -> dígitos "53" -> 53, que compararía por encima de "15").
    Cortando en el primer carácter no numérico, "5-post3" y "5" comparan
    igual, y el sufijo simplemente no participa en el orden.
    """
    v = (v or '').strip()
    if v[:1].lower() == 'v':
        v = v[1:]
    parts = []
    for p in v.split('.'):
        m = _LEADING_DIGITS.match(p)
        parts.append(int(m.group()) if m else 0)
    return tuple(parts) if parts else (0,)


def is_newer(latest: str, current: str) -> bool:
    return _parse_version(latest) > _parse_version(current)


def _run(fn, *args):
    threading.Thread(target=fn, args=args, daemon=True).start()


def check_latest(current_version: str, callback: Callable):
    """Background check against GitHub Releases; callback(info|None, error_str|None).

    info keys: version, tag, download_url (.deb asset if present, else the
    release page), page_url, is_newer (bool vs. current_version), and for
    the in-app updater deb_name/deb_url/sums_url (None when missing).
    """
    def _work():
        try:
            data = _get_json(RELEASES_API_URL)
            tag = data.get('tag_name', '')
            version = tag[1:] if tag[:1].lower() == 'v' else tag

            download_url = deb_name = sums_url = None
            for asset in data.get('assets') or []:
                name = asset.get('name', '')
                if name.endswith('.deb') and not deb_name:
                    deb_name = name
                    download_url = asset.get('browser_download_url')
                elif name == 'SHA256SUMS':
                    sums_url = asset.get('browser_download_url')

            info = {
                'version':      version,
                'tag':          tag,
                'download_url': download_url or data.get('html_url') or RELEASES_PAGE_URL,
                'page_url':     data.get('html_url') or RELEASES_PAGE_URL,
                'deb_name':     deb_name,
                'deb_url':      download_url,
                'sums_url':     sums_url,
                'is_newer':     is_newer(tag or version, current_version),
            }
            callback(info, None)
        except Exception as exc:
            callback(None, str(exc))

    _run(_work)
