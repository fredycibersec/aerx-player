from aerx.core import netsafe
import pytest


@pytest.mark.parametrize('url', [
    'http://example.com/stream',
    'https://radio.example.es:8443/live.mp3?x=1',
    'HTTPS://EXAMPLE.COM/a',
])
def test_remote_url_ok(url):
    assert netsafe.is_remote_url(url)


@pytest.mark.parametrize('url', [
    '', None, 42, 'file:///etc/passwd', 'smb://nas/share/a.mp3', 'sftp://h/x',
    'javascript:alert(1)', 'http://', 'http:///nohost', ' http://example.com',
    'http://example.com/\nInjected: 1', 'http://' + 'a' * 3000 + '.com',
])
def test_remote_url_rejected(url):
    assert not netsafe.is_remote_url(url)
    with pytest.raises(ValueError):
        netsafe.require_remote(url)


def test_playable_uri():
    assert netsafe.is_playable_uri('https://example.com/a.mp3')
    assert netsafe.is_playable_uri('file:///home/u/M%C3%BAsica/a.mp3')
    assert not netsafe.is_playable_uri('file://otherhost/a.mp3')
    assert not netsafe.is_playable_uri('smb://nas/a.mp3')
    assert not netsafe.is_playable_uri('dvb://1')


def test_sanitize_station_normalizes():
    st = netsafe.sanitize_station({
        'name': '  Radio\nUno  ', 'url': ' https://r.example/live ', 'genre': 'Pop',
        'bitrate': '128', 'favicon': 'file:///etc/passwd', 'description': 'x' * 500,
        'favicon_url': 'https://r.example/logo.png', 'evil': 'ignored',
    })
    assert st == {
        'name': 'Radio Uno', 'url': 'https://r.example/live', 'genre': 'Pop',
        'bitrate': '128', 'favicon': '', 'description': 'x' * 200,
        'favicon_url': 'https://r.example/logo.png',
    }


@pytest.mark.parametrize('raw', [
    None, 'https://r.example', ['x'], {'url': 'file:///etc/passwd'}, {'name': 'sin url'},
])
def test_sanitize_station_rejects(raw):
    assert netsafe.sanitize_station(raw) is None


def test_sanitize_station_bad_bitrate_and_missing_name():
    st = netsafe.sanitize_station({'url': 'http://r.example/s', 'bitrate': 'abc'})
    assert st['bitrate'] == '' and st['name'] == 'r.example'


def test_sanitize_station_list():
    data = [{'url': 'http://a.example/1'}, 'basura', {'url': 'smb://x/y'}, None,
            {'url': 'https://b.example/2', 'name': {'nested': 'dict'}}]
    out = netsafe.sanitize_station_list(data)
    assert [s['url'] for s in out] == ['http://a.example/1', 'https://b.example/2']
    assert out[1]['name'] == 'b.example'
    with pytest.raises(ValueError):
        netsafe.sanitize_station_list({'url': 'http://a.example'})


@pytest.mark.parametrize('url,ext', [
    ('https://cdn.example/ep1.MP3?token=1', '.mp3'),
    ('https://cdn.example/ep1.m4a', '.m4a'),
    ('https://cdn.example/ep1.opus', '.opus'),
    ('https://cdn.example/evil.desktop', '.mp3'),
    ('https://cdn.example/evil.sh', '.mp3'),
    ('https://cdn.example/noext', '.mp3'),
    ('', '.mp3'),
])
def test_safe_audio_ext(url, ext):
    assert netsafe.safe_audio_ext(url) == ext


def test_trusted_release_url():
    repo = 'fredycibersec/aerx-player'
    assert netsafe.is_trusted_release_url(
        'https://github.com/fredycibersec/aerx-player/releases/download/v1.1/a.deb', repo)
    assert netsafe.is_trusted_release_url(
        'https://github.com/fredycibersec/aerx-player/releases/latest', repo)
    for bad in ('http://github.com/fredycibersec/aerx-player/releases/latest',
                'https://github.com.evil.example/fredycibersec/aerx-player/releases',
                'https://github.com/otro/aerx-player/releases/latest',
                'https://evil.example/fredycibersec/aerx-player/releases',
                'file:///tmp/x.deb', None):
        assert not netsafe.is_trusted_release_url(bad, repo)


def test_image_kind():
    assert netsafe.image_kind(b'\x89PNG\r\n\x1a\n....') == 'png'
    assert netsafe.image_kind(b'\xff\xd8\xff\xe0....') == 'jpeg'
    assert netsafe.image_kind(b'RIFF\x00\x00\x00\x00WEBPVP8 ') == 'webp'
    assert netsafe.image_kind(b'GIF89a...') == 'gif'
    assert netsafe.image_kind(b'\x00\x00\x01\x00\x01\x00') == 'ico'
    assert netsafe.image_kind(b'<svg xmlns=...') is None
    assert netsafe.image_kind(b'II*\x00tiff') is None
    assert netsafe.image_kind(None) is None


def test_is_safe_image_size_cap():
    assert netsafe.is_safe_image(b'\x89PNG\r\n\x1a\n' + b'0' * 100)
    assert not netsafe.is_safe_image(b'\x89PNG\r\n\x1a\n' + b'0' * netsafe.MAX_IMAGE_BYTES)
