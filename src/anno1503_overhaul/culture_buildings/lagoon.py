"""Waterway measurements for the live building preview.

Measure across the same strip as the dredger, ignoring both stone banks.
A deep channel at the pointer says nothing about either approach.
"""

from dataclasses import dataclass

from .reclamation import _corners


@dataclass(frozen=True)
class Channel:
    width: int
    deep: int
    navigable: bool
    landing: bool = False


def channel(lane, levels, width, *, landing=False):
    """Count consecutive deep centre tiles surviving every cross-section."""
    point, start, stop, lo, hi = lane
    if hi <= lo or start >= stop:
        raise ValueError("Empty canal section.")
    crest = [max(max(_corners(levels, width, *point(i, j))) for i in range(start, stop))
             for j in range(lo, hi)]
    middle = len(crest)//2
    left = right = middle
    while left and crest[left-1] <= 8:
        left -= 1
    while right < len(crest) and crest[right] <= 8:
        right += 1
    navigable = (len(crest) >= 8 and left <= middle-2 and right >= middle+2 and max(crest) <= 32)
    return Channel(len(crest), right-left, navigable, landing)
