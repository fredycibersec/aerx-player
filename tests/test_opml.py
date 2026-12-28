import pytest

from aerx.core.opml import build_opml, parse_opml

SAMPLE = b"""<?xml version="1.0" encoding="utf-8"?>
<opml version="1.0">
  <head><title>AntennaPod</title></head>
  <body>
    <outline text="Ciencia">
      <outline type="rss" text="Podcast A" xmlUrl="https://a.example/feed.xml"
               imageUrl="https://a.example/a.jpg"/>
      <outline type="rss" title="Podcast B" xmlUrl="http://b.example/rss"/>
    </outline>
    <outline type="rss" text="Duplicado" xmlUrl="https://a.example/feed.xml"/>
    <outline type="rss" text="Local" xmlUrl="file:///etc/passwd"/>
    <outline type="rss" text="Imagen mala" xmlUrl="https://c.example/rss"
             imageUrl="javascript:alert(1)"/>
  </body>
</opml>"""


def test_parse_nested_dedup_and_unsafe_urls():
    feeds = parse_opml(SAMPLE)
    assert [f['feed_url'] for f in feeds] == [
        'https://a.example/feed.xml', 'http://b.example/rss', 'https://c.example/rss']
    assert feeds[0]['name'] == 'Podcast A'
    assert feeds[0]['artwork_url'] == 'https://a.example/a.jpg'
    assert feeds[1]['name'] == 'Podcast B'
    assert feeds[2]['artwork_url'] == ''


def test_roundtrip_escapes_names():
    subs = [{'feed_url': 'https://x.example/rss?a=1&b=2', 'name': 'Q&A "en" <directo>',
             'artwork_url': 'https://x.example/i.png'},
            {'feed_url': 'ftp://nope', 'name': 'descartado'}]
    feeds = parse_opml(build_opml(subs))
    assert feeds == [{'feed_url': 'https://x.example/rss?a=1&b=2',
                      'name': 'Q&A "en" <directo>',
                      'artwork_url': 'https://x.example/i.png'}]


@pytest.mark.parametrize('data', [b'no es xml', b'<rss><channel/></rss>', b'<opml/>'])
def test_rejects_non_opml(data):
    with pytest.raises(ValueError):
        parse_opml(data)
