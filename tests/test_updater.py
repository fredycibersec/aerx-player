"""Descarga y verificación del .deb de una release (sin red ni root)."""

import hashlib
import shutil
import subprocess

import pytest

from aerx.core import updater

REPO = 'fredycibersec/aerx-player'
BASE = f'https://github.com/{REPO}/releases/download/v9.9'


class FakeResponse:
    def __init__(self, body):
        self.body = body
        self.headers = {'Content-Length': str(len(body))}

    def __enter__(self):
        return self

    def __exit__(self, *_a):
        return False

    def raise_for_status(self):
        pass

    def iter_content(self, size):
        for i in range(0, len(self.body), size):
            yield self.body[i:i + size]


class FakeSession:
    def __init__(self, files):
        self.files = files
        self.requested = []

    def get(self, url, stream=False, timeout=None):
        self.requested.append(url)
        return FakeResponse(self.files[url])


def build_deb(tmp_path, package='aerx-player', version='9.9'):
    root = tmp_path / f'pkg-{package}-{version}'
    (root / 'DEBIAN').mkdir(parents=True)
    (root / 'DEBIAN' / 'control').write_text(
        f'Package: {package}\nVersion: {version}\nArchitecture: all\n'
        'Maintainer: Test <t@example.invalid>\nDescription: test\n')
    out = tmp_path / f'{package}_{version}.deb'
    subprocess.run(['dpkg-deb', '--root-owner-group', '--build', str(root), str(out)],
                   check=True, capture_output=True)
    return out.read_bytes()


def info_for(name='aerx-player_9.9_all.deb', version='9.9'):
    return {'version': version, 'deb_name': name,
            'deb_url': f'{BASE}/{name}', 'sums_url': f'{BASE}/SHA256SUMS'}


def sums(name, data):
    return (f'{"0" * 64}  otro.flatpak\n'
            f'{hashlib.sha256(data).hexdigest()}  {name}\n').encode()


needs_dpkg = pytest.mark.skipif(not shutil.which('dpkg-deb'), reason='sin dpkg-deb')


@needs_dpkg
def test_download_verified(tmp_path):
    deb = build_deb(tmp_path)
    info = info_for()
    session = FakeSession({info['deb_url']: deb,
                           info['sums_url']: sums(info['deb_name'], deb)})
    seen = []
    path = updater.download_update(info, tmp_path / 'dl', REPO, session=session,
                                   progress=lambda d, t: seen.append((d, t)))
    assert path.read_bytes() == deb
    assert seen[-1] == (len(deb), len(deb))
    assert updater.install_command(path)[:3] == ['pkexec', 'apt-get', 'install']
    assert updater.install_command(path)[-1] == str(path.resolve())


@needs_dpkg
@pytest.mark.parametrize('case', ['bad-hash', 'other-package', 'other-version', 'missing-sum'])
def test_download_rejected(tmp_path, case):
    info = info_for()
    deb = build_deb(tmp_path,
                    package='otro-paquete' if case == 'other-package' else 'aerx-player',
                    version='9.8' if case == 'other-version' else '9.9')
    listed = {'bad-hash': deb + b'x', 'missing-sum': None}.get(case, deb)
    sums_body = sums(info['deb_name'], listed) if listed is not None else b'abc  otro\n'
    session = FakeSession({info['deb_url']: deb, info['sums_url']: sums_body})
    with pytest.raises(updater.UpdateError):
        updater.download_update(info, tmp_path / 'dl', REPO, session=session)
    # Nada a medias en disco.
    assert not (tmp_path / 'dl').exists() or not list((tmp_path / 'dl').iterdir())


@pytest.mark.parametrize('info', [
    {**info_for(), 'deb_url': 'https://evil.example/aerx-player_9.9_all.deb'},
    {**info_for(), 'sums_url': 'https://github.com/otro/repo/releases/download/v9.9/SHA256SUMS'},
    {**info_for(), 'deb_name': '../../etc/aerx-player_9.9_all.deb'},
    {**info_for(), 'sums_url': None},
])
def test_untrusted_info_rejected_before_download(tmp_path, info):
    session = FakeSession({})
    with pytest.raises(updater.UpdateError):
        updater.download_update(info, tmp_path, REPO, session=session)
    assert session.requested == []


def test_size_cap(tmp_path, monkeypatch):
    monkeypatch.setattr(updater, 'MAX_SUMS_BYTES', 10)
    info = info_for()
    session = FakeSession({info['sums_url']: b'x' * 11})
    with pytest.raises(updater.UpdateError, match='grande'):
        updater.download_update(info, tmp_path, REPO, session=session)


def test_parse_sums_and_install_kind(tmp_path):
    h = 'a' * 64
    assert updater.parse_sums(f'{h} *aerx-player_1.2_all.deb\n', 'aerx-player_1.2_all.deb') == h
    with pytest.raises(updater.UpdateError):
        updater.parse_sums(f'{h}  aerx-player_1.2_all.deb.bak\n', 'aerx-player_1.2_all.deb')
    assert updater.install_kind(is_flatpak=True) == 'flatpak'
    assert updater.install_kind(app_dir=tmp_path) == 'source'
    assert not updater.can_self_update('source')
