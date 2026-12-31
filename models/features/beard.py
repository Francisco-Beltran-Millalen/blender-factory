"""Beards: the cards, locks and atlas of the hair (hair.py), seen from a point inside the jaw. Numbers in beard.toml."""
import hair
from feature import KINDS


def build(variant, host):
    return hair.build(variant, host, KINDS["beard"])
