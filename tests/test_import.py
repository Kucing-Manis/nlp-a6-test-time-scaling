from importlib import import_module


def test_tts_is_importable():
    assert import_module("tts").__name__ == "tts"
