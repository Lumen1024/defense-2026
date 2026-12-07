"""Tkinter-интерфейс для лабораторной работы №12."""

import tkinter as tk

from .protocol import (
    MAX_DECK,
    MAX_PLAYERS,
    MIN_DECK,
    MIN_PLAYERS,
    MentalPokerGame,
)

BG = "#041b15"
PANEL = "#06251d"
FELT = "#0c3b2e"
FELT_LIGHT = "#155743"
IVORY = "#f4ead2"
IVORY_SOFT = "#e7dcc2"
BRASS = "#c9a45c"
MUTED = "#8fae9e"
LINE = "#2f5b4c"
RED = "#b84b45"
INK = "#10211b"
ERROR = "#ffb4a8"
SERIF = "Georgia"
SANS = "Segoe UI"

PHASES = {
    "setup": "Ожидание",
    "preflop": "Префлоп",
    "flop": "Флоп",
    "turn": "Тёрн",
    "river": "Ривер",
    "showdown": "Шоудаун",
}


class CardView(tk.Canvas):
    """Небольшая карта, нарисованная на Canvas."""

    def __init__(
        self,
        master: tk.Misc,
        width: int = 62,
        height: int = 88,
        background: str = FELT,
        small: bool = False,
    ) -> None:
        super().__init__(
            master,
            width=width,
            height=height,
            bg=background,
            highlightthickness=0,
            bd=0,
        )
        self.card_width = width
        self.card_height = height
        self.small = small
        self.card = None
        self.set_card(None)

    def set_card(self, card: dict | None) -> None:
        self.card = card
        self.delete("all")
        w, h = self.card_width, self.card_height

        if card is None:
            self.create_rectangle(
                2, 2, w - 2, h - 2,
                outline=LINE,
                dash=(3, 3),
            )
            return

        if card.get("hidden"):
            self.create_rectangle(
                1, 1, w - 1, h - 1,
                fill="#0a2c23",
                outline=IVORY_SOFT,
                width=2,
            )
            cx, cy = w / 2, h / 2
            r = min(w, h) * 0.18
            self.create_polygon(
                cx, cy - r,
                cx + r, cy,
                cx, cy + r,
                cx - r, cy,
                outline=BRASS,
                fill="",
            )
            return

        color = RED if card.get("color") == "red" else INK
        self.create_rectangle(
            1, 1, w - 1, h - 1,
            fill=IVORY,
            outline=IVORY_SOFT,
        )
        rank_size = 9 if self.small else 11
        suit_size = 8 if self.small else 9
        center_size = 17 if self.small else 22
        self.create_text(
            7, 5,
            text=card["rank"],
            anchor="nw",
            fill=color,
            font=(SERIF, rank_size, "bold"),
        )
        self.create_text(
            7, 18 if not self.small else 15,
            text=card["suit"],
            anchor="nw",
            fill=color,
            font=(SERIF, suit_size),
        )
        self.create_text(
            w / 2, h / 2 + 4,
            text=card["suit"],
            fill=color,
            font=(SERIF, center_size),
        )


class TableArea(tk.Frame):
    """Стол с пятью общими картами."""

    def __init__(self, master: tk.Misc) -> None:
        super().__init__(master, bg=BG)
        self.canvas = tk.Canvas(self, bg=BG, highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)

        self.center = tk.Frame(self.canvas, bg=FELT)
        self.window = self.canvas.create_window(
            0, 0, window=self.center, anchor="center"
        )
        self.cards = [
            CardView(self.center, width=62, height=88)
            for _ in range(5)
        ]
        for card in self.cards:
            card.pack(side="left", padx=4)

        self.canvas.bind("<Configure>", self._resize)

    def _resize(self, event: tk.Event) -> None:
        w = max(event.width, 120)
        h = max(event.height, 90)
        self.canvas.delete("felt")
        self.canvas.create_oval(
            6, 6, w - 6, h - 6,
            fill="#2a1c10",
            outline="",
            tags="felt",
        )
        self.canvas.create_oval(
            14, 14, w - 14, h - 14,
            fill=FELT,
            outline=BRASS,
            width=2,
            tags="felt",
        )
        self.canvas.create_oval(
            22, 22, w - 22, h - 22,
            outline=LINE,
            tags="felt",
        )
        self.canvas.coords(self.window, w / 2, h / 2)
        self.canvas.tag_raise(self.window)

    def set_community(self, cards: list[dict | None]) -> None:
        for index, view in enumerate(self.cards):
            view.set_card(cards[index] if index < len(cards) else None)


class PlayerSeat(tk.Frame):
    """Место игрока с двумя картами."""

    def __init__(self, master: tk.Misc, name: str) -> None:
        super().__init__(
            master,
            bg=PANEL,
            highlightbackground=LINE,
            highlightthickness=1,
            padx=10,
            pady=8,
        )
        tk.Label(
            self,
            text=name,
            bg=PANEL,
            fg=IVORY,
            font=(SERIF, 11),
            anchor="w",
        ).pack(fill="x")

        hand = tk.Frame(self, bg=PANEL)
        hand.pack(anchor="w", pady=(6, 0))
        self.cards = [
            CardView(hand, width=50, height=70, background=PANEL, small=True)
            for _ in range(2)
        ]
        for card in self.cards:
            card.pack(side="left", padx=3)

    def update_cards(self, cards: list[dict], revealed: bool) -> None:
        self.configure(highlightbackground=BRASS if revealed else LINE)
        for index, view in enumerate(self.cards):
            view.set_card(cards[index] if index < len(cards) else None)


class MentalPokerApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Mental Poker")
        self.configure(bg=BG)
        self.geometry("1180x820")
        self.minsize(900, 680)

        self.game = MentalPokerGame()
        self.seats: list[PlayerSeat] = []
        self.action_buttons: dict[str, tk.Button] = {}

        self._build()
        self._sync_deck_min()
        self._render()

    def _build(self) -> None:
        header = tk.Frame(self, bg=BG)
        header.pack(fill="x", padx=18, pady=(18, 10))
        tk.Label(
            header,
            text="Mental Poker",
            bg=BG,
            fg=IVORY,
            font=(SERIF, 28),
            anchor="w",
        ).pack(side="left")
        self.phase_label = tk.Label(
            header,
            text=PHASES["setup"],
            bg=BG,
            fg=BRASS,
            font=(SANS, 9),
        )
        self.phase_label.pack(side="right")

        tk.Frame(self, bg=LINE, height=1).pack(fill="x", padx=18)

        toolbar = tk.Frame(self, bg=BG)
        toolbar.pack(fill="x", padx=18, pady=10)

        self._label(toolbar, "Игроки")
        self.players_var = tk.IntVar(value=4)
        self.players_box = self._spinbox(
            toolbar, self.players_var, MIN_PLAYERS, MAX_PLAYERS
        )
        self.players_box.configure(command=self._sync_deck_min)
        self.players_box.bind("<FocusOut>", lambda _event: self._sync_deck_min())

        self._label(toolbar, "Колода")
        self.deck_var = tk.IntVar(value=52)
        self.deck_box = self._spinbox(
            toolbar, self.deck_var, MIN_DECK, MAX_DECK
        )

        self._button(
            toolbar,
            "Новая",
            self._new_game,
            primary=True,
        ).pack(side="left", padx=(10, 0))

        tk.Frame(toolbar, bg=BG).pack(side="left", fill="x", expand=True)

        for stage, label in (
            ("flop", "Флоп"),
            ("turn", "Тёрн"),
            ("river", "Ривер"),
            ("showdown", "Шоудаун"),
        ):
            button = self._button(
                toolbar,
                label,
                lambda value=stage: self._reveal(value),
                primary=stage == "showdown",
            )
            button.configure(state="disabled")
            button.pack(side="left", padx=(6, 0))
            self.action_buttons[stage] = button

        self.notice_label = tk.Label(
            self,
            text="",
            bg=BG,
            fg=ERROR,
            font=(SANS, 9),
            anchor="w",
        )
        self.notice_label.pack(fill="x", padx=18)

        self.table = TableArea(self)
        self.table.pack(fill="both", expand=True, padx=18, pady=(10, 10))
        self.table.set_community([None] * 5)

        self.players_frame = tk.Frame(self, bg=BG)
        self.players_frame.pack(fill="x", padx=18, pady=(0, 18))

    def _label(self, master: tk.Misc, text: str) -> None:
        tk.Label(
            master,
            text=text,
            bg=BG,
            fg=MUTED,
            font=(SANS, 9),
        ).pack(side="left", padx=(0, 5))

    def _spinbox(
        self,
        master: tk.Misc,
        variable: tk.IntVar,
        minimum: int,
        maximum: int,
    ) -> tk.Spinbox:
        box = tk.Spinbox(
            master,
            from_=minimum,
            to=maximum,
            textvariable=variable,
            width=3,
            bg=PANEL,
            fg=IVORY,
            buttonbackground=LINE,
            relief="flat",
            highlightthickness=1,
            highlightbackground=LINE,
            highlightcolor=BRASS,
            insertbackground=IVORY,
            font=(SANS, 10),
        )
        box.pack(side="left", padx=(0, 12))
        return box

    def _button(
        self,
        master: tk.Misc,
        text: str,
        command,
        primary: bool = False,
    ) -> tk.Button:
        return tk.Button(
            master,
            text=text,
            command=command,
            bg=BRASS if primary else BG,
            fg=INK if primary else IVORY,
            activebackground=IVORY if primary else BRASS,
            activeforeground=INK,
            disabledforeground=MUTED,
            relief="flat",
            bd=0,
            padx=11,
            pady=4,
            font=(SANS, 9, "bold" if primary else "normal"),
            highlightthickness=0,
        )

    def _build_seats(self, count: int) -> None:
        for child in self.players_frame.winfo_children():
            child.destroy()
        self.seats = []

        columns = min(6, max(1, count))
        for column in range(columns):
            self.players_frame.grid_columnconfigure(column, weight=1)

        for index in range(count):
            seat = PlayerSeat(self.players_frame, f"Игрок {index + 1}")
            seat.grid(
                row=index // columns,
                column=index % columns,
                sticky="nsew",
                padx=4,
                pady=4,
            )
            self.seats.append(seat)

    def _new_game(self) -> None:
        try:
            players = self.players_var.get()
            deck_size = self.deck_var.get()
            self.game.new_game(players, deck_size)
        except (tk.TclError, ValueError, RuntimeError) as exc:
            self._notice(str(exc))
            return

        self._build_seats(players)
        self._notice("")
        self._render()

    def _reveal(self, stage: str) -> None:
        try:
            self.game.reveal(stage)
        except (ValueError, RuntimeError) as exc:
            self._notice(str(exc))
            return
        self._notice("")
        self._render()

    def _sync_deck_min(self) -> None:
        try:
            players = max(MIN_PLAYERS, self.players_var.get())
        except tk.TclError:
            return
        minimum = max(MIN_DECK, 2 * players + 5)
        self.deck_box.configure(from_=minimum)
        try:
            if self.deck_var.get() < minimum:
                self.deck_var.set(minimum)
        except tk.TclError:
            self.deck_var.set(minimum)

    def _render(self) -> None:
        state = self.game.state()
        self.phase_label.configure(
            text=PHASES.get(state["phase"], state["phase"])
        )
        self.table.set_community(state.get("community") or [])

        if state.get("started"):
            revealed = state["phase"] == "showdown"
            for seat, player in zip(self.seats, state["players"]):
                seat.update_cards(player["cards"], revealed)

        active = state.get("started", False)
        allowed = {
            "flop": state.get("phase") == "preflop",
            "turn": state.get("phase") == "flop",
            "river": state.get("phase") == "turn",
            "showdown": state.get("phase") == "river",
        }
        for stage, button in self.action_buttons.items():
            button.configure(
                state="normal" if active and allowed[stage] else "disabled"
            )

    def _notice(self, text: str) -> None:
        self.notice_label.configure(text=text)


def main() -> None:
    try:
        app = MentalPokerApp()
    except tk.TclError as exc:
        print(f"Не удалось открыть окно Tkinter: {exc}")
        return
    app.mainloop()
