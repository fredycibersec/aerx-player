import base64
import shutil
from pathlib import Path

import pytest

mutagen = pytest.importorskip('mutagen')

from aerx.core import metadata  # noqa: E402
from mutagen.flac import FLAC, Picture  # noqa: E402
from mutagen.id3 import APIC, ID3  # noqa: E402
from mutagen.oggopus import OggOpus  # noqa: E402
from mutagen.oggvorbis import OggVorbis  # noqa: E402

FIX = Path(__file__).parent / 'fixtures'
COVER = (FIX / 'cover.png').read_bytes()
BACK = b'\xff\xd8\xff\xe0back-cover'


@pytest.fixture
def copy(tmp_path):
    def _copy(name):
        dst = tmp_path / name
        shutil.copy(FIX / name, dst)
        return str(dst)
    return _copy


def _picture(data, ptype, mime='image/png'):
    pic = Picture()
    pic.data, pic.type, pic.mime = data, ptype, mime
    return pic


def test_no_cover(copy):
    for name in ('silence.mp3', 'silence.ogg', 'silence.flac', 'silence.opus'):
        tags = metadata.read_tags(copy(name))
        assert tags['cover_data'] is None
        assert tags['title'] == 'silence'


def test_mp3_prefers_front_cover(copy):
    path = copy('silence.mp3')
    id3 = ID3(path)
    id3.add(APIC(encoding=3, mime='image/jpeg', type=4, desc='back', data=BACK))
    id3.add(APIC(encoding=3, mime='image/png', type=3, desc='front', data=COVER))
    id3.save(path)
    assert metadata.read_tags(path)['cover_data'] == COVER


def test_flac_picture(copy):
    path = copy('silence.flac')
    audio = FLAC(path)
    audio.add_picture(_picture(BACK, 4, 'image/jpeg'))
    audio.add_picture(_picture(COVER, 3))
    audio.save()
    assert metadata.read_tags(path)['cover_data'] == COVER


@pytest.mark.parametrize('name,cls', [('silence.ogg', OggVorbis), ('silence.opus', OggOpus)])
def test_ogg_metadata_block_picture(copy, name, cls):
    # Antes no se leía: la carátula de Ogg va en base64 dentro de un comentario.
    path = copy(name)
    audio = cls(path)
    audio['metadata_block_picture'] = [
        base64.b64encode(_picture(COVER, 3).write()).decode('ascii')]
    audio.save()
    assert metadata.read_tags(path)['cover_data'] == COVER


def test_write_then_read_roundtrip(copy):
    path = copy('silence.mp3')
    metadata.write_tags(path, 'Título', 'Artista', 'Álbum', '3', COVER, 'image/png')
    tags = metadata.read_tags(path)
    assert (tags['title'], tags['artist'], tags['album']) == ('Título', 'Artista', 'Álbum')
    assert tags['cover_data'] == COVER


def test_missing_file_does_not_raise(tmp_path):
    tags = metadata.read_tags(str(tmp_path / 'no-existe.mp3'))
    assert tags['cover_data'] is None
