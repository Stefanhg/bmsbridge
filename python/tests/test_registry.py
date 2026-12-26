"""Cross-check the default compiled registry and the contributor tools."""
from pathlib import Path

import pytest

from bmsbridge import list_bms

ROOT = Path(__file__).resolve().parents[2]


def test_full_registry(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    from registry import registry

    protocols, profiles = registry()
    expected = [(p.id, p.manufacturer, p.model, p.category, protocols[p.protocol].key)
                for p in profiles]
    assert expected
    assert [(d.id, d.manufacturer, d.model, d.category, d.protocol)
            for d in list_bms()] == expected


def test_generated_index_preserves_manual_text(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    from registry import END, START, readme, registry

    protocols, profiles = registry()
    text = f"Intro\n{START}\nold\n{END}\nHardware verification and credits"
    updated = readme(text, protocols, profiles)
    assert updated.startswith("Intro\n" + START)
    assert updated.endswith(END + "\nHardware verification and credits")
    assert readme(updated, protocols, profiles) == updated
    with pytest.raises(ValueError):
        readme("no markers", protocols, profiles)
