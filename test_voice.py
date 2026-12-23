"""Checks for what the synthesiser is asked to say. No model download, no audio.

    python test_voice.py

The phoneme checks need kokoro-onnx (it bundles espeak). They are the ones that
matter: "voted BUY" looked fine as text and was published as "voted bee-you-why".
"""
from __future__ import annotations

import json
import sys

from common import STATE_DIR
from voice import speakable

TEXT = [
    ("the model voted BUY, not SELL", "the model voted buy, not sell"),
    ("a BUY/SELL split", "a buy/sell split"),
    ("the call was a HIT", "the call was a hit"),
    ("the K A N and the kan", "the KAN and the KAN"),
    ("the L S T M and the LSTM", "the L S T M and the LSTM"),
    ("BTC/USDT rose 5.32 percent", "Bitcoin rose 5 point 32 percent"),
    ("I bought a buyer's guide", "I bought a buyer's guide"),
]
SPELLED_BUY = "biːjuːwaɪ"


def main() -> int:
    for src, want in TEXT:
        assert speakable(src) == want, f"{src!r} -> {speakable(src)!r}"
    print(f"  {len(TEXT)} text cases ok")

    try:
        from kokoro_onnx.tokenizer import Tokenizer
    except ImportError:
        print("  kokoro-onnx not installed: phoneme checks SKIPPED")
        return 0
    tok = Tokenizer()

    def say(s: str) -> str:
        return tok.phonemize(speakable(s), "en-us").replace("ˈ", "").replace("ˌ", "")

    for word in ("BUY", "buy", "Buy", "BUY.", '"BUY"'):
        for frame in ("{}", "{} is the call", "the model voted {}", "a {} signal today"):
            got = say(frame.format(word))
            assert "baɪ" in got and SPELLED_BUY not in got, (frame, word, got)
    for name in ("K A N", "KAN", "kan"):
        for frame in ("the {} voted hold", "{} disagreed", "so did the {}."):
            assert "keɪeɪɛn" in say(frame.format(name)), (frame, name, say(frame.format(name)))

    # Every published sentence that names a buy call must come out right too.
    # Joined into chunks: espeak restarts per call, so one by one takes minutes.
    published: set[str] = set()
    for path in (STATE_DIR / "blog").rglob("*.json"):
        post = json.loads(path.read_text(encoding="utf-8"))
        narrative = post.get("narrative") if isinstance(post, dict) else None
        for value in (narrative or {}).values():
            published |= set(value if isinstance(value, list) else [value])
    buys = sorted(s for s in published if "buy" in s.lower())
    for i in range(0, len(buys), 50):
        chunk = buys[i:i + 50]
        assert SPELLED_BUY not in say(" ".join(chunk)), chunk
    print(f"  phoneme checks ok, plus {len(buys)} published buy sentences")
    return 0


if __name__ == "__main__":
    sys.exit(main())
