"""Карты и кодирование стандартной колоды для lab12."""

RANKS = ("2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A")
SUITS = (("♠", "black"), ("♥", "red"), ("♦", "red"), ("♣", "black"))


def make_deck(size: int) -> list[dict]:
    """Стандартная колода, обрезанная до нужного числа карт."""
    deck = [
        {"rank": rank, "suit": suit, "color": color}
        for rank in RANKS
        for suit, color in SUITS
    ]
    return deck[:size]
