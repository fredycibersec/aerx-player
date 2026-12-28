"""Importar y exportar suscripciones de podcasts en OPML 2.0.

OPML es el formato que entienden casi todos los clientes de podcasts
(AntennaPod, Pocket Casts, Apple Podcasts, gPodder…): una lista de
<outline type="rss" xmlUrl="…"> dentro de <body>, a veces agrupadas en
carpetas (outlines anidados).
"""

import datetime
from xml.sax.saxutils import quoteattr

from . import netsafe

from aerx.i18n import _

try:
    from defusedxml import ElementTree as ET
except ImportError:  # mismo criterio que podcasts.py
    import xml.etree.ElementTree as ET

MAX_OPML_BYTES = netsafe.MAX_IMPORT_BYTES
MAX_FEEDS = 2000
_MAX_NAME = 200


def _attr(el, *names) -> str:
    for name in names:
        value = ' '.join((el.get(name) or '').split())
        if value:
            return value[:_MAX_NAME]
    return ''


def parse_opml(data) -> list[dict]:
    """Devuelve [{feed_url, name, artwork_url}] de un OPML (bytes o str).

    Solo acepta feeds http(s), quita duplicados y recorre las carpetas.
    Lanza ValueError si el fichero no es OPML o es demasiado grande."""
    if isinstance(data, str):
        data = data.encode('utf-8')
    if len(data) > MAX_OPML_BYTES:
        raise ValueError(_('el fichero es demasiado grande'))
    try:
        root = ET.fromstring(data)
    except Exception as exc:
        raise ValueError(_('no es un XML válido ({error})').format(error=exc)) from None
    if root.tag.lower() != 'opml':
        raise ValueError(_('no es un fichero OPML'))
    body = root.find('body')
    if body is None:
        raise ValueError(_('el OPML no tiene <body>'))

    feeds, seen = [], set()
    for el in body.iter('outline'):
        url = (el.get('xmlUrl') or el.get('xmlurl') or '').strip()
        if not url or url in seen or not netsafe.is_remote_url(url):
            continue
        seen.add(url)
        artwork = (el.get('imageUrl') or '').strip()
        feeds.append({
            'feed_url':    url,
            'name':        _attr(el, 'text', 'title') or url,
            'artwork_url': artwork if netsafe.is_remote_url(artwork) else '',
        })
        if len(feeds) >= MAX_FEEDS:
            break
    return feeds


def build_opml(subscriptions, title: str | None = None,
               now: datetime.datetime | None = None) -> str:
    """OPML 2.0 con una entrada por suscripción que tenga feed http(s)."""
    if title is None:
        title = _('Suscripciones de ÆRx Player')
    now = now or datetime.datetime.now(datetime.timezone.utc)
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<opml version="2.0">',
        '  <head>',
        f'    <title>{_text(title)}</title>',
        f'    <dateCreated>{now.strftime("%a, %d %b %Y %H:%M:%S %z")}</dateCreated>',
        '  </head>',
        '  <body>',
    ]
    for sub in subscriptions:
        url = sub.get('feed_url', '')
        if not netsafe.is_remote_url(url):
            continue
        name = sub.get('name') or url
        attrs = (f'type="rss" text={quoteattr(name)} title={quoteattr(name)} '
                 f'xmlUrl={quoteattr(url)}')
        if netsafe.is_remote_url(sub.get('artwork_url', '')):
            attrs += f' imageUrl={quoteattr(sub["artwork_url"])}'
        lines.append(f'    <outline {attrs}/>')
    lines += ['  </body>', '</opml>', '']
    return '\n'.join(lines)


def _text(value: str) -> str:
    return (value.replace('&', '&amp;').replace('<', '&lt;')
                 .replace('>', '&gt;'))
