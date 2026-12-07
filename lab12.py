import json
import math
import secrets
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from lib import fast_pow_mod, inverse, is_prime_fermat

RANKS = ("2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A")
SUITS = (("♠", "black"), ("♥", "red"), ("♦", "red"), ("♣", "black"))

MIN_PLAYERS = 2
MAX_PLAYERS = 23
MIN_DECK = 7
MAX_DECK = 52
PRIME_BITS = 128


def generate_large_prime(bits: int = PRIME_BITS, rounds: int = 20) -> int:
    """Генерирует вероятно простое число заданной битовой длины."""
    while True:
        candidate = secrets.randbits(bits) | (1 << (bits - 1)) | 1
        if is_prime_fermat(candidate, rounds):
            return candidate


def make_deck(size: int) -> list[dict]:
    """Стандартная колода, обрезанная до нужного числа карт."""
    deck = [
        {"rank": rank, "suit": suit, "color": color}
        for rank in RANKS
        for suit, color in SUITS
    ]
    return deck[:size]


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
    """Учебная модель ментального покера с коммутативным шифрованием.

    Каждый игрок хранит секретный показатель e_i и обратный к нему d_i
    по модулю p-1. Шифрование карты: E_i(x) = x^(e_i) mod p.
    Снятие слоя: D_i(x) = x^(d_i) mod p.
    Так как E_i(E_j(x)) = E_j(E_i(x)), слои можно снимать в любом порядке.
    """

    def __init__(self) -> None:
        self.started = False
        self.phase = "setup"
        self.message = "Настройте стол и начните новую раздачу."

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

        self.p = generate_large_prime()
        self.num_players = num_players
        self.deck_size = deck_size
        self.cards = make_deck(deck_size)
        self.players = [Player(i, self.p) for i in range(num_players)]
        self.rng = secrets.SystemRandom()
        self.log: list[str] = []
        self.integrity_ok: bool | None = None

        self.log.append(
            f"Сгенерировано общее простое p ({PRIME_BITS} бит) для шифрования."
        )
        self.log.append(
            f"Каждый из {num_players} игроков получил секретный ключ e_i "
            "и обратный d_i mod (p-1)."
        )

        # Каждый игрок применяет свой слой шифрования и перемешивает колоду.
        self.deck = [i + 2 for i in range(deck_size)]
        for player in self.players:
            self.deck = [
                fast_pow_mod(value, player.e, self.p) for value in self.deck
            ]
            self.rng.shuffle(self.deck)
            self.log.append(
                f"{player.name}: колода зашифрована и перемешана."
            )

        self.hands: list[list[int]] = [[] for _ in range(num_players)]
        for _ in range(2):
            for i in range(num_players):
                self.hands[i].append(self._draw_for_player(i))
        self.log.append("Каждому игроку розданы по 2 закрытые карты.")

        self.community = [self._draw_community() for _ in range(5)]
        self.revealed = 0
        self.phase = "preflop"
        self.started = True
        self.integrity_ok = None
        self.message = (
            "Раздача готова. Карты игроков закрыты, общие карты ждут вскрытия."
        )
        self.log.append("На стол выложены 5 общих карт (закрыты).")

    def _draw_for_player(self, player_index: int) -> int:
        if not self.deck:
            raise RuntimeError("В колоде не осталось карт.")
        value = self.deck.pop(0)
        for index, player in enumerate(self.players):
            if index != player_index:
                value = fast_pow_mod(value, player.d, self.p)
        value = fast_pow_mod(value, self.players[player_index].d, self.p)
        return self._index_from_value(value)

    def _draw_community(self) -> int:
        if not self.deck:
            raise RuntimeError("В колоде не осталось карт.")
        value = self.deck.pop(0)
        for player in self.players:
            value = fast_pow_mod(value, player.d, self.p)
        return self._index_from_value(value)

    def _index_from_value(self, value: int) -> int:
        index = value - 2
        if not 0 <= index < self.deck_size:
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
            self.log.append("Открыт флоп: 3 общие карты.")
        elif stage == "turn":
            if self.phase != "flop":
                raise ValueError("Сначала откройте флоп.")
            self.revealed = 4
            self.phase = "turn"
            self.message = "Тёрн открыт: четвёртая общая карта на столе."
            self.log.append("Открыт тёрн: 4-я общая карта.")
        elif stage == "river":
            if self.phase != "turn":
                raise ValueError("Сначала откройте тёрн.")
            self.revealed = 5
            self.phase = "river"
            self.message = "Ривер открыт: все пять общих карт на столе."
            self.log.append("Открыт ривер: 5-я общая карта.")
        elif stage == "showdown":
            if self.phase != "river":
                raise ValueError("Шоудаун доступен после ривера.")
            self.phase = "showdown"
            self.revealed = 5
            self._verify_deal()
            self.message = "Шоудаун: карты всех игроков открыты."
            self.log.append("Шоудаун: вскрыты карты всех игроков.")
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
                "log": [],
                "integrity_ok": None,
            }

        visible_community = self.revealed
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
                self._card_state(card, index < visible_community)
                for index, card in enumerate(self.community)
            ],
            "deck_size": self.deck_size,
            "remaining": len(self.deck),
            "prime_bits": PRIME_BITS,
            "integrity_ok": self.integrity_ok,
            "log": self.log,
        }


GAME = MentalPokerGame()
GAME_LOCK = threading.Lock()


class RequestHandler(BaseHTTPRequestHandler):
    server_version = "MentalPoker/1.0"

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8")

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/":
            self._send(200, HTML_PAGE.encode("utf-8"), "text/html; charset=utf-8")
        elif path == "/api/state":
            with GAME_LOCK:
                self._json(200, GAME.state())
        else:
            self._send(404, b"Not found", "text/plain; charset=utf-8")

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._json(400, {"error": "Некорректный JSON."})
            return

        with GAME_LOCK:
            try:
                if path == "/api/new":
                    GAME.new_game(
                        int(payload.get("players", 0)),
                        int(payload.get("deck_size", 0)),
                    )
                elif path == "/api/reveal":
                    GAME.reveal(str(payload.get("stage", "")))
                else:
                    self._send(404, b"Not found", "text/plain; charset=utf-8")
                    return
            except (ValueError, TypeError, RuntimeError) as exc:
                self._json(400, {"error": str(exc)})
                return
            self._json(200, GAME.state())

    def log_message(self, format: str, *args) -> None:
        return


HTML_PAGE = r"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Mental Poker — Техасский холдем</title>
<style>
:root {
  --felt: #0c3b2e;
  --felt-deep: #06251d;
  --felt-light: #155743;
  --ivory: #f4ead2;
  --ivory-soft: #e7dcc2;
  --brass: #c9a45c;
  --brass-soft: #9e7c3d;
  --ink: #10211b;
  --muted: #9fb8a8;
  --red: #b84b45;
  --line: rgba(201, 164, 92, .35);
}
* { box-sizing: border-box; }
html, body { margin: 0; min-height: 100%; }
body {
  color: var(--ivory);
  background:
    radial-gradient(circle at 18% 8%, rgba(21, 87, 67, .55), transparent 28rem),
    radial-gradient(circle at 82% 22%, rgba(201, 164, 92, .12), transparent 24rem),
    linear-gradient(145deg, #041b15 0%, #06251d 48%, #041813 100%);
  font-family: "Avenir Next", "Segoe UI", system-ui, sans-serif;
}
body::before {
  content: "";
  position: fixed;
  inset: 0;
  pointer-events: none;
  opacity: .18;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='90' height='90'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)' opacity='.35'/%3E%3C/svg%3E");
  mix-blend-mode: soft-light;
}
.shell { position: relative; max-width: 1180px; margin: 0 auto; padding: 34px 22px 54px; }
header { display: flex; align-items: flex-end; justify-content: space-between; gap: 22px; border-bottom: 1px solid var(--line); padding-bottom: 20px; }
.brand { display: flex; align-items: baseline; gap: 14px; }
.brand h1 { margin: 0; font-family: Georgia, "Times New Roman", serif; font-weight: 400; font-size: clamp(2rem, 4.5vw, 4.2rem); letter-spacing: -.045em; line-height: .9; }
.brand p { margin: 0; color: var(--brass); font-size: .76rem; letter-spacing: .18em; text-transform: uppercase; }
.status { display: flex; align-items: center; gap: 10px; color: var(--muted); font-size: .82rem; white-space: nowrap; }
.status-dot { width: 9px; height: 9px; border-radius: 50%; background: var(--brass); box-shadow: 0 0 16px rgba(201,164,92,.8); }
.setup { display: flex; flex-wrap: wrap; align-items: end; gap: 12px; margin: 22px 0 28px; padding: 16px 18px; border: 1px solid var(--line); background: rgba(4, 25, 20, .62); }
.field { display: grid; gap: 6px; }
.field label { color: var(--muted); font-size: .68rem; letter-spacing: .12em; text-transform: uppercase; }
.field input { width: 112px; padding: 10px 11px; border: 1px solid rgba(201,164,92,.4); border-radius: 0; background: #06251d; color: var(--ivory); font: inherit; font-size: 1rem; }
.field input:focus { outline: 2px solid var(--brass); outline-offset: 2px; }
.btn { border: 1px solid var(--brass); background: transparent; color: var(--ivory); padding: 11px 17px; font: inherit; font-size: .86rem; cursor: pointer; transition: background .18s, color .18s, opacity .18s; }
.btn:hover:not(:disabled) { background: var(--brass); color: var(--ink); }
.btn:focus-visible { outline: 2px solid var(--ivory); outline-offset: 3px; }
.btn.primary { background: var(--brass); color: var(--ink); font-weight: 700; }
.btn.primary:hover:not(:disabled) { background: var(--ivory); border-color: var(--ivory); }
.btn:disabled { opacity: .28; cursor: not-allowed; }
.rule { flex: 1; height: 1px; background: var(--line); min-width: 18px; }
.message { margin: -6px 0 22px; min-height: 1.4em; color: var(--muted); font-size: .9rem; }
.message.bad { color: #ffb4a8; }
.table-wrap { padding: 28px 18px 34px; border: 1px solid var(--line); background: linear-gradient(180deg, rgba(6,37,29,.72), rgba(4,25,20,.35)); }
.felt { position: relative; min-height: 210px; display: grid; place-items: center; border: 12px solid #2a1c10; border-radius: 150px / 72px; background: radial-gradient(ellipse at center, var(--felt-light), var(--felt) 56%, var(--felt-deep)); box-shadow: inset 0 0 70px rgba(0,0,0,.55), 0 18px 42px rgba(0,0,0,.35); }
.felt::after { content: ""; position: absolute; inset: 12px; border: 1px solid rgba(244,234,210,.12); border-radius: inherit; pointer-events: none; }
.felt-label { position: absolute; top: 26px; left: 30px; color: rgba(244,234,210,.5); font-size: .66rem; letter-spacing: .18em; text-transform: uppercase; }
.community { position: relative; z-index: 1; display: flex; flex-wrap: wrap; justify-content: center; gap: 10px; padding: 34px 22px 10px; }
.playing-card { width: 70px; height: 98px; position: relative; display: flex; align-items: center; justify-content: center; border-radius: 5px; background: var(--ivory); color: var(--ink); box-shadow: 0 7px 16px rgba(0,0,0,.28); flex: 0 0 auto; }
.playing-card.red { color: var(--red); }
.playing-card .corner { position: absolute; top: 5px; left: 7px; font-family: Georgia, serif; font-size: 1rem; line-height: .82; text-align: center; }
.playing-card .corner small { display: block; font-size: .8em; }
.playing-card .suit { font-size: 1.9rem; }
.playing-card.back { background: repeating-linear-gradient(45deg, #123f31 0 6px, #0a2c23 6px 12px); border: 3px solid var(--ivory-soft); }
.playing-card.back::after { content: ""; width: 30px; height: 30px; border: 1px solid rgba(201,164,92,.75); transform: rotate(45deg); }
.playing-card.empty { background: rgba(244,234,210,.06); border: 1px dashed rgba(244,234,210,.2); box-shadow: none; }
.playing-card.empty::after { content: "—"; color: rgba(244,234,210,.25); }
.controls { display: flex; flex-wrap: wrap; gap: 9px; margin: 18px 0 0; }
.players { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 12px; margin-top: 18px; }
.seat { border: 1px solid rgba(201,164,92,.25); background: rgba(4,25,20,.6); padding: 14px; }
.seat.revealed { border-color: var(--brass); }
.seat-head { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; margin-bottom: 11px; }
.seat-name { font-family: Georgia, serif; font-size: 1.08rem; }
.seat-note { color: var(--muted); font-size: .7rem; }
.hand { display: flex; gap: 8px; }
.hand .playing-card { width: 55px; height: 78px; }
.hand .playing-card .corner { font-size: .82rem; }
.hand .playing-card .suit { font-size: 1.4rem; }
.hand .playing-card.back::after { width: 22px; height: 22px; }
.empty-state { grid-column: 1 / -1; color: var(--muted); padding: 18px 0; }
.lower { display: grid; grid-template-columns: minmax(0, 1.45fr) minmax(280px, .8fr); gap: 18px; margin-top: 18px; }
.panel { border-top: 1px solid var(--line); background: rgba(4,25,20,.42); padding: 18px; }
.panel h2 { margin: 0 0 12px; font-family: Georgia, serif; font-weight: 400; font-size: 1.25rem; }
.log { list-style: none; margin: 0; padding: 0; max-height: 250px; overflow: auto; }
.log li { padding: 7px 0; border-bottom: 1px solid rgba(201,164,92,.13); color: var(--muted); font-size: .82rem; }
.log li:last-child { border: 0; }
details { color: var(--muted); font-size: .84rem; line-height: 1.55; }
summary { color: var(--ivory); cursor: pointer; font-family: Georgia, serif; font-size: 1rem; }
details p { margin: 10px 0; }
details ul { padding-left: 18px; }
.warn { border-left: 2px solid var(--brass-soft); padding-left: 12px; color: #d8c9a7; }
.integrity { margin-top: 10px; font-size: .78rem; color: var(--muted); }
.integrity.ok { color: #a9d6b7; }
.integrity.bad { color: #ffb4a8; }
footer { margin-top: 24px; color: rgba(159,184,168,.65); font-size: .72rem; letter-spacing: .06em; }
@media (max-width: 720px) {
  .shell { padding: 22px 14px 40px; }
  header { align-items: flex-start; flex-direction: column; }
  .brand { display: block; }
  .brand p { margin-top: 8px; }
  .felt { border-width: 8px; min-height: 170px; }
  .playing-card { width: 54px; height: 76px; }
  .playing-card .suit { font-size: 1.4rem; }
  .lower { grid-template-columns: 1fr; }
}
@media (prefers-reduced-motion: reduce) { * { transition: none !important; } }
</style>
</head>
<body>
<div class="shell">
  <header>
    <div class="brand">
      <h1>Mental<br>Poker</h1>
      <p>Техасский холдем · лабораторная 12</p>
    </div>
    <div class="status"><span class="status-dot"></span><span id="phase">Ожидание</span></div>
  </header>

  <div class="setup">
    <div class="field">
      <label for="players">Игроков</label>
      <input id="players" type="number" min="2" max="23" value="4">
    </div>
    <div class="field">
      <label for="deckSize">Карт в колоде</label>
      <input id="deckSize" type="number" min="7" max="52" value="52">
    </div>
    <button class="btn primary" id="newGame">Новая раздача</button>
    <div class="rule"></div>
    <span class="seat-note">2 карты каждому · 5 общих карт</span>
  </div>

  <div class="message" id="message" aria-live="polite">Настройте стол и начните новую раздачу.</div>

  <section class="table-wrap" aria-label="Стол">
    <div class="felt">
      <span class="felt-label">Общие карты</span>
      <div class="community" id="community"></div>
    </div>
  </section>

  <div class="controls">
    <button class="btn" id="flop">Открыть флоп</button>
    <button class="btn" id="turn">Открыть тёрн</button>
    <button class="btn" id="river">Открыть ривер</button>
    <button class="btn primary" id="showdown">Шоудаун</button>
  </div>

  <section class="players" id="players" aria-label="Игроки">
    <div class="empty-state">Здесь появятся места игроков.</div>
  </section>

  <div class="lower">
    <section class="panel">
      <h2>Журнал протокола</h2>
      <ul class="log" id="log"><li>Журнал пуст.</li></ul>
      <div class="integrity" id="integrity"></div>
    </section>
    <section class="panel">
      <h2>Почему это честно</h2>
      <details open>
        <summary>Схема перемешивания и выдачи</summary>
        <p>Каждый игрок по очереди шифрует всю колоду своим секретным ключом и перемешивает её. Слои коммутативны: порядок снятия не важен.</p>
        <p>Карта для игрока остаётся под его слоем, остальные снимают только свои. Поэтому никто другой не может узнать его карту. Общие карты открываются только после снятия всех слоёв.</p>
        <p class="warn">Учебная модель: игроки считаются получестными. Вредоносная подмена колоды, сговор всех участников и кража ключей требуют дополнительных механизмов — проверяемых перетасовок и доказательств с нулевым разглашением.</p>
      </details>
      <div class="integrity" id="securityNote">p: 128 бит · карты скрыты до вскрытия</div>
    </section>
  </div>

  <footer>Локальная демонстрация · Python HTTP Server · коммутативное шифрование</footer>
</div>

<script>
const $ = (id) => document.getElementById(id);
const phaseLabels = {
  setup: "Ожидание",
  preflop: "Префлоп",
  flop: "Флоп",
  turn: "Тёрн",
  river: "Ривер",
  showdown: "Шоудаун"
};

function cardMarkup(card) {
  if (!card || card.hidden) {
    return '<div class="playing-card back" role="img" aria-label="Закрытая карта"></div>';
  }
  return `<div class="playing-card ${card.color}" role="img" aria-label="${card.rank} ${card.suit}">
    <span class="corner">${card.rank}<small>${card.suit}</small></span>
    <span class="suit">${card.suit}</span>
  </div>`;
}

function setMessage(text, bad = false) {
  const el = $("message");
  el.textContent = text || "";
  el.classList.toggle("bad", Boolean(bad));
}

function render(state) {
  $("phase").textContent = phaseLabels[state.phase] || state.phase;
  setMessage(state.message || "", false);

  const community = state.community && state.community.length
    ? state.community
    : Array.from({ length: 5 }, () => null);
  $("community").innerHTML = community.map(cardMarkup).join("");

  if (!state.started) {
    $("players").innerHTML = '<div class="empty-state">Здесь появятся места игроков.</div>';
  } else {
    $("players").innerHTML = state.players.map((player) => `
      <article class="seat ${state.phase === "showdown" ? "revealed" : ""}">
        <div class="seat-head">
          <span class="seat-name">${player.name}</span>
          <span class="seat-note">${state.phase === "showdown" ? "карты открыты" : "карты закрыты"}</span>
        </div>
        <div class="hand">${player.cards.map(cardMarkup).join("")}</div>
      </article>
    `).join("");
  }

  const log = state.log && state.log.length ? state.log : ["Журнал пуст."];
  $("log").innerHTML = log.map((entry) => `<li>${entry}</li>`).join("");

  const integrity = $("integrity");
  if (state.integrity_ok === true) {
    integrity.textContent = "Проверка колоды: все карты уникальны.";
    integrity.className = "integrity ok";
  } else if (state.integrity_ok === false) {
    integrity.textContent = "Проверка колоды: обнаружены повторяющиеся или некорректные карты.";
    integrity.className = "integrity bad";
  } else {
    integrity.textContent = state.started ? "Проверка колоды выполнится на шоудауне." : "";
    integrity.className = "integrity";
  }

  const active = state.started;
  $("flop").disabled = !active || state.phase !== "preflop";
  $("turn").disabled = !active || state.phase !== "flop";
  $("river").disabled = !active || state.phase !== "turn";
  $("showdown").disabled = !active || state.phase !== "river";

  if (state.deck_size && state.started) {
    $("securityNote").textContent = `p: ${state.prime_bits} бит · осталось карт: ${state.remaining}`;
  }
}

async function request(path, payload) {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload || {})
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Ошибка запроса");
  return data;
}

async function newGame() {
  try {
    const players = Number($("players").value);
    const deckSize = Number($("deckSize").value);
    const state = await request("/api/new", { players, deck_size: deckSize });
    render(state);
  } catch (error) {
    setMessage(error.message, true);
  }
}

async function reveal(stage) {
  try {
    render(await request("/api/reveal", { stage }));
  } catch (error) {
    setMessage(error.message, true);
  }
}

function syncDeckMinimum() {
  const players = Math.max(2, Number($("players").value) || 2);
  const minimum = Math.max(7, 2 * players + 5);
  $("deckSize").min = minimum;
  if (Number($("deckSize").value) < minimum) $("deckSize").value = minimum;
}

$("newGame").addEventListener("click", newGame);
$("flop").addEventListener("click", () => reveal("flop"));
$("turn").addEventListener("click", () => reveal("turn"));
$("river").addEventListener("click", () => reveal("river"));
$("showdown").addEventListener("click", () => reveal("showdown"));
$("players").addEventListener("input", syncDeckMinimum);
syncDeckMinimum();

fetch("/api/state").then((r) => r.json()).then(render).catch(() => {});
</script>
</body>
</html>
"""


def main() -> None:
    host = "127.0.0.1"
    requested_port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    server = None
    port = requested_port
    candidates = [requested_port] + [
        candidate for candidate in range(8000, 8011)
        if candidate != requested_port
    ]
    for candidate in candidates:
        try:
            server = ThreadingHTTPServer((host, candidate), RequestHandler)
            port = candidate
            break
        except OSError:
            continue
    if server is None:
        print("Не удалось запустить сервер: порты 8000–8010 заняты.")
        return

    url = f"http://{host}:{port}/"
    print(f"Mental Poker запущен: {url}")
    print("Для остановки нажмите Ctrl+C.")
    try:
        webbrowser.open(url)
    except Exception:
        pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nСервер остановлен.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
