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
