const $ = (id) => document.getElementById(id);
let pendingSetup = false,
  firstSetupID = 0,
  checkingSetup = false;
let peer = "",
  peerURL = null;
let state = {},
  align = "center",
  sample = false,
  receipt,
  timer,
  revision = 0,
  selected,
  busy = false,
  lastList = "";
const post = async (path, body) => {
  const res = await fetch(path, {
    method: "POST",
    headers: { "X-Paperpal": "1" },
    body,
  });
  if (!res.ok)
    throw Error(
      (await res.json().catch(() => ({}))).error ||
        "Request failed. Try again.",
    );
  return res;
};
function buttons() {
  $("print").disabled = busy || !receipt;
  $("send").disabled = busy || (!!state.url && !receipt);
  $("test").textContent = sample ? "Clear test receipt" : "Load test receipt";
  $("test").disabled = busy;
  $("hold").disabled = busy;
  $("save").disabled = !receipt;
  $("again").disabled = busy || !receipt;
}
function show(blob, empty = "") {
  receipt = blob;
  URL.revokeObjectURL($("preview").src);
  if (blob) $("preview").src = URL.createObjectURL(blob);
  $("paper").hidden = !!empty || !blob;
  $("empty").hidden = !!blob;
  $("empty").textContent = empty;
  buttons();
}
function update() {
  const n = ++revision;
  clearTimeout(timer);
  $("feedback").textContent = "";
  $("length").textContent = $("note").value.length + " / 1200";
  receipt = null;
  buttons();
  if (!$("note").value.trim() && !sample && !$("photo").files.length) {
    show(null, "No preview");
    return;
  }
  timer = setTimeout(async () => {
    const f = new FormData($("editor"));
    f.set("align", align);
    if (sample) f.set("sample", "yes");
    try {
      const blob = await (await post("/preview", f)).blob();
      if (n === revision) show(blob);
    } catch (e) {
      if (n === revision) show(null, e.message);
    }
  }, 180);
}
$("align").onclick = (e) => {
  if (!e.target.dataset.align) return;
  align = e.target.dataset.align;
  for (const b of $("align").children)
    b.classList.toggle("selected", b === e.target);
  update();
};
$("choose").onclick = () => $("photo").click();
$("remove").onclick = () => {
  $("photo").value = "";
  picture();
};
function picture() {
  sample = false;
  const file = $("photo").files[0];

  $("remove").hidden = $("modes").hidden = !file;

  $("filename").textContent = file ? file.name : "No file selected";
  update();
}
$("photo").onchange = picture;
$("drop").ondragover = (e) => e.preventDefault();
$("drop").ondrop = (e) => {
  e.preventDefault();
  $("photo").files = e.dataTransfer.files;
  picture();
};
$("test").onclick = () => {
  if (
    ($("note").value.trim() || $("photo").files.length) &&
    !confirm(
      sample
        ? "Clear the current receipt?"
        : "Replace the current receipt with a test print?",
    )
  )
    return;
  sample = !sample;
  $("photo").value = "";
  $("note").value = sample ? "PRINTER TEST\nEpson TM-T88V\n0123456789" : "";
  $("filename").textContent = sample ? "Mountains.png" : "No file selected";
  $("remove").hidden = $("modes").hidden = !sample;
  update();
};
$("editor").oninput = (e) => {
  if (e.target !== $("hold")) update();
};
$("save").onclick = () => {
  const link = document.createElement("a");
  link.href = $("preview").src;
  link.download = "receipt.png";
  link.click();
};
async function queueList() {
  const res = await fetch("/held-list");
  const data = await res.json();
  if (!res.ok) throw Error(data.error || "Cannot load setup queue.");
  $("review").textContent = "Setup queue (" + data.ids.length + ")";
  return data.ids;
}
function sendLabel() {
  $("destination").textContent = $("hold").checked
    ? "Add to queue"
    : peer
      ? "Send to " + peer
      : state.url
        ? "Send receipt"
        : "Pair printers";
}
$("hold").onchange = sendLabel;
$("closeQueue").onclick = () => $("queue").close();
async function reviewQueue() {
  if (!$("queue").open) $("queue").showModal();
  $("queued").replaceChildren();
  $("queueStatus").textContent = "Loading…";
  try {
    const ids = await queueList();
    $("queueStatus").textContent = ids.length ? "" : "No receipts waiting.";
    ids.forEach((id, i) => {
      const row = document.createElement("div");
      const img = document.createElement("img");
      img.src = "/held/" + id;
      img.alt = "Receipt " + (i + 1);
      const remove = document.createElement("button");
      remove.textContent = "Remove";
      remove.onclick = async () => {
        if (!confirm("Remove receipt " + (i + 1) + " from the setup queue?"))
          return;
        remove.disabled = true;
        try {
          await post("/held/" + id);
          await reviewQueue();
        } catch (e) {
          remove.disabled = false;
          $("queueStatus").textContent = e.message;
        }
      };
      row.append(String(i + 1), img, remove);
      $("queued").append(row);
    });
  } catch (e) {
    $("queueStatus").textContent = e.message;
  }
}
$("review").onclick = reviewQueue;
async function submit(path) {
  if (busy) return;
  busy = true;
  buttons();
  $("feedback").textContent =
    path === "/held"
      ? "Adding to queue…"
      : path === "/send"
        ? "Sending…"
        : "Printing…";
  try {
    await post(path, path.startsWith("/inbox") ? null : receipt);
    if (path === "/held") queueList().catch(() => {});
    $("feedback").textContent =
      path === "/held"
        ? "Queued for the next pairing."
        : path === "/send"
          ? peer
            ? "Delivered to " + peer + "’s mailbox."
            : "Delivered to the other mailbox."
          : "Sent to the printer.";
    refresh();
  } catch (e) {
    $("feedback").textContent = e.message;
  } finally {
    busy = false;
    buttons();
  }
}
$("editor").onsubmit = (e) => {
  e.preventDefault();
  submit("/print");
};
$("send").onclick = () =>
  state.url ? submit($("hold").checked ? "/held" : "/send") : settings();
$("again").onclick = () => submit("/inbox/" + selected);
function settings() {
  const f = $("pair").elements;
  f.url.value = state.url || "";
  f.words.value = "";
  $("advanced").open = false;
  $("join").hidden = !!state.url;
  $("connected").hidden = !state.url;
  $("savePair").textContent = state.url ? "Save settings" : "Pair printers";
  $("owner").hidden = true;
  $("codebox").hidden = true;
  if (state.url) {
    fetch("/owner")
      .then((r) => r.json())
      .then((data) => {
        $("owner").hidden = !data.owner;
      })
      .catch(() => {});
  }
  f.key.value = "";
  f.key.placeholder = state.url
    ? "Leave blank to keep current key"
    : "Paste your private key";
  f.auto.checked = !!state.auto;
  $("unpair").hidden = !state.url;
  $("error").textContent = "";
  $("settings").showModal();
}
$("gear").onclick = settings;
$("close").onclick = () => $("settings").close();
$("settings").onclose = () => {
  $("pair").elements.key.value = "";
  $("pair").elements.words.value = "";
  $("words").textContent = "";
};
$("invite").onclick = async () => {
  $("invite").disabled = true;
  $("error").textContent = "";
  try {
    const waiting = await queueList();
    if (
      waiting.length &&
      !confirm(
        "The next computer to use this code will receive " +
          waiting.length +
          " queued " +
          (waiting.length === 1 ? "receipt" : "receipts") +
          ". Create the code?",
      )
    )
      return;
    const data = await (await post("/invite")).json();
    if ($("settings").open) {
      $("words").textContent = data.words;
      $("codebox").hidden = false;
    }
  } catch (e) {
    $("error").textContent = e.message;
  } finally {
    $("invite").disabled = false;
  }
};
$("revoke").onclick = async () => {
  if (!confirm("Cancel any unused code and disconnect the paired computer?"))
    return;
  try {
    await post("/revoke");
    $("words").textContent = "";
    $("codebox").hidden = true;
    $("error").textContent = "Code and paired access revoked.";
  } catch (e) {
    $("error").textContent = e.message;
  }
};
$("unpair").onclick = () => {
  if (
    !confirm(
      "Remove the saved mailbox from this computer? You will need a new code or the original key to reconnect.",
    )
  )
    return;
  $("pair").elements.url.value = "";
  $("pair").requestSubmit();
};
$("pair").onsubmit = async (e) => {
  e.preventDefault();
  const form = new FormData($("pair"));
  if (!state.url && !form.get("words").trim() && !form.get("key").trim()) {
    $("error").textContent = "Enter the six words you received.";
    return;
  }
  if (!state.url && form.get("key").trim() && !form.get("url").trim()) {
    $("error").textContent = "Enter the URL for this key.";
    return;
  }
  $("savePair").disabled = true;
  try {
    const result = await (await post("/settings", form)).json();
    $("settings").close();
    if (result.released) {
      firstSetupID = state.inbox?.[0]?.[0] || 0;
      pendingSetup = true;
      checkingSetup = true;
      selected = undefined;
      tab(true);
      $("feedback").textContent = "Receiving queued receipts…";
      await refresh();
      for (let i = 0; i < 12 && pendingSetup; i++) {
        if (
          state.inbox.filter(([id]) => id > firstSetupID).length >=
          result.released
        )
          break;
        await new Promise((resolve) => setTimeout(resolve, 600));
        await refresh();
      }
      checkingSetup = false;
      return;
    }
    await refresh();
    $("feedback").textContent = state.url
      ? "Mailbox connected."
      : "Disconnected.";
  } catch (err) {
    $("error").textContent = err.message;
  } finally {
    $("savePair").disabled = false;
  }
};
async function letters() {
  const list = $("letters");
  list.replaceChildren();
  const items = [...(state.inbox || [])];
  if (pendingSetup) {
    items.splice(
      0,
      items.length,
      ...items.filter(([id]) => id > firstSetupID).reverse(),
      ...items.filter(([id]) => id <= firstSetupID),
    );
  }
  $("again").hidden = !items.length || state.senderOnly;
  if (!items.length) {
    list.textContent = checkingSetup
      ? "Checking mailbox…"
      : state.url
        ? "No receipts yet."
        : "Open Settings to pair this computer.";
    show(null, "No receipt selected");
    return;
  }
  if (!items.some(([id]) => id === selected)) selected = items[0][0];
  for (const [id, date, status] of items) {
    const b = document.createElement("button");
    b.textContent =
      (pendingSetup && id > firstSetupID
        ? "Receipt " + (items.findIndex((x) => x[0] === id) + 1)
        : new Date(date * 1000).toLocaleString()) +
      " · " +
      status;
    b.onclick = () => {
      selected = id;
      letters();
    };
    if (selected === id) b.className = "selected";
    list.append(b);
  }
  const n = ++revision;
  show(null, "Loading…");
  try {
    const res = await fetch("/inbox/" + selected);
    if (!res.ok) throw Error();
    const image = await res.blob();
    if (n === revision) show(image);
  } catch {
    if (n === revision) show(null, "Could not load receipt.");
  }
}
function tab(inbox) {
  clearTimeout(timer);
  revision++;
  if (!inbox) {
    pendingSetup = false;
    checkingSetup = false;
  }
  $("editor").hidden = $("test").hidden = inbox;
  $("inbox").hidden = !inbox;
  $("mail").classList.toggle("active", inbox);
  $("compose").classList.toggle("active", !inbox);
  $("heading").textContent = inbox
    ? peer
      ? "From " + peer
      : "Inbox"
    : "New receipt";
  $("feedback").textContent = "";
  inbox ? letters() : update();
}
$("compose").onclick = () => tab(false);
$("mail").onclick = () => tab(true);
async function refresh() {
  try {
    state = await (await fetch("/status")).json();
    if (peerURL !== state.url) {
      $("queueControls").hidden = true;
      $("hold").checked = false;
      peerURL = state.url;
      peer = "";
      $("destination").textContent = state.url
        ? "Send receipt"
        : "Pair printers";
      if (state.url) {
        const url = state.url;
        fetch("/owner")
          .then(async (r) => {
            if (!r.ok) throw Error();
            const data = await r.json();
            if (peerURL !== url) return;
            peer = data.peer || "";
            $("queueControls").hidden = !data.owner;
            if (data.owner) queueList().catch(() => {});
            $("destination").textContent = peer
              ? "Send to " + peer
              : "Send receipt";
            $("connected").textContent = peer
              ? "Connected to " + peer
              : "Mailbox connected";
            if (!$("inbox").hidden && peer)
              $("heading").textContent = "From " + peer;
          })
          .catch(() => {
            peerURL = null;
          });
      }
    }
    if (
      pendingSetup &&
      state.inbox.some(([id]) => id > firstSetupID) &&
      $("feedback").textContent.startsWith("Receiving ")
    )
      $("feedback").textContent = "";
    $("print").hidden = !!state.senderOnly;
    $("send").classList.toggle("primary", !!state.senderOnly);
    buttons();
    $("pair").elements.auto.closest("label").hidden = !!state.senderOnly;
    const usb = state.senderOnly
      ? "Send only"
      : state.usb
        ? "TM-T88V connected"
        : "USB offline";
    $("usb").textContent = state.label ? state.label + " · " + usb : usb;
    if (state.label) document.title = state.label + " | Paperpal";
    $("usb").classList.toggle("on", state.usb);
    $("warning").textContent = state.error;
    $("count").textContent =
      state.inbox.filter((row) => row[2] === "New").length || "";
    const key = JSON.stringify([state.inbox, state.url]);
    if (key !== lastList && !$("inbox").hidden) letters();
    lastList = key;
  } catch {
    $("warning").textContent = "Cannot reach the local Paperpal app.";
  }
}
update();
refresh();
setInterval(refresh, 5000);
window.addEventListener("focus", () => {
  if (!$("queueControls").hidden) queueList().catch(() => {});
});
