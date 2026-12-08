"use strict";

const $ = (id) => document.getElementById(id);
let status = null;
let lastHeard = "";

// ---------------------------------------------------------------- helpers

async function api(path, { method, json, form } = {}) {
  const opts = { method: method || (json || form ? "POST" : "GET"), headers: {} };
  if (json !== undefined) {
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(json);
  } else if (form) {
    opts.body = form;
  }
  const res = await fetch(path, opts);
  let data = {};
  try { data = await res.json(); } catch { /* not JSON */ }
  if (!res.ok || data.ok === false) throw new Error(data.error || `Request failed (${res.status})`);
  return data;
}

function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "class") node.className = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else if (v !== undefined && v !== null) node.setAttribute(k, v);
  }
  for (const child of children) node.append(child);
  return node;
}

const clock = (t = Date.now()) =>
  new Date(t).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });

let toastTimer;
function toast(message, isError = false) {
  const t = $("toast");
  t.textContent = message;
  t.className = "toast show" + (isError ? " error" : "");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (t.className = "toast"), isError ? 5000 : 2500);
}

function log(message, isError = false) {
  const list = $("log");
  list.prepend(el("li", { class: isError ? "error" : "" }, el("time", {}, clock()), message));
  while (list.children.length > 100) list.lastChild.remove();
}

async function busy(button, task) {
  button.disabled = true;
  try { await task(); }
  catch (err) { toast(err.message, true); log(err.message, true); }
  finally { button.disabled = false; }
}

function setChip(id, on, label, cls) {
  const chip = $(id);
  chip.className = "chip" + (on ? " on" : "") + (cls ? " " + cls : "");
  chip.lastChild.textContent = label;
}

// ---------------------------------------------------------------- status

async function refreshStatus() {
  try { status = await api("/api/status"); } catch { return; }
  const { camera, speech, settings } = status;

  const camBtn = $("cameraToggle");
  camBtn.textContent = camera.running ? "Stop camera" : "Start camera";
  camBtn.className = "btn " + (camera.running ? "stop" : "primary");
  setChip("chipCamera", camera.running, camera.running ? `Camera ${camera.index}` : "Camera off");
  const video = $("video");
  if (camera.running && !video.getAttribute("src")) {
    video.src = "/video_feed?t=" + Date.now();
  } else if (!camera.running && video.getAttribute("src")) {
    video.removeAttribute("src");
  }
  $("videoEmpty").hidden = camera.running;
  $("cameraIndex").value = String(settings.camera_index);
  $("cameraIndex").disabled = camera.running;
  renderInView(camera.in_view);

  const micBtn = $("micToggle");
  micBtn.textContent = speech.running ? "Stop listening" : "Start listening";
  micBtn.className = "btn " + (speech.running ? "stop" : "primary");
  setChip("chipMic", speech.running, speech.running ? "Listening" : "Mic off");
  $("micDevice").disabled = speech.running;
  $("modelWarning").hidden = speech.model_ready;
  if (!speech.running) $("micLevel").style.width = "0";

  $("greetKnown").checked = settings.greet_known;
  $("speakPrompts").checked = settings.speak_prompts;
}

function renderInView(names) {
  $("inView").textContent = names && names.length ? names.join(", ") : "nobody";
}

setInterval(() => {
  if (status && status.camera.running) {
    api("/api/status").then((s) => {
      status = s;
      $("fps").textContent = s.camera.running ? `${s.camera.fps} fps` : "";
    }).catch(() => {});
  } else {
    $("fps").textContent = "";
  }
}, 2000);

// ---------------------------------------------------------------- camera

$("cameraToggle").addEventListener("click", (e) => busy(e.target, async () => {
  const running = status && status.camera.running;
  await api(running ? "/api/camera/stop" : "/api/camera/start", { method: "POST" });
  await refreshStatus();
}));

$("cameraIndex").addEventListener("change", (e) =>
  api("/api/settings", { json: { camera_index: e.target.value } }).catch((err) => toast(err.message, true)));

for (const [id, key] of [["greetKnown", "greet_known"], ["speakPrompts", "speak_prompts"]]) {
  $(id).addEventListener("change", (e) =>
    api("/api/settings", { json: { [key]: e.target.checked } }).catch((err) => toast(err.message, true)));
}

$("video").addEventListener("error", () => setTimeout(refreshStatus, 500));

// ---------------------------------------------------------------- new faces

async function loadPending() {
  const { pending } = await api("/api/pending");
  const list = $("pendingList");
  const existing = new Map([...list.children].map((n) => [n.dataset.id, n]));
  for (const item of pending) {
    if (!existing.has(item.id)) list.append(pendingItem(item));
    existing.delete(item.id);
  }
  for (const node of existing.values()) node.remove();
  $("pendingCard").hidden = pending.length === 0;
  $("pendingCount").textContent = pending.length;
}

function pendingItem(item) {
  const input = el("input", { type: "text", placeholder: "Their name", maxlength: "40", required: "" });
  const save = el("button", { class: "btn primary small", type: "submit" }, "Save");
  const heard = el("button", {
    class: "btn small", type: "button", title: "Use the last thing the microphone heard",
    onclick: () => { if (lastHeard) input.value = lastHeard; else toast("I haven't heard anything yet."); input.focus(); },
  }, "Use what I heard");
  const dismiss = el("button", {
    class: "btn ghost small", type: "button",
    onclick: (e) => busy(e.target, async () => {
      await api(`/api/pending/${item.id}/dismiss`, { method: "POST" });
      await loadPending();
    }),
  }, "Dismiss");
  const form = el("form", {
    onsubmit: (e) => {
      e.preventDefault();
      busy(save, async () => {
        const { name } = await api(`/api/pending/${item.id}/name`, { json: { name: input.value } });
        toast(`Saved ${name}.`);
        await loadPending();
      });
    },
  }, input, el("div", { class: "actions" }, save, heard, dismiss));
  return el("div", { class: "pending", "data-id": item.id },
    el("img", { src: `/api/pending/${item.id}.jpg`, alt: "Unrecognised face" }), form);
}

// ---------------------------------------------------------------- known people

async function loadKnown() {
  const { faces } = await api("/api/faces");
  const grid = $("knownGrid");
  grid.replaceChildren();
  const people = new Set(faces.map((f) => f.name));
  $("knownCount").textContent = faces.length ? `· ${people.size}` : "";
  if (!faces.length) {
    grid.append(el("p", { class: "empty-note" },
      "No one yet. Start the camera and name new faces, or add a photo above."));
    return;
  }
  for (const face of faces) {
    const del = el("button", {
      class: "del", title: `Delete this photo of ${face.name}`, "aria-label": `Delete ${face.name}`,
      onclick: (e) => {
        if (!confirm(`Delete this photo of ${face.name}? I won't recognise them from it any more.`)) return;
        busy(e.currentTarget, async () => { await api(`/api/faces/${encodeURIComponent(face.file)}`, { method: "DELETE" }); });
      },
    }, "✕");
    const card = el("div", { class: "person" },
      el("img", { src: `/api/faces/image/${encodeURIComponent(face.file)}?t=${Date.now()}`, alt: face.name, loading: "lazy" }),
      el("div", { class: "meta" }, el("span", { class: "name", title: face.name }, face.name), del));
    if (!face.ok) card.append(el("div", { class: "note" }, "No face found in this photo"));
    grid.append(card);
  }
}

$("uploadFile").addEventListener("change", (e) => {
  const file = e.target.files[0];
  $("uploadFileLabel").textContent = file ? file.name : "Choose a photo…";
  if (file && !$("uploadName").value) $("uploadName").value = file.name.replace(/\.[^.]+$/, "");
});

$("uploadForm").addEventListener("submit", (e) => {
  e.preventDefault();
  const button = e.target.querySelector("button");
  busy(button, async () => {
    const form = new FormData();
    form.append("name", $("uploadName").value);
    form.append("photo", $("uploadFile").files[0]);
    const { name } = await api("/api/faces", { form });
    toast(`Added ${name}.`);
    e.target.reset();
    $("uploadFileLabel").textContent = "Choose a photo…";
  });
});

// ---------------------------------------------------------------- microphone

async function loadDevices() {
  const select = $("micDevice");
  try {
    const { devices } = await api("/api/audio/devices");
    const chosen = status ? status.settings.mic_device : null;
    select.replaceChildren(el("option", { value: "" }, "System default"));
    for (const d of devices) {
      select.append(el("option", { value: String(d.index) },
        `${d.name} · ${d.hostapi}${d.default ? " (default)" : ""}`));
    }
    select.value = chosen === null || chosen === undefined ? "" : String(chosen);
    if (select.value === "" && chosen !== null && chosen !== undefined) {
      toast("Your saved microphone wasn't found, so I'm using the default.", true);
    }
  } catch (err) {
    toast(err.message, true);
  }
}

$("micDevice").addEventListener("change", (e) =>
  api("/api/settings", { json: { mic_device: e.target.value } }).catch((err) => toast(err.message, true)));

$("micRefresh").addEventListener("click", (e) => busy(e.currentTarget, loadDevices));

$("micToggle").addEventListener("click", (e) => busy(e.target, async () => {
  const running = status && status.speech.running;
  await api(running ? "/api/speech/stop" : "/api/speech/start", { method: "POST" });
  await refreshStatus();
}));

function addTranscript(text, time) {
  const list = $("transcript");
  list.querySelector(".empty")?.remove();
  list.prepend(el("li", {}, el("time", {}, clock(time)), text));
  while (list.children.length > 50) list.lastChild.remove();
}

// ---------------------------------------------------------------- speak

$("sayForm").addEventListener("submit", (e) => {
  e.preventDefault();
  const input = $("sayText");
  const button = e.target.querySelector("button");
  busy(button, async () => {
    await api("/api/say", { json: { text: input.value } });
    input.value = "";
  });
});

// ---------------------------------------------------------------- live events

function connectEvents() {
  const source = new EventSource("/api/events");
  source.onopen = () => {
    setChip("chipLink", true, "Connected");
    refreshStatus();
    loadPending().catch(() => {});
    loadKnown().catch(() => {});
  };
  source.onerror = () => setChip("chipLink", false, "Reconnecting…", "bad");
  source.onmessage = (msg) => {
    const ev = JSON.parse(msg.data);
    const time = ev.time * 1000;
    switch (ev.type) {
      case "status": refreshStatus(); break;
      case "faces_in_view": renderInView(ev.names); break;
      case "pending_changed": loadPending().catch(() => {}); break;
      case "known_changed": loadKnown().catch(() => {}); break;
      case "mic_level": $("micLevel").style.width = `${Math.round(ev.level * 100)}%`; break;
      case "partial": $("partial").textContent = ev.text ? `${ev.text}…` : ""; break;
      case "transcript":
        lastHeard = ev.text;
        addTranscript(ev.text, time);
        log(`Heard: “${ev.text}”`);
        break;
      case "tts":
        setChip("chipVoice", true, "Speaking", "busy");
        clearTimeout(connectEvents.voiceTimer);
        connectEvents.voiceTimer = setTimeout(() => setChip("chipVoice", false, "Voice"), 2500);
        log(`Said: “${ev.text}”`);
        break;
      case "info": log(ev.message); break;
      case "error":
        toast(`${ev.source}: ${ev.message}`, true);
        log(`${ev.source} error: ${ev.message}`, true);
        break;
    }
  };
}

setChip("chipVoice", false, "Voice");
refreshStatus().then(loadDevices).finally(() =>
  setTimeout(() => document.body.classList.remove("preload"), 300));
connectEvents();
