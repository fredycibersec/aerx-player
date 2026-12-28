from aerx.core.history import SongHistory, split_icy_title


def test_split_icy_title():
    assert split_icy_title('Queen - Bohemian Rhapsody') == ('Queen', 'Bohemian Rhapsody')
    assert split_icy_title('  AC/DC  –  Thunderstruck ') == ('AC/DC', 'Thunderstruck')
    assert split_icy_title('Jay-Z - 99 Problems') == ('Jay-Z', '99 Problems')
    assert split_icy_title('Noticias') == ('', 'Noticias')
    assert split_icy_title(' - Solo título') == ('', '- Solo título')


def test_add_splits_and_orders_newest_first():
    h = SongHistory()
    assert h.add('Queen - Bohemian Rhapsody', station='Rock FM', when=1)
    assert h.add('Muse - Uprising', station='Rock FM', when=2)
    assert [e['title'] for e in h.entries] == ['Uprising', 'Bohemian Rhapsody']
    assert h.entries[0]['artist'] == 'Muse'
    assert SongHistory.as_text(h.entries[0]) == 'Muse - Uprising'


def test_add_keeps_explicit_artist():
    h = SongHistory()
    h.add('Song - with dash', artist='Band', station='S')
    assert h.entries[0]['artist'] == 'Band'
    assert h.entries[0]['title'] == 'Song - with dash'


def test_rejects_empty_station_name_and_repeats():
    h = SongHistory()
    assert not h.add('', station='Rock FM')
    assert not h.add('ROCK FM', station='Rock FM')
    assert h.add('Queen - Bohemian Rhapsody', station='Rock FM')
    assert not h.add('queen -  bohemian rhapsody', station='Rock FM')
    # La misma canción en otra emisora sí cuenta.
    assert h.add('Queen - Bohemian Rhapsody', station='Kiss FM')
    # Vuelve a Rock FM: su última canción sigue siendo la misma.
    assert not h.add('Queen - Bohemian Rhapsody', station='Rock FM')
    assert len(h.entries) == 2


def test_max_entries_and_roundtrip():
    h = SongHistory(max_entries=3)
    for i in range(5):
        h.add(f'Artist - Song {i}', station='S', when=i)
    assert [e['title'] for e in h.entries] == ['Song 4', 'Song 3', 'Song 2']
    again = SongHistory(h.to_list() + [{'title': ''}, 'basura', {'title': 'X'}], max_entries=3)
    assert again.to_list() == h.to_list()
    h.clear()
    assert h.entries == []


def test_malformed_saved_entries_do_not_crash():
    h = SongHistory([{'title': 'a', 'time': 'abc'}, {'title': 'b', 'time': 1e300},
                     {'title': 'c', 'time': float('nan')}, 'x', None, {'title': 'd', 'time': 5}])
    assert [(e['title'], e['time']) for e in h.entries] == [('a', 0), ('b', 0), ('c', 0), ('d', 5)]
    assert SongHistory({'title': 'a'}).entries == []
    assert SongHistory(7).entries == []
