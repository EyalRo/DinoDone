const state = {
  board: null,
  loading: false,
  draggingCopyId: null
};

const columnsEl = document.getElementById("columns");
const boardMetaEl = document.getElementById("board-meta");
const noteEl = document.getElementById("controls-note");
const displayFromInput = document.getElementById("display-from");

function toLocalInputValue(isoString) {
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) {
    return "";
  }
  const pad = (num) => String(num).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function fromLocalInputValue(value) {
  if (!value) return null;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return null;
  return date.toISOString();
}

async function apiFetch(path, options = {}) {
  const resp = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options
  });
  if (!resp.ok) {
    throw new Error(`Request failed: ${resp.status}`);
  }
  return await resp.json();
}

function createCard(copy) {
  const card = document.createElement("div");
  card.className = "card";
  card.draggable = true;
  card.dataset.copyId = copy.id;
  card.style.transform = `rotate(${copy.rotation}deg)`;

  const img = document.createElement("img");
  img.alt = copy.chore;
  img.src = copy.icon_path;
  img.draggable = false;

  const label = document.createElement("span");
  label.textContent = copy.chore;

  card.appendChild(img);
  card.appendChild(label);

  card.addEventListener("dragstart", (event) => {
    const id = String(copy.id);
    state.draggingCopyId = id;
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData("text/plain", id);
    event.dataTransfer.setData("text", id);
  });
  card.addEventListener("dragend", () => {
    state.draggingCopyId = null;
  });

  return card;
}

function createColumn(title, iconPath, actorId) {
  const column = document.createElement("div");
  column.className = "column";
  column.dataset.actorId = actorId ?? "";

  const handleDrop = async (event) => {
    event.preventDefault();
    const copyId = event.dataTransfer.getData("text/plain") || state.draggingCopyId;
    if (!copyId) return;
    const targetActor = actorId === null ? null : actorId;
    await moveCopy(copyId, targetActor);
  };

  const header = document.createElement("div");
  header.className = "column-header";

  if (iconPath) {
    const img = document.createElement("img");
    img.alt = title;
    img.src = iconPath;
    header.appendChild(img);
  }

  const titleEl = document.createElement("div");
  titleEl.textContent = title;
  header.appendChild(titleEl);

  const body = document.createElement("div");
  body.className = "column-body";
  body.addEventListener("dragover", (event) => {
    event.preventDefault();
  });
  body.addEventListener("drop", handleDrop);
  column.addEventListener("dragover", (event) => {
    event.preventDefault();
  });
  column.addEventListener("drop", handleDrop);

  column.appendChild(header);
  column.appendChild(body);

  return { column, body };
}

function renderBoard(board) {
  columnsEl.innerHTML = "";

  const poolColumn = createColumn("Chore pool", "/assets/chores/home.png", null);
  board.pool.forEach((copy) => {
    poolColumn.body.appendChild(createCard(copy));
  });
  columnsEl.appendChild(poolColumn.column);

  board.actors.forEach((actor) => {
    const actorColumn = createColumn(actor.name, actor.icon_path, actor.id);
    const copies = board.by_actor[String(actor.id)] || board.by_actor[actor.id] || [];
    copies.forEach((copy) => {
      actorColumn.body.appendChild(createCard(copy));
    });
    columnsEl.appendChild(actorColumn.column);
  });

  boardMetaEl.textContent = `Display from ${board.display_from} · Updated ${board.generated_at}`;
  displayFromInput.value = toLocalInputValue(board.display_from);
}

async function loadBoard() {
  if (state.loading) return;
  state.loading = true;
  try {
    const board = await apiFetch("/api/board");
    state.board = board;
    renderBoard(board);
  } catch (err) {
    noteEl.textContent = "Failed to load board.";
  } finally {
    state.loading = false;
  }
}

async function moveCopy(copyId, actorId) {
  try {
    await apiFetch("/api/move", {
      method: "POST",
      body: JSON.stringify({ copy_id: copyId, actor_id: actorId })
    });
    await loadBoard();
  } catch (err) {
    noteEl.textContent = "Move failed.";
  }
}

async function clearBoard() {
  try {
    const data = await apiFetch("/api/clear_board", { method: "POST" });
    noteEl.textContent = `Board cleared at ${data.display_from}.`;
    await loadBoard();
  } catch (err) {
    noteEl.textContent = "Clear failed.";
  }
}

async function refreshPool() {
  try {
    await apiFetch("/api/refresh_pool", { method: "POST" });
    noteEl.textContent = "Pool refreshed.";
    await loadBoard();
  } catch (err) {
    noteEl.textContent = "Refresh failed.";
  }
}

async function repopulateFromDate() {
  const displayFrom = fromLocalInputValue(displayFromInput.value);
  if (!displayFrom) {
    noteEl.textContent = "Pick a valid date first.";
    return;
  }
  try {
    const data = await apiFetch("/api/display_from", {
      method: "POST",
      body: JSON.stringify({ display_from: displayFrom })
    });
    noteEl.textContent = `Display from set to ${data.display_from}.`;
    await loadBoard();
  } catch (err) {
    noteEl.textContent = "Repopulate failed.";
  }
}

document.getElementById("clear-board").addEventListener("click", clearBoard);
document.getElementById("refresh-pool").addEventListener("click", refreshPool);
document.getElementById("repopulate").addEventListener("click", repopulateFromDate);

loadBoard();
