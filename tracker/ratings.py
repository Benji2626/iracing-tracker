"""Strength of field, iRating estimates and license parsing."""
import math

# iRacing's rating scale constant: 1600 / ln(2)
BR1 = 1600 / math.log(2)


def parse_license(lic_string):
    """'D 2.71' -> ('D', 2.71). Returns (None, None) if it can't be read."""
    if not lic_string:
        return None, None
    parts = str(lic_string).split()
    if not parts:
        return None, None
    letter = parts[0].upper()
    if letter not in ("R", "D", "C", "B", "A", "P", "PRO", "WC"):
        letter = letter[:1]
    try:
        sr = float(parts[1]) if len(parts) > 1 else None
    except ValueError:
        sr = None
    return letter, sr


def strength_of_field(iratings):
    """iRacing's SoF: an exponential average that weights the field the way the rating system does."""
    irs = [r for r in iratings if r and r > 0]
    if not irs:
        return None
    total = sum(math.exp(-r / BR1) for r in irs)
    return round(BR1 * math.log(len(irs) / total))


def _chance(a, b):
    """Probability that a driver rated `a` finishes ahead of one rated `b`."""
    ea, eb = math.exp(-a / BR1), math.exp(-b / BR1)
    return ((1 - ea) * eb) / ((1 - eb) * ea + (1 - ea) * eb)


def estimate_irating_change(ratings, finish_positions, me):
    """Community formula for iRacing's iRating change (usually within a few points).

    ratings:          iRating of every starter in your class (same order as finish_positions)
    finish_positions: finishing position (1 = winner) of each starter
    me:               index of you in those lists
    """
    n = len(ratings)
    if n < 2:
        return 0
    expected = sum(_chance(ratings[me], r) for r in ratings) - 0.5
    fudge = (n / 2 - finish_positions[me]) / 100
    return round((n - finish_positions[me] - expected - fudge) * 200 / n)
