"""Протокол ментального покера с коммутативным шифрованием."""

import math
import secrets

from lib import fast_pow_mod, inverse, is_prime_fermat

from .cards import make_deck

PRIME_BITS = 128
MIN_PLAYERS = 2
MAX_PLAYERS = 23
MIN_DECK = 7
MAX_DECK = 52


def generate_large_prime(bits: int = PRIME_BITS, rounds: int = 20) -> int:
    """Генерирует вероятно простое число заданной битовой длины."""
    while True:
        candidate = secrets.randbits(bits) | (1 << (bits - 1)) | 1
        if is_prime_fermat(candidate, rounds):
            return candidate


class Player:
    def __init__(self, index: int, p: int) -> None:
        self.index = index
        self.name = f"Игрок {index + 1}"
        while True:
            self.e = secrets.randbelow(p - 2) + 2
            if math.gcd(self.e, p - 1) != 1:
                continue
            d = inverse(self.e, p - 1)
            if d is not None:
                self.d = d
                break


class MentalPokerGame:
    """Учебная модель ментального покера.

    Каждый игрок хранит секретный показатель e_i и обратный к нему d_i
    по модулю p-1. Шифрование карты: E_i(x) = x^(e_i) mod p.
    Снятие слоя: D_i(x) = x^(d_i) mod p.
    Так как E_i(E_j(x)) = E_j(E_i(x)), слои можно снимать в любом порядке.
    """

    def __init__(self) -> None:
        self.started = False
        self.phase = "setup"
        self.message = "Настройте стол и начните новую раздачу."
        self.events: list[dict] = []

    def _event(self, kind: str, text: str, details: list[str] | None = None) -> None:
        self.events.append(
            {"type": kind, "text": text, "details": details or []}
        )

    @staticmethod
    def _format_values(values: list[int]) -> str:
        return " ".join(str(value) for value in values)

    def _card_label(self, index: int) -> str:
        card = self.cards[index]
        return f"{card['rank']}{card['suit']}"

    def _make_card_codes(self, size: int) -> list[int]:
        """Уникальные случайные числа для карт внутри поля по модулю p."""
        upper = min(self.p - 1, 2**32)
        codes: list[int] = []
        used: set[int] = set()
        while len(codes) < size:
            code = secrets.randbelow(upper - 1) + 2
            if code not in used:
                used.add(code)
                codes.append(code)
        return codes

    def new_game(self, num_players: int, deck_size: int) -> None:
        if not isinstance(num_players, int) or not MIN_PLAYERS <= num_players <= MAX_PLAYERS:
            raise ValueError(
                f"Число игроков должно быть от {MIN_PLAYERS} до {MAX_PLAYERS}."
            )
        if not isinstance(deck_size, int) or not MIN_DECK <= deck_size <= MAX_DECK:
            raise ValueError(f"Размер колоды должен быть от {MIN_DECK} до {MAX_DECK}.")
        minimum = 2 * num_players + 5
        if deck_size < minimum:
            raise ValueError(
                f"Для {num_players} игроков нужно минимум {minimum} карт "
                f"(по 2 карты каждому и 5 на стол)."
            )

        self.events = []
        self.p = generate_large_prime()
        self.num_players = num_players
        self.deck_size = deck_size
        self.cards = make_deck(deck_size)
        self.players = [Player(i, self.p) for i in range(num_players)]
        self.rng = secrets.SystemRandom()
        self.integrity_ok: bool | None = None

        self._event(
            "system",
            f"Сгенерировано общее простое p ({PRIME_BITS} бит).",
            [f"p = {self.p}"],
        )
        self._event(
            "keys",
            "Сгенерированы ключи игроков (демонстрационный режим).",
            [
                f"{player.name}: e = {player.e}, d = {player.d}"
                for player in self.players
            ],
        )

        self.card_codes = self._make_card_codes(deck_size)
        self.code_to_index = {
            code: index for index, code in enumerate(self.card_codes)
        }
        self._event(
            "mapping",
            "Каждая карта закодирована уникальным числом.",
            [
                f"{self._card_label(index)} → {code}"
                for index, code in enumerate(self.card_codes)
            ],
        )

        # Каждый игрок применяет свой слой шифрования и перемешивает колоду.
        self.deck = self.card_codes[:]
        for player in self.players:
            before = self.deck[:]
            encrypted = [
                fast_pow_mod(value, player.e, self.p) for value in before
            ]
            self.rng.shuffle(encrypted)
            self.deck = encrypted
            self._event(
                "shuffle",
                f"{player.name}: колода зашифрована и перемешана.",
                [
                    f"До:    {self._format_values(before)}",
                    f"После: {self._format_values(encrypted)}",
                ],
            )
        self._event(
            "ready",
            "Колода полностью зашифрована и перемешана.",
            [f"Карт в колоде: {len(self.deck)}"],
        )

        self.hands: list[list[int]] = [[] for _ in range(num_players)]
        for round_number in range(1, 3):
            for index in range(num_players):
                self.hands[index].append(
                    self._draw_for_player(index, round_number)
                )

        self.community: list[int] = []
        for number in range(1, 6):
            self.community.append(self._draw_community(number))

        self.revealed = 0
        self.phase = "preflop"
        self.started = True
        self.integrity_ok = None
        self.message = (
            "Раздача готова. Карты игроков закрыты, общие карты ждут вскрытия."
        )
        self._event(
            "ready",
            "Раздача завершена: по 2 карты игрокам и 5 карт на стол.",
            [],
        )

    def _draw_for_player(self, player_index: int, round_number: int) -> int:
        if not self.deck:
            raise RuntimeError("В колоде не осталось карт.")
        cipher = self.deck.pop(0)
        value = cipher
        details = [f"Шифротекст карты: {cipher}"]

        for index, player in enumerate(self.players):
            if index == player_index:
                continue
            before = value
            value = fast_pow_mod(value, player.d, self.p)
            details.append(f"{player.name} снимает слой: {before} → {value}")

        owner = self.players[player_index]
        before = value
        value = fast_pow_mod(value, owner.d, self.p)
        details.append(f"{owner.name} (владелец): {before} → {value}")

        index = self._index_from_value(value)
        label = self._card_label(index)
        details.append(f"Код карты: {value}")
        self._event(
            "deal",
            f"Круг {round_number}. {owner.name} получает {label}.",
            details,
        )
        return index

    def _draw_community(self, number: int) -> int:
        if not self.deck:
            raise RuntimeError("В колоде не осталось карт.")
        cipher = self.deck.pop(0)
        value = cipher
        details = [f"Шифротекст карты: {cipher}"]

        for player in self.players:
            before = value
            value = fast_pow_mod(value, player.d, self.p)
            details.append(f"{player.name} снимает слой: {before} → {value}")

        index = self._index_from_value(value)
        label = self._card_label(index)
        details.append(f"Код карты: {value}")
        self._event(
            "community",
            f"Общая карта #{number}: {label}.",
            details,
        )
        return index

    def _index_from_value(self, value: int) -> int:
        index = self.code_to_index.get(value)
        if index is None:
            raise RuntimeError("После расшифровки получена некорректная карта.")
        return index

    def reveal(self, stage: str) -> None:
        if not self.started:
            raise ValueError("Сначала создайте новую раздачу.")

        if stage == "flop":
            if self.phase != "preflop":
                raise ValueError("Флоп уже открыт.")
            self.revealed = 3
            self.phase = "flop"
            self.message = "Флоп открыт: три общие карты на столе."
            self._event(
                "reveal",
                "Открыт флоп: 3 общие карты.",
                [self._card_label(card) for card in self.community[:3]],
            )
        elif stage == "turn":
            if self.phase != "flop":
                raise ValueError("Сначала откройте флоп.")
            self.revealed = 4
            self.phase = "turn"
            self.message = "Тёрн открыт: четвёртая общая карта на столе."
            self._event(
                "reveal",
                "Открыт тёрн: 4-я общая карта.",
                [self._card_label(self.community[3])],
            )
        elif stage == "river":
            if self.phase != "turn":
                raise ValueError("Сначала откройте тёрн.")
            self.revealed = 5
            self.phase = "river"
            self.message = "Ривер открыт: все пять общих карт на столе."
            self._event(
                "reveal",
                "Открыт ривер: 5-я общая карта.",
                [self._card_label(self.community[4])],
            )
        elif stage == "showdown":
            if self.phase != "river":
                raise ValueError("Шоудаун доступен после ривера.")
            self.phase = "showdown"
            self.revealed = 5
            self._verify_deal()
            self.message = "Шоудаун: карты всех игроков открыты."
            self._event(
                "reveal",
                "Шоудаун: карты всех игроков открыты.",
                [
                    f"{player.name}: "
                    + ", ".join(self._card_label(card) for card in hand)
                    for player, hand in zip(self.players, self.hands)
                ],
            )
        else:
            raise ValueError("Неизвестная стадия вскрытия.")

    def _verify_deal(self) -> None:
        cards = [card for hand in self.hands for card in hand] + self.community
        self.integrity_ok = (
            len(cards) == len(set(cards))
            and all(0 <= card < self.deck_size for card in cards)
        )

    def _card_state(self, index: int, visible: bool) -> dict:
        if not visible:
            return {"hidden": True}
        card = self.cards[index]
        return {
            "hidden": False,
            "rank": card["rank"],
            "suit": card["suit"],
            "color": card["color"],
        }

    def state(self) -> dict:
        if not self.started:
            return {
                "started": False,
                "phase": "setup",
                "message": self.message,
                "players": [],
                "community": [],
                "integrity_ok": None,
            }

        return {
            "started": True,
            "phase": self.phase,
            "message": self.message,
            "players": [
                {
                    "name": player.name,
                    "cards": [
                        self._card_state(card, self.phase == "showdown")
                        for card in hand
                    ],
                }
                for player, hand in zip(self.players, self.hands)
            ],
            "community": [
                self._card_state(card, index < self.revealed)
                for index, card in enumerate(self.community)
            ],
            "deck_size": self.deck_size,
            "remaining": len(self.deck),
            "prime_bits": PRIME_BITS,
            "integrity_ok": self.integrity_ok,
        }

    def protocol_state(self) -> dict:
        return {
            "started": self.started,
            "phase": self.phase,
            "events": self.events,
        }
