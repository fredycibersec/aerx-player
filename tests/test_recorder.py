"""Grabación de la radio contra un servidor ICY local (sin red externa)."""

import http.server
import threading

import pytest

from aerx.core.recorder import (
    IcyDemuxer, RecordingError, StreamRecorder, format_for, parse_stream_title,
    safe_filename,
)

METAINT = 1000


def icy_meta(title: str) -> bytes:
    body = f"StreamTitle='{title}';".encode('utf-8')
    n = -(-len(body) // 16)
    return bytes([n]) + body.ljust(n * 16, b'\0')


def icy_stream(blocks):
    """blocks: [(audio_byte, título o None)]; cada bloque son METAINT bytes."""
    out = bytearray()
    for byte, title in blocks:
        out += bytes([byte]) * METAINT
        out += icy_meta(title) if title is not None else b'\0'
    return bytes(out)


def test_demuxer_any_chunk_size():
    data = icy_stream([(1, 'A - Uno'), (2, None), (3, "B - Dos d'Or")])
    for size in (1, 7, 999, 1000, 1001, len(data)):
        demux = IcyDemuxer(METAINT)
        events = []
        for i in range(0, len(data), size):
            events += demux.feed(data[i:i + size])
        audio = b''.join(v for k, v in events if k == 'audio')
        assert audio == b'\1' * 1000 + b'\2' * 1000 + b'\3' * 1000
        assert [v for k, v in events if k == 'title'] == ['A - Uno', "B - Dos d'Or"]


def test_helpers():
    assert safe_filename('AC/DC: Back <in> Black?') == 'AC DC Back in Black'
    assert safe_filename('  ...  ') == 'sin título'
    long = safe_filename('漢字🎵' * 60)
    assert len(long.encode('utf-8')) <= 200 and long.startswith('漢字🎵')
    assert parse_stream_title(b"StreamTitle='Caf\xc3\xa9';StreamUrl='';") == 'Café'
    assert parse_stream_title(b"StreamTitle='Caf\xe9';") == 'Café'
    assert parse_stream_title(b"StreamUrl='x';") is None
    assert format_for('audio/mpeg') == ('.mp3', True)
    assert format_for('audio/aacp; charset=x') == ('.aac', True)
    assert format_for('application/ogg') == ('.ogg', False)
    assert format_for('application/octet-stream', 'https://x/live.mp3') == ('.mp3', True)
    assert format_for('audio/opus') == ('.opus', False)
    for evil in ('audio/desktop', 'audio/sh'):
        with pytest.raises(RecordingError):
            format_for(evil)
    for bad in ('audio/x-mpegurl', 'application/vnd.apple.mpegurl', 'text/html'):
        with pytest.raises(RecordingError):
            format_for(bad)


@pytest.fixture
def icy_server(monkeypatch):
    # Solo la primera conexión trae audio: las siguientes llegan vacías, como
    # una emisora caída, y la grabación se rinde tras MAX_RETRIES.
    state = {'body': b'', 'ctype': 'audio/mpeg', 'metaint': METAINT, 'served': 0}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header('Content-Type', state['ctype'])
            if self.headers.get('Icy-MetaData') == '1' and state['metaint']:
                self.send_header('icy-metaint', str(state['metaint']))
            body = state['body'] if state['served'] == 0 else b''
            state['served'] += 1
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args):
            pass

    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    for var in ('no_proxy', 'NO_PROXY'):
        monkeypatch.setenv(var, '127.0.0.1')
    yield f'http://127.0.0.1:{srv.server_port}/live', state
    srv.shutdown()


def record(url, tmp_path, split=True, stop_after_tracks=None):
    events = []
    done = threading.Event()

    def on_event(kind, info):
        events.append((kind, info))
        if kind == 'track' and stop_after_tracks and \
                sum(k == 'track' for k, _ in events) >= stop_after_tracks:
            rec.stop()
        if kind == 'stopped':
            done.set()

    rec = StreamRecorder(url, tmp_path, 'Radio: Prueba', on_event, split=split)
    rec.start()
    assert done.wait(30)
    return rec, events


def test_split_by_song_without_losing_audio(icy_server, tmp_path, monkeypatch):
    url, state = icy_server
    state['body'] = icy_stream([(1, 'Artista - Uno'), (2, 'Artista - Uno'),
                                (3, 'Otra/Banda - Dos'), (4, '')])
    monkeypatch.setattr('aerx.core.recorder.MAX_RETRIES', 1)
    rec, events = record(url, tmp_path)
    files = rec.files
    assert [p.parent.name for p in files] == ['Radio Prueba'] * 2
    assert files[0].name.endswith(' - Artista - Uno.mp3')
    assert files[1].name.endswith(' - Otra Banda - Dos.mp3')
    # El bloque anterior a cada título pertenece a la canción anterior.
    assert files[0].read_bytes() == b'\1' * 1000 + b'\2' * 1000 + b'\3' * 1000
    assert files[1].read_bytes() == b'\4' * 1000
    assert rec.bytes_written == 4000
    assert state['served'] == 2   # reconectó una vez y se rindió
    assert [k for k, _ in events] == ['track', 'track', 'error', 'stopped']


def test_no_split_and_no_metadata(icy_server, tmp_path, monkeypatch):
    url, state = icy_server
    monkeypatch.setattr('aerx.core.recorder.MAX_RETRIES', 1)
    state['body'] = icy_stream([(1, 'A - Uno'), (2, 'B - Dos')])
    rec, _ = record(url, tmp_path / 'a', split=False)
    assert len(rec.files) == 1 and rec.files[0].stat().st_size == 2000
    state.update(metaint=0, ctype='application/ogg', body=b'\5' * 5000, served=0)
    rec, _ = record(url, tmp_path / 'b')
    assert len(rec.files) == 1 and rec.files[0].suffix == '.ogg'
    assert rec.files[0].read_bytes() == b'\5' * 5000


def test_playlist_is_rejected(icy_server, tmp_path):
    url, state = icy_server
    state.update(ctype='audio/x-mpegurl', body=b'#EXTM3U\n')
    rec, events = record(url, tmp_path)
    assert rec.files == []
    assert events[0] == ('error', {'message': 'esta emisora no emite un stream que se pueda grabar'})
