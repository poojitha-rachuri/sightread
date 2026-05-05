// SightRead PWA — capture page → read along → coaching speech.
// Talks to the local engine on the same Wi-Fi (or laptop hotspot, fully offline).

const API = location.origin;

const views = Object.fromEntries(
  [...document.querySelectorAll("[data-view]")].map((el) => [el.dataset.view, el])
);
const show = (name) => {
  for (const [n, el] of Object.entries(views)) el.classList.toggle("hidden", n !== name);
};

const state = {
  childId: null,
  childLang: "en",
  bookId: null,
  page: null,
  lineIdx: 0,
  stream: null,
};

// ---- Setup ----
document.getElementById("startBtn").addEventListener("click", async () => {
  const name = document.getElementById("childName").value.trim() || "friend";
  state.childLang = document.getElementById("childLang").value;
  const fd = new FormData();
  fd.append("name", name);
  fd.append("language", state.childLang);
  const r = await fetch(`${API}/child`, { method: "POST", body: fd }).then((r) => r.json());
  state.childId = r.child_id;
  await openCamera();
  show("capture");
});

// ---- Camera ----
async function openCamera() {
  if (state.stream) return;
  try {
    state.stream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: { ideal: "environment" }, width: { ideal: 1600 } },
      audio: false,
    });
    document.getElementById("cam").srcObject = state.stream;
  } catch (e) {
    alert("Camera permission needed: " + e.message);
  }
}

document.getElementById("snapBtn").addEventListener("click", async () => {
  const video = document.getElementById("cam");
  const canvas = document.createElement("canvas");
  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;
  canvas.getContext("2d").drawImage(video, 0, 0);
  const blob = await new Promise((res) => canvas.toBlob(res, "image/jpeg", 0.92));

  document.getElementById("snapBtn").textContent = "Reading the page…";
  document.getElementById("snapBtn").disabled = true;

  const fd = new FormData();
  fd.append("image", blob, "page.jpg");
  const r = await fetch(`${API}/page`, { method: "POST", body: fd }).then((r) => r.json());

  state.bookId = r.book_id;
  state.page = r.page;
  state.lineIdx = 0;

  if (!state.page.lines || state.page.lines.length === 0) {
    document.getElementById("snapBtn").textContent = "Couldn't read — try again";
    document.getElementById("snapBtn").disabled = false;
    return;
  }

  // stop camera to free mic
  state.stream.getTracks().forEach((t) => t.stop());
  state.stream = null;

  renderLine();
  show("read");
});

// ---- Read along ----
function renderLine() {
  const line = state.page.lines[state.lineIdx];
  document.getElementById("lineCounter").textContent =
    `Line ${state.lineIdx + 1} / ${state.page.lines.length}`;
  document.getElementById("expectedLine").textContent = line.text;
  document.getElementById("coach").textContent = "";
}

let recorder = null;
let chunks = [];
const micBtn = document.getElementById("micBtn");

const startRec = async () => {
  if (recorder) return;
  const mic = await navigator.mediaDevices.getUserMedia({ audio: true });
  const mime = MediaRecorder.isTypeSupported("audio/webm") ? "audio/webm" : "";
  recorder = new MediaRecorder(mic, mime ? { mimeType: mime } : undefined);
  chunks = [];
  recorder.ondataavailable = (e) => e.data.size && chunks.push(e.data);
  recorder.onstop = async () => {
    mic.getTracks().forEach((t) => t.stop());
    const blob = new Blob(chunks, { type: chunks[0]?.type || "audio/webm" });
    await sendTurn(blob);
    recorder = null;
  };
  recorder.start();
  micBtn.classList.add("recording");
};

const stopRec = () => {
  if (recorder && recorder.state === "recording") recorder.stop();
  micBtn.classList.remove("recording");
};

micBtn.addEventListener("pointerdown", (e) => { e.preventDefault(); startRec(); });
micBtn.addEventListener("pointerup", stopRec);
micBtn.addEventListener("pointerleave", stopRec);
micBtn.addEventListener("pointercancel", stopRec);

async function sendTurn(audioBlob) {
  document.getElementById("hint").textContent = "Listening…";
  const fd = new FormData();
  fd.append("child_id", state.childId);
  fd.append("child_language", state.childLang);
  fd.append("book_id", state.bookId);
  fd.append("line_idx", state.lineIdx);
  fd.append("audio", audioBlob, "turn.webm");
  const r = await fetch(`${API}/turn`, { method: "POST", body: fd }).then((r) => r.json());

  document.getElementById("coach").textContent = r.coaching_speech || "";
  if (r.miscued_word) {
    const expEl = document.getElementById("expectedLine");
    const safe = (r.miscued_word + "").replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    expEl.innerHTML = expEl.textContent.replace(
      new RegExp(`\\b${safe}\\b`, "i"),
      (m) => `<mark>${m}</mark>`
    );
  }
  if (r.coaching_speech) speak(r.coaching_speech, state.childLang);

  if (r.done) {
    document.getElementById("hint").textContent = "🎉 Page complete";
    return;
  }
  if (r.advance) {
    state.lineIdx = r.next_line_idx;
    setTimeout(() => { renderLine(); document.getElementById("hint").textContent = "Tap and hold while you read."; }, 1400);
  } else {
    document.getElementById("hint").textContent = "Try again 🙂";
  }
}

function speak(text, lang) {
  if (!("speechSynthesis" in window)) return;
  const u = new SpeechSynthesisUtterance(text);
  u.lang = lang === "en" ? "en-US" : lang;
  u.rate = 0.95;
  speechSynthesis.cancel();
  speechSynthesis.speak(u);
}

// ---- Parent dashboard ----
document.getElementById("parentBtn").addEventListener("click", async () => {
  const r = await fetch(`${API}/progress/${state.childId}?since_minutes=60`).then((r) => r.json());
  document.getElementById("stats").innerHTML = `
    <div class="stat"><div class="n">${r.total}</div><div class="l">words tried</div></div>
    <div class="stat"><div class="n">${Math.round(r.accuracy * 100)}%</div><div class="l">accuracy</div></div>
    <div class="stat"><div class="n">${r.correct}</div><div class="l">got right</div></div>
  `;
  document.getElementById("drillList").innerHTML = Object.entries(r.word_misses || {})
    .sort((a, b) => b[1] - a[1])
    .slice(0, 8)
    .map(([w, n]) => `<li>${w} <b>×${n}</b></li>`)
    .join("") || "<li>None today ✨</li>";
  document.getElementById("phonemeList").innerHTML = Object.entries(r.phoneme_misses || {})
    .sort((a, b) => b[1] - a[1])
    .map(([p, n]) => `<li>${p} <b>×${n}</b></li>`)
    .join("") || "<li>None today ✨</li>";
  show("parent");
});
document.getElementById("backBtn").addEventListener("click", () => show("read"));
