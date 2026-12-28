from aerx.desktop.launcher import NEW_DESKTOP_ID as NEW
from aerx.desktop.launcher import OLD_DESKTOP_IDS as OLD
from aerx.desktop.launcher import replace_favorites


def installed(*ids):
    return lambda i: i in ids


def test_old_pin_replaced_in_place():
    favs = ['firefox.desktop', 'aerx-player.desktop', 'spotify.desktop']
    assert replace_favorites(favs, OLD, NEW, installed(NEW)) == \
        ['firefox.desktop', NEW, 'spotify.desktop']


def test_nothing_to_do():
    favs = ['firefox.desktop', NEW]
    assert replace_favorites(favs, OLD, NEW, installed(NEW)) is None
    assert replace_favorites(['firefox.desktop'], OLD, NEW, installed(NEW)) is None


def test_new_launcher_missing_or_old_still_installed():
    favs = ['aerx-player.desktop']
    assert replace_favorites(favs, OLD, NEW, installed()) is None
    assert replace_favorites(favs, OLD, NEW, installed(NEW, 'aerx-player.desktop')) is None


def test_no_duplicate_when_both_pinned():
    favs = ['aerx-player.desktop', 'x.desktop', NEW, 'es.aerx.player.desktop']
    assert replace_favorites(favs, OLD, NEW, installed(NEW)) == ['x.desktop', NEW]
