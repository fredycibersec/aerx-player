"""Actualización de la instalación .deb desde GitHub Releases, sin GTK.

Pasos: descargar SHA256SUMS y el .deb de la release (solo desde el propio
repositorio, con tope de tamaño), comprobar que la suma coincide y que el
paquete es aerx-player en la versión anunciada, e instalarlo con
`pkexec apt-get install`, que pide la contraseña de administrador y resuelve
dependencias nuevas. Sin root no se puede instalar un .deb, así que nunca es
silencioso: el usuario lo pide con un botón y lo autoriza.

Flatpak se actualiza con Flathub/`flatpak update`, y una copia del código
fuente con git: en esos casos no se ofrece.
"""

import hashlib
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Callable

from aerx.i18n import _

from . import netsafe

PKG_NAME = 'aerx-player'
DEB_INSTALL_DIR = Path('/usr/share/aerx-player')
MAX_DEB_BYTES = 100 * 1024 * 1024
MAX_SUMS_BYTES = 64 * 1024
_DEB_NAME = re.compile(r'^aerx-player_[0-9A-Za-z.+~-]+_all\.deb$')

# pkexec: 126 = el usuario canceló el diálogo, 127 = no autorizado.
PKEXEC_CANCELLED = (126, 127)


class UpdateError(Exception):
    pass


def install_kind(app_dir: Path | None = None, is_flatpak: bool = False) -> str:
    """'flatpak', 'deb' (instalado con el paquete) o 'source'."""
    if is_flatpak:
        return 'flatpak'
    if app_dir is None:
        app_dir = Path(__file__).resolve().parent.parent.parent
    if Path(app_dir) == DEB_INSTALL_DIR and shutil.which('dpkg-query'):
        try:
            out = subprocess.run(
                ['dpkg-query', '-W', '-f=${Status}', PKG_NAME],
                capture_output=True, text=True, timeout=5)
            if out.returncode == 0 and out.stdout.endswith('installed'):
                return 'deb'
        except (OSError, subprocess.SubprocessError):
            pass
    return 'source'


def can_self_update(kind: str) -> bool:
    return kind == 'deb' and bool(shutil.which('pkexec')) and bool(shutil.which('apt-get'))


def parse_sums(text: str, filename: str) -> str:
    """Suma SHA-256 de `filename` en un SHA256SUMS (formato de sha256sum)."""
    for line in text.splitlines():
        parts = line.strip().split()
        if len(parts) == 2 and parts[1].lstrip('*') == filename:
            digest = parts[0].lower()
            if re.fullmatch(r'[0-9a-f]{64}', digest):
                return digest
    raise UpdateError(_('SHA256SUMS no incluye {filename}').format(filename=filename))


def _check_url(url: str, repo: str):
    if not netsafe.is_trusted_release_url(url, repo):
        raise UpdateError(_('el enlace de la actualización no es del repositorio oficial'))


def _download(session, url: str, dest: Path | None, limit: int,
              progress: Callable[[int, int], None] | None = None,
              cancelled: Callable[[], bool] = lambda: False):
    """Descarga `url`; a `dest` si se da (devuelve el SHA-256) o a memoria
    (devuelve los bytes)."""
    with session.get(url, stream=True, timeout=30) as r:
        r.raise_for_status()
        total = int(r.headers.get('Content-Length') or 0)
        if total > limit:
            raise UpdateError(_('la descarga es demasiado grande'))
        digest = hashlib.sha256()
        chunks, done = [], 0
        out = open(dest, 'wb') if dest else None
        try:
            for chunk in r.iter_content(256 * 1024):
                if cancelled():
                    raise UpdateError(_('descarga cancelada'))
                done += len(chunk)
                if done > limit:
                    raise UpdateError(_('la descarga es demasiado grande'))
                digest.update(chunk)
                if out:
                    out.write(chunk)
                else:
                    chunks.append(chunk)
                if progress:
                    progress(done, total)
        finally:
            if out:
                out.close()
    return digest.hexdigest() if dest else b''.join(chunks)


def deb_fields(path: Path) -> dict:
    out = subprocess.run(['dpkg-deb', '-f', str(path), 'Package', 'Version'],
                         capture_output=True, text=True, timeout=20)
    if out.returncode != 0:
        raise UpdateError(_('el archivo descargado no es un paquete .deb válido'))
    fields = {}
    for line in out.stdout.splitlines():
        key, _sep, value = line.partition(':')
        fields[key.strip()] = value.strip()
    return fields


def download_update(info: dict, dest_dir: Path, repo: str, session=None,
                    progress=None, cancelled=lambda: False) -> Path:
    """Descarga y verifica el .deb de `info` (de update_check). Devuelve la
    ruta del paquete ya comprobado; lanza UpdateError si algo no cuadra."""
    deb_url, sums_url = info.get('deb_url'), info.get('sums_url')
    name = info.get('deb_name') or ''
    if not (deb_url and sums_url and _DEB_NAME.match(name)):
        raise UpdateError(_('la release no trae el paquete .deb y su SHA256SUMS'))
    _check_url(deb_url, repo)
    _check_url(sums_url, repo)
    if session is None:
        import requests
        session = requests.Session()
        session.headers['User-Agent'] = 'AERxPlayer-Updater'

    expected = parse_sums(
        _download(session, sums_url, None, MAX_SUMS_BYTES).decode('utf-8', 'replace'), name)

    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    # apt lee el paquete como el usuario _apt: carpeta y archivo legibles.
    os.chmod(dest_dir, 0o755)
    path = dest_dir / name
    try:
        actual = _download(session, deb_url, path, MAX_DEB_BYTES, progress, cancelled)
        if actual != expected:
            raise UpdateError(
                _('la suma SHA-256 del paquete no coincide: descarga corrupta o manipulada'))
        fields = deb_fields(path)
        if fields.get('Package') != PKG_NAME:
            raise UpdateError(_('el paquete descargado no es ÆRx Player'))
        version = info.get('version', '')
        if version and fields.get('Version') != version:
            raise UpdateError(_('el paquete es la versión {found}, no la {expected}').format(
                found=fields.get('Version'), expected=version))
        os.chmod(path, 0o644)
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    return path


def install_command(path: Path) -> list[str]:
    # Ruta absoluta: apt-get solo trata el argumento como archivo si lleva «/».
    return ['pkexec', 'apt-get', 'install', '-y', '--no-remove', str(Path(path).resolve())]
