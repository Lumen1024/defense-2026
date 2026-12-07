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
  if (card === null) {
    return '<div class="playing-card empty" aria-hidden="true"></div>';
  }
  if (!card || card.hidden) {
    return '<div class="playing-card back" role="img" aria-label="Закрытая карта"></div>';
  }
  return `<div class="playing-card ${card.color}" role="img" aria-label="${card.rank} ${card.suit}">
    <span class="corner">${card.rank}<small>${card.suit}</small></span>
    <span class="suit">${card.suit}</span>
  </div>`;
}

function setNotice(text = "") {
  $("notice").textContent = text;
}

function render(state) {
  $("phase").textContent = phaseLabels[state.phase] || state.phase;
  setNotice();

  const community = state.community && state.community.length
    ? state.community
    : Array.from({ length: 5 }, () => null);
  $("community").innerHTML = community.map(cardMarkup).join("");

  $("seats").innerHTML = state.started
    ? state.players.map((player) => `
      <article class="seat ${state.phase === "showdown" ? "revealed" : ""}">
        <span class="seat-name">${player.name}</span>
        <div class="hand">${player.cards.map(cardMarkup).join("")}</div>
      </article>
    `).join("")
    : "";

  const active = state.started;
  $("flop").disabled = !active || state.phase !== "preflop";
  $("turn").disabled = !active || state.phase !== "flop";
  $("river").disabled = !active || state.phase !== "turn";
  $("showdown").disabled = !active || state.phase !== "river";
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
    render(await request("/api/new", {
      players: Number($("playerCount").value),
      deck_size: Number($("deckSize").value)
    }));
  } catch (error) {
    setNotice(error.message);
  }
}

async function reveal(stage) {
  try {
    render(await request("/api/reveal", { stage }));
  } catch (error) {
    setNotice(error.message);
  }
}

function syncDeckMinimum() {
  const players = Math.max(2, Number($("playerCount").value) || 2);
  const minimum = Math.max(7, 2 * players + 5);
  $("deckSize").min = minimum;
  if (Number($("deckSize").value) < minimum) $("deckSize").value = minimum;
}

$("newGame").addEventListener("click", newGame);
$("flop").addEventListener("click", () => reveal("flop"));
$("turn").addEventListener("click", () => reveal("turn"));
$("river").addEventListener("click", () => reveal("river"));
$("showdown").addEventListener("click", () => reveal("showdown"));
$("playerCount").addEventListener("input", syncDeckMinimum);
syncDeckMinimum();

fetch("/api/state").then((r) => r.json()).then(render).catch(() => {});
