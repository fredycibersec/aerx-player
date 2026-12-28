from aerx.core import podcasts
import pytest

FEED = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd">
<channel>
  <title>Podcast de prueba</title>
  <itunes:author>Autora</itunes:author>
  <itunes:image href="file:///etc/passwd"/>
  <item>
    <title>Bueno</title><guid>ep-1</guid>
    <enclosure url="https://cdn.example/ep1.mp3" type="audio/mpeg"/>
    <itunes:duration>1:02:03</itunes:duration>
    <itunes:image href="https://cdn.example/ep1.jpg"/>
  </item>
  <item>
    <title>Local</title><guid>ep-2</guid>
    <enclosure url="file:///home/usuario/.ssh/id_rsa" type="audio/mpeg"/>
  </item>
  <item>
    <title>SMB</title><guid>ep-3</guid>
    <enclosure url="smb://nas/share/a.mp3" type="audio/mpeg"/>
  </item>
  <item>
    <title>Sin enclosure</title><guid>ep-4</guid>
  </item>
</channel>
</rss>"""

BOMB = """<?xml version="1.0"?>
<!DOCTYPE lolz [<!ENTITY lol "lol"><!ENTITY lol2 "&lol;&lol;&lol;&lol;&lol;">]>
<rss><channel><title>&lol2;</title></channel></rss>"""


@pytest.fixture
def sync(monkeypatch):
    monkeypatch.setattr(podcasts, '_run', lambda fn, *a: fn(*a))

    def _feed(text):
        monkeypatch.setattr(podcasts, '_get_bytes', lambda url: text.encode('utf-8'))
        out = {}
        podcasts.fetch_episodes('https://feed.example/rss',
                                lambda res, err: out.update(res=res, err=err))
        return out
    return _feed


def test_only_http_episodes(sync):
    out = sync(FEED)
    assert out['err'] is None
    show, episodes = out['res']
    assert [e['title'] for e in episodes] == ['Bueno']
    assert episodes[0]['duration_sec'] == 3723
    assert episodes[0]['artwork_url'] == 'https://cdn.example/ep1.jpg'
    # La imagen del programa era file:// y se descarta.
    assert show['artwork_url'] == ''


@pytest.mark.skipif(not podcasts.HAS_DEFUSEDXML, reason='requiere defusedxml')
def test_entities_rejected(sync):
    out = sync(BOMB)
    assert out['res'] == (None, None)
    assert out['err']


def test_http_helpers_refuse_other_schemes():
    for fn in (podcasts._get_bytes, lambda u: podcasts._get_json(u)):
        with pytest.raises(ValueError):
            fn('file:///etc/passwd')
