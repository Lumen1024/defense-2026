import hashlib
import random
from typing import NamedTuple

OPTIONS = {1: "Да", 2: "Нет", 3: "Воздержался"}


class Ballot(NamedTuple):
    option: int
    nonce: int


def new_ballot(option: int) -> Ballot:
    if option not in OPTIONS:
        raise ValueError(f"недопустимый вариант ответа: {option}")
    # nonce делает хеш разным даже у одинаковых вариантов
    return Ballot(option=option, nonce=random.getrandbits(63))


def message(ballot: Ballot, n: int) -> int:
    digest = hashlib.sha256(f"ballot:{ballot.option}:{ballot.nonce}".encode()).digest()
    return int.from_bytes(digest, "big") % n  # подписывается число, меньшее n
