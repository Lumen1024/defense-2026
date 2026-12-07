const $ = (id) => document.getElementById(id);
const phaseLabels = {
  setup: "Ожидание",
  preflop: "Префлоп",
  flop: "Флоп",
  turn: "Тёрн",
  river: "Ривер",
  showdown: "Шоудаун"
};
const eventLabels = {
  system: "система",
  keys: "ключи",
  mapping: "кодирование",
  shuffle: "шифрование",
  ready: "готово",
  deal: "раздача",
  community: "стол",
  reveal: "вскрытие"
};

let protocolData = null;
let protocolStep = 0;

function esc(value) {
  return String(value).replace(/[&<>"']/g, (char) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;"
  })[char]);
}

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
  closeProtocol();
  protocolData = null;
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

function protocolEvent(event, index, active) {
  return `<article class="protocol-event ${active ? "active" : ""}" data-step="${index}">
    <span class="event-kind">${esc(eventLabels[event.type] || event.type)}</span>
    <p>${esc(event.text)}</p>
  </article>`;
}

function currentEvent(event) {
  const details = event.details && event.details.length
    ? `<details open><summary>Детали</summary><pre>${esc(event.details.join("\n"))}</pre></details>`
    : "";
  return `<span class="event-kind">${esc(eventLabels[event.type] || event.type)}</span>
    <p>${esc(event.text)}</p>${details}`;
}

function renderProtocol() {
  const events = protocolData && protocolData.events ? protocolData.events : [];
  if (!events.length) {
    $("stepLabel").textContent = "шаг 0 / 0";
    $("currentEvent").textContent = "Сначала создайте раздачу.";
    $("eventList").innerHTML = "";
    return;
  }

  protocolStep = Math.min(Math.max(protocolStep, 0), events.length - 1);
  $("stepLabel").textContent = `шаг ${protocolStep + 1} / ${events.length}`;
  $("currentEvent").innerHTML = currentEvent(events[protocolStep]);
  $("eventList").innerHTML = events
    .map((event, index) => protocolEvent(event, index, index === protocolStep))
    .join("");

  document.querySelectorAll(".protocol-event").forEach((element) => {
    element.addEventListener("click", () => {
      protocolStep = Number(element.dataset.step);
      renderProtocol();
    });
  });

  const active = document.querySelector(".protocol-event.active");
  if (active) active.scrollIntoView({ block: "nearest" });
}

function openProtocol() {
  fetch("/api/protocol")
    .then((response) => response.json())
    .then((data) => {
      protocolData = data;
      protocolStep = Math.max(0, (data.events || []).length - 1);
      $("scrim").hidden = false;
      $("protocolPanel").classList.add("open");
      $("protocolPanel").setAttribute("aria-hidden", "false");
      document.body.classList.add("drawer-open");
      renderProtocol();
    })
    .catch(() => setNotice("Не удалось загрузить протокол."));
}

function closeProtocol() {
  $("scrim").hidden = true;
  $("protocolPanel").classList.remove("open");
  $("protocolPanel").setAttribute("aria-hidden", "true");
  document.body.classList.remove("drawer-open");
}

function moveStep(delta) {
  const events = protocolData && protocolData.events ? protocolData.events : [];
  if (!events.length) return;
  protocolStep = Math.min(Math.max(protocolStep + delta, 0), events.length - 1);
  renderProtocol();
}

$("newGame").addEventListener("click", newGame);
$("flop").addEventListener("click", () => reveal("flop"));
$("turn").addEventListener("click", () => reveal("turn"));
$("river").addEventListener("click", () => reveal("river"));
$("showdown").addEventListener("click", () => reveal("showdown"));
$("protocol").addEventListener("click", openProtocol);
$("closeProtocol").addEventListener("click", closeProtocol);
$("scrim").addEventListener("click", closeProtocol);
$("firstStep").addEventListener("click", () => {
  protocolStep = 0;
  renderProtocol();
});
$("prevStep").addEventListener("click", () => moveStep(-1));
$("nextStep").addEventListener("click", () => moveStep(1));
$("lastStep").addEventListener("click", () => {
  const events = protocolData && protocolData.events ? protocolData.events : [];
  protocolStep = Math.max(0, events.length - 1);
  renderProtocol();
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") closeProtocol();
});
$("playerCount").addEventListener("input", syncDeckMinimum);
syncDeckMinimum();

fetch("/api/state").then((r) => r.json()).then(render).catch(() => {});
