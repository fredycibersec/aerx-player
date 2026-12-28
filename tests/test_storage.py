import json

from aerx import storage


def test_load_config_ignores_non_object(tmp_path, monkeypatch):
    cfg = tmp_path / 'config.json'
    monkeypatch.setattr(storage, 'CONFIG_FILE', cfg)
    assert storage.load_config() == {}
    for bad in ('[1, 2]', '"x"', '3', 'null', '{roto'):
        cfg.write_text(bad)
        assert storage.load_config() == {}
    cfg.write_text(json.dumps({'volume': 0.5}))
    assert storage.load_config() == {'volume': 0.5}
