"""fetch_episodes contra un servidor HTTP local (sin red externa)."""

import http.server
import threading

import pytest

from aerx.core import podcasts

FEED = '''<?xml version="1.0" encoding="UTF-8"?>
<rss xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd"><channel>
<title>Canción del día</title><itunes:author>Radio Ñu</itunes:author>
<item><title>Episodio único</title><guid>g1</guid>
<enclosure url="https://cdn.example/ep1.mp3"/><itunes:duration>01:02:03</itunes:duration></item>
<item><title>Sin audio remoto</title><enclosure url="file:///etc/passwd"/></item>
</channel></rss>'''.encode('utf-8')


@pytest.fixture
def feed_server(monkeypatch):
    content_type = {'value': ''}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            if content_type['value']:
                self.send_header('Content-Type', content_type['value'])
            self.send_header('Content-Length', str(len(FEED)))
            self.end_headers()
            self.wfile.write(FEED)

        def log_message(self, *_args):
            pass

    srv = http.server.HTTPServer(('127.0.0.1', 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    for var in ('no_proxy', 'NO_PROXY'):
        monkeypatch.setenv(var, '127.0.0.1')
    yield f'http://127.0.0.1:{srv.server_port}/feed', content_type
    srv.shutdown()


def _fetch(url):
    done = threading.Event()
    out = {}

    def cb(result, err):
        out['result'], out['err'] = result, err
        done.set()

    podcasts.fetch_episodes(url, cb)
    assert done.wait(10)
    return out['result'], out['err']


@pytest.mark.parametrize('ctype', ['application/rss+xml', 'text/xml', '',
                                   'application/xml; charset=utf-8'])
def test_feed_without_charset_header(feed_server, ctype):
    url, content_type = feed_server
    content_type['value'] = ctype
    (meta, episodes), err = _fetch(url)
    assert err is None
    assert meta['name'] == 'Canción del día'
    assert meta['artist'] == 'Radio Ñu'
    assert [e['audio_url'] for e in episodes] == ['https://cdn.example/ep1.mp3']
    assert episodes[0]['duration_sec'] == 3723
