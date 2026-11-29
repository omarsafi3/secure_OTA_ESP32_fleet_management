/* ============================================================================
   ISIMS Secure OTA Fleet — Moteur ressort physique (Apple Fluid Interfaces)
   ============================================================================ */

const reducedMotionQuery = window.matchMedia("(prefers-reduced-motion: reduce)");

/**
 * Solveur de ressort 1D paramétré à la manière d'Apple (dampingRatio + response).
 * Interruptible à tout moment : conserve la valeur et la vitesse courantes.
 */
class Spring {
  constructor(initial = 0, { damping = 1.0, response = 0.35 } = {}) {
    this.value = initial;
    this.target = initial;
    this.velocity = 0;
    this.damping = damping;
    this.response = response;
    this._raf = null;
    this._lastTs = 0;
    this._onUpdate = () => {};
    this._onRest = null;
  }

  onUpdate(fn) {
    this._onUpdate = fn;
    return this;
  }

  snap(val) {
    this.cancel();
    this.value = val;
    this.target = val;
    this.velocity = 0;
    this._onUpdate(val);
  }

  cancel() {
    if (this._raf) {
      cancelAnimationFrame(this._raf);
      this._raf = null;
    }
  }

  animateTo(target, { velocity = null, damping = null, response = null, onRest = null } = {}) {
    if (reducedMotionQuery.matches) {
      this.snap(target);
      if (onRest) onRest();
      return;
    }
    this.target = target;
    if (velocity !== null) this.velocity = velocity;
    if (damping !== null) this.damping = damping;
    if (response !== null) this.response = response;
    this._onRest = onRest;

    if (!this._raf) {
      this._lastTs = performance.now();
      this._raf = requestAnimationFrame((ts) => this._step(ts));
    }
  }

  _step(ts) {
    const dt = Math.min((ts - this._lastTs) / 1000, 0.032) || 0.016;
    this._lastTs = ts;

    const omega = (2 * Math.PI) / Math.max(this.response, 0.08);
    const stiffness = omega * omega;
    const c = 2 * this.damping * omega;

    const disp = this.value - this.target;
    const accel = -stiffness * disp - c * this.velocity;
    this.velocity += accel * dt;
    this.value += this.velocity * dt;

    this._onUpdate(this.value);

    if (Math.abs(this.target - this.value) < 0.35 && Math.abs(this.velocity) < 1.5) {
      this.value = this.target;
      this.velocity = 0;
      this._raf = null;
      this._onUpdate(this.target);
      if (this._onRest) {
        const cb = this._onRest;
        this._onRest = null;
        cb();
      }
      return;
    }
    this._raf = requestAnimationFrame((nextTs) => this._step(nextTs));
  }
}

/** Fonction Apple de projection de quantité de mouvement (WWDC 2018) */
function projectMomentum(velocityPxPerSec, decelerationRate = 0.998) {
  return (velocityPxPerSec / 1000) * decelerationRate / (1 - decelerationRate);
}

/** Résistance élastique aux limites (rubber-banding) */
function rubberband(overshoot, dimension, constant = 0.55) {
  return (overshoot * dimension * constant) / (dimension + constant * Math.abs(overshoot));
}

/* --- État global & Références DOM --- */
const apiKeyInput = document.getElementById("apiKeyInput");
apiKeyInput.value = localStorage.getItem("fleet_api_key") || "isims-ota-admin-key-2026";
apiKeyInput.addEventListener("change", () => {
  localStorage.setItem("fleet_api_key", apiKeyInput.value.trim());
  showToast("Clé API enregistrée localement.", "ok");
});

let state = {
  devices: [],
  firmwares: [],
  rollouts: [],
  events: [],
  sevFilter: "all",
  inspectedDeviceId: null,
};

const appShell = document.getElementById("appShell");
const sheetScrim = document.getElementById("sheetScrim");
const deviceSheet = document.getElementById("deviceSheet");
const publishSheet = document.getElementById("publishSheet");

/* --- Toasts non bloquants --- */
function showToast(msg, kind = "ok") {
  const stack = document.getElementById("toastStack");
  const el = document.createElement("div");
  el.className = `toast is-${kind}`;
  el.textContent = msg;
  stack.appendChild(el);
  setTimeout(() => {
    el.style.opacity = "0";
    el.style.transition = "opacity 220ms ease";
    setTimeout(() => el.remove(), 230);
  }, 3200);
}

/* --- Segmented Controls animés par ressort --- */
function setupSegmented(containerId, initialValue, onSelect) {
  const container = document.getElementById(containerId);
  const thumb = container.querySelector(".seg-thumb");
  const buttons = Array.from(container.querySelectorAll(".seg-btn"));
  const xSpring = new Spring(0, { damping: 1.0, response: 0.28 });
  const wSpring = new Spring(0, { damping: 1.0, response: 0.28 });

  xSpring.onUpdate((x) => { thumb.style.transform = `translate3d(${x}px, 0, 0)`; });
  wSpring.onUpdate((w) => { thumb.style.width = `${w}px`; });

  function moveThumb(btn, immediate = false) {
    const x = btn.offsetLeft - 3;
    const w = btn.offsetWidth;
    if (immediate) {
      xSpring.snap(x);
      wSpring.snap(w);
    } else {
      xSpring.animateTo(x);
      wSpring.animateTo(w);
    }
  }

  buttons.forEach((btn) => {
    btn.addEventListener("pointerdown", () => btn.classList.add("is-pressed"));
    btn.addEventListener("pointerup", () => btn.classList.remove("is-pressed"));
    btn.addEventListener("pointercancel", () => btn.classList.remove("is-pressed"));
    btn.addEventListener("click", () => {
      buttons.forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      moveThumb(btn);
      onSelect(btn);
    });
  });

  const activeBtn = buttons.find((b) => Object.values(b.dataset).includes(initialValue)) || buttons[0];
  buttons.forEach((b) => b.classList.toggle("active", b === activeBtn));
  requestAnimationFrame(() => moveThumb(activeBtn, true));
  window.addEventListener("resize", () => {
    const cur = container.querySelector(".seg-btn.active");
    if (cur) moveThumb(cur, true);
  });
}

/* --- Thème Clair / Sombre --- */
const savedTheme = localStorage.getItem("fleet_theme") ||
  (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
document.documentElement.setAttribute("data-theme", savedTheme);

setupSegmented("themeSegmented", savedTheme, (btn) => {
  const theme = btn.dataset.themeOpt;
  document.documentElement.setAttribute("data-theme", theme);
  localStorage.setItem("fleet_theme", theme);
});

setupSegmented("eventsSegmented", "all", (btn) => {
  state.sevFilter = btn.dataset.sev;
  renderEvents();
});

/* --- Popover Clé API --- */
const apiKeyBtn = document.getElementById("apiKeyBtn");
const apiKeyPopover = document.getElementById("apiKeyPopover");
apiKeyBtn.addEventListener("click", (e) => {
  e.stopPropagation();
  const isOpen = !apiKeyPopover.classList.contains("hidden");
  apiKeyPopover.classList.toggle("hidden", isOpen);
  apiKeyBtn.setAttribute("aria-expanded", String(!isOpen));
  if (!isOpen) apiKeyInput.focus();
});
document.addEventListener("click", (e) => {
  if (!apiKeyPopover.contains(e.target) && e.target !== apiKeyBtn) {
    apiKeyPopover.classList.add("hidden");
    apiKeyBtn.setAttribute("aria-expanded", "false");
  }
});

/* --- Contrôleur générique de feuille coulissante avec drag 1:1 + inertie --- */
function createSheetController(sheetEl) {
  const isMobile = () => window.innerWidth < 720;
  let open = false;
  const spring = new Spring(600, { damping: 1.0, response: 0.36 });

  function updateVisual(offsetPx) {
    const dim = isMobile() ? sheetEl.offsetHeight || 520 : sheetEl.offsetWidth || 460;
    const progress = Math.max(0, Math.min(1, 1 - offsetPx / dim));
    if (isMobile()) {
      sheetEl.style.transform = `translate3d(0, ${offsetPx}px, 0)`;
    } else {
      sheetEl.style.transform = `translate3d(${offsetPx}px, 0, 0)`;
    }
    sheetEl.style.opacity = String(Math.max(0, Math.min(1, progress * 1.15)));
    sheetScrim.style.opacity = String(progress);
    const scale = 1 - progress * 0.014;
    appShell.style.transform = `scale(${scale.toFixed(4)})`;
  }

  spring.onUpdate(updateVisual);

  function show() {
    open = true;
    const dim = isMobile() ? 560 : 500;
    sheetScrim.classList.remove("hidden");
    sheetEl.classList.remove("hidden");
    if (spring.value > dim || !spring._raf) {
      spring.snap(dim);
    }
    spring.animateTo(0, { damping: 1.0, response: 0.36 });
  }

  function dismiss(velocity = 0) {
    if (!open) return;
    open = false;
    const dim = isMobile() ? (sheetEl.offsetHeight || 560) + 40 : (sheetEl.offsetWidth || 480) + 40;
    spring.animateTo(dim, {
      velocity,
      damping: 1.0,
      response: 0.32,
      onRest: () => {
        if (!open) {
          sheetEl.classList.add("hidden");
          if (!isAnySheetOpen()) {
            sheetScrim.classList.add("hidden");
            appShell.style.transform = "";
          }
          if (sheetEl === deviceSheet) state.inspectedDeviceId = null;
        }
      },
    });
  }

  // Manipulation directe 1:1 au doigt / souris sur la poignée
  const handle = sheetEl.querySelector("[data-drag-handle]");
  let dragging = false;
  let startCoord = 0;
  let startOffset = 0;
  let history = [];

  handle.addEventListener("pointerdown", (e) => {
    if (e.target.closest("button")) return;
    dragging = true;
    spring.cancel();
    handle.setPointerCapture(e.pointerId);
    startCoord = isMobile() ? e.clientY : e.clientX;
    startOffset = spring.value;
    history = [{ p: startCoord, t: performance.now() }];
  });

  handle.addEventListener("pointermove", (e) => {
    if (!dragging) return;
    const cur = isMobile() ? e.clientY : e.clientX;
    const delta = cur - startCoord;
    const raw = startOffset + delta;
    const dim = isMobile() ? sheetEl.offsetHeight || 520 : sheetEl.offsetWidth || 460;
    const clamped = raw < 0 ? rubberband(raw, dim, 0.35) : raw;
    spring.value = clamped;
    updateVisual(clamped);

    const now = performance.now();
    history.push({ p: cur, t: now });
    if (history.length > 5) history.shift();
  });

  function endDrag() {
    if (!dragging) return;
    dragging = false;
    let vel = 0;
    if (history.length >= 2) {
      const first = history[0];
      const last = history[history.length - 1];
      const dt = (last.t - first.t) / 1000;
      if (dt > 0.005) vel = (last.p - first.p) / dt;
    }
    const dim = isMobile() ? sheetEl.offsetHeight || 520 : sheetEl.offsetWidth || 460;
    const projected = spring.value + projectMomentum(vel, 0.996);
    if (projected > dim * 0.34 || vel > 650) {
      dismiss(vel);
    } else {
      spring.animateTo(0, { velocity: vel, damping: 0.85, response: 0.34 });
    }
  }

  handle.addEventListener("pointerup", endDrag);
  handle.addEventListener("pointercancel", endDrag);

  return { show, dismiss, isOpen: () => open };
}

const deviceSheetCtrl = createSheetController(deviceSheet);
const publishSheetCtrl = createSheetController(publishSheet);

function isAnySheetOpen() {
  return deviceSheetCtrl.isOpen() || publishSheetCtrl.isOpen();
}

sheetScrim.addEventListener("click", () => {
  deviceSheetCtrl.dismiss();
  publishSheetCtrl.dismiss();
});

document.querySelectorAll("[data-close-sheet]").forEach((btn) => {
  btn.addEventListener("click", () => {
    if (btn.dataset.closeSheet === "device") deviceSheetCtrl.dismiss();
    if (btn.dataset.closeSheet === "publish") publishSheetCtrl.dismiss();
  });
});

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    deviceSheetCtrl.dismiss();
    publishSheetCtrl.dismiss();
  }
});

/* --- Helpers API & rendu --- */
function authHeaders() {
  return { "X-API-Key": apiKeyInput.value.trim() };
}

function esc(str) {
  const d = document.createElement("div");
  d.textContent = str ?? "";
  return d.innerHTML;
}

async function apiFetch(url, opts = {}) {
  const res = await fetch(url, opts);
  if (!res.ok) {
    let msg = res.statusText;
    try { msg = (await res.json()).detail || msg; } catch {}
    throw new Error(msg);
  }
  return res.json();
}

function rolloutTag(s) {
  const map = {
    canary_in_progress: ["tag-info", "Canary en cours"],
    canary_passed: ["tag-ok", "Canary validé"],
    rolling_out_all: ["tag-info", "Déploiement 100 %"],
    completed: ["tag-ok", "Terminé"],
    halted_rollback: ["tag-crit", "Arrêt auto (Rollback)"],
    aborted: ["tag-warn", "Interrompu"],
  };
  const [cls, label] = map[s] || ["tag-muted", s];
  return `<span class="pill-tag ${cls}">${label}</span>`;
}

/* --- Slider Canary % --- */
const canaryRange = document.getElementById("canaryRange");
const canaryLabel = document.getElementById("canaryLabel");
function updateCanaryReadout() {
  const pct = Number(canaryRange.value);
  const onlineCount = state.devices.filter((d) => d.status === "online").length;
  const targetCount = onlineCount ? Math.min(onlineCount, Math.max(1, Math.ceil((onlineCount * pct) / 100))) : 1;
  canaryLabel.textContent = `${pct} % (${targetCount} objet${targetCount > 1 ? "s" : ""})`;
}
canaryRange.addEventListener("input", updateCanaryReadout);

/* --- Publication de firmware (.bin + auto-détection manifest JSON) --- */
const fwFilesPicker = document.getElementById("fwFilesPicker");
const dropZone = document.getElementById("dropZone");
let selectedBinFile = null;

function openPublishSheet() {
  deviceSheetCtrl.dismiss();
  document.getElementById("uploadMsg").textContent = "";
  publishSheetCtrl.show();
}
document.getElementById("openPublishBtn").addEventListener("click", openPublishSheet);
document.getElementById("openPublishInlineBtn").addEventListener("click", openPublishSheet);
document.getElementById("pickFilesBtn").addEventListener("click", () => fwFilesPicker.click());

async function handlePickedFiles(files) {
  for (const f of files) {
    if (f.name.endsWith(".bin")) {
      selectedBinFile = f;
      const chip = document.getElementById("selectedFileChip");
      chip.textContent = `${f.name} (${Math.round(f.size / 1024)} Ko)`;
      chip.classList.remove("hidden");
    } else if (f.name.endsWith(".json")) {
      try {
        const m = JSON.parse(await f.text());
        if (m.version) document.getElementById("fwVersion").value = m.version;
        if (m.signature) document.getElementById("fwSignature").value = m.signature;
        showToast(`Manifest ${f.name} importé.`, "ok");
      } catch {
        showToast("Manifest JSON invalide.", "err");
      }
    }
  }
}

fwFilesPicker.addEventListener("change", (e) => handlePickedFiles(Array.from(e.target.files || [])));
dropZone.addEventListener("dragover", (e) => { e.preventDefault(); dropZone.classList.add("is-dragover"); });
dropZone.addEventListener("dragleave", () => dropZone.classList.remove("is-dragover"));
dropZone.addEventListener("drop", (e) => {
  e.preventDefault();
  dropZone.classList.remove("is-dragover");
  handlePickedFiles(Array.from(e.dataTransfer.files || []));
});

document.getElementById("uploadForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const msgEl = document.getElementById("uploadMsg");
  if (!selectedBinFile) {
    msgEl.className = "inline-feedback is-err";
    msgEl.textContent = "Sélectionnez un fichier .bin avant de publier.";
    return;
  }
  msgEl.className = "inline-feedback";
  msgEl.textContent = "Vérification de la signature RSA-3072…";

  const fd = new FormData();
  fd.append("version", document.getElementById("fwVersion").value.trim());
  fd.append("notes", document.getElementById("fwNotes").value.trim());
  fd.append("signature", document.getElementById("fwSignature").value.trim());
  fd.append("file", selectedBinFile);

  try {
    const res = await apiFetch("/api/firmwares", { method: "POST", headers: authHeaders(), body: fd });
    showToast(`Firmware v${res.version} vérifié et publié.`, "ok");
    selectedBinFile = null;
    document.getElementById("selectedFileChip").classList.add("hidden");
    e.target.reset();
    publishSheetCtrl.dismiss();
    refreshAll();
  } catch (err) {
    msgEl.className = "inline-feedback is-err";
    msgEl.textContent = err.message;
  }
});

/* --- Actions Rollout & Appareils --- */
document.getElementById("rolloutForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const version = document.getElementById("rolloutVersion").value;
  const canary_percent = Number(canaryRange.value || 10);
  if (!version) return;
  try {
    await apiFetch("/api/rollouts", {
      method: "POST",
      headers: { "Content-Type": "application/json", ...authHeaders() },
      body: JSON.stringify({ version, canary_percent, auto_promote: false }),
    });
    showToast(`Déploiement Canary v${version} (${canary_percent} %) lancé.`, "ok");
    refreshAll();
  } catch (err) {
    showToast(err.message, "err");
  }
});

window.promoteRollout = async (id) => {
  try {
    await apiFetch(`/api/rollouts/${id}/promote`, { method: "POST", headers: authHeaders() });
    showToast("Promotion vers 100 % de la flotte lancée.", "ok");
    refreshAll();
  } catch (err) {
    showToast(err.message, "err");
  }
};

window.abortRollout = async (id) => {
  try {
    await apiFetch(`/api/rollouts/${id}/abort`, { method: "POST", headers: authHeaders() });
    showToast("Déploiement interrompu.", "warn");
    refreshAll();
  } catch (err) {
    showToast(err.message, "err");
  }
};

window.toggleCanary = async (deviceId, currentVal, ev) => {
  if (ev) ev.stopPropagation();
  try {
    await apiFetch(`/api/devices/${encodeURIComponent(deviceId)}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json", ...authHeaders() },
      body: JSON.stringify({ is_canary: !currentVal }),
    });
    showToast(`${deviceId} → ${!currentVal ? "Canary 10 %" : "Production"}`, "ok");
    refreshAll();
  } catch (err) {
    showToast(err.message, "err");
  }
};

function cmpSemver(a, b) {
  const pa = String(a || "0.0.0").split(".").map((n) => parseInt(n, 10) || 0);
  const pb = String(b || "0.0.0").split(".").map((n) => parseInt(n, 10) || 0);
  for (let i = 0; i < 3; i++) {
    if (pa[i] !== pb[i]) return pa[i] - pb[i];
  }
  return 0;
}

window.triggerAttackTest = async (deviceId, attackType) => {
  if (!state.firmwares.length) {
    showToast("Publiez d'abord un firmware de référence pour lancer un test.", "warn");
    return;
  }
  const targetFw = attackType === "downgrade"
    ? [...state.firmwares].sort((a, b) => cmpSemver(a.version, b.version))[0]
    : state.firmwares[0];
  try {
    await apiFetch("/api/attacks/dispatch", {
      method: "POST",
      headers: { "Content-Type": "application/json", ...authHeaders() },
      body: JSON.stringify({
        device_id: deviceId,
        attack_type: attackType,
        version: attackType === "downgrade" ? targetFw.version : "9.9.9",
        base_version: targetFw.version,
        truncate_pct: 45,
      }),
    });
    showToast(`Test '${attackType}' envoyé à ${deviceId}.`, "warn");
    setTimeout(refreshAll, 500);
  } catch (err) {
    showToast(err.message, "err");
  }
};

window.copyText = async (txt) => {
  try {
    await navigator.clipboard.writeText(txt);
    showToast("Empreinte SHA-256 copiée.", "ok");
  } catch {
    showToast("Copie non disponible sur ce contexte.", "warn");
  }
};

/* --- Inspecteur Matériel (Feuille) --- */
function openDeviceInspector(deviceId) {
  state.inspectedDeviceId = deviceId;
  publishSheetCtrl.dismiss();
  renderDeviceInspector();
  deviceSheetCtrl.show();
}
window.openDeviceInspector = openDeviceInspector;

const IRL_LED_LABEL = {
  healthy: ["tag-ok", "LED Vert · Sain"],
  booting: ["tag-info", "LED Bleu · Démarrage"],
  ota_progress: ["tag-info", "LEDs Bleu+Vert · OTA"],
  security_alert: ["tag-crit", "LED Rouge · Rejet sécu"],
  rollback: ["tag-crit", "LEDs Rouge+Bleu · Rollback"],
  off: ["tag-muted", "LEDs Éteintes"],
};
function ledTagHtml(d) {
  const key = IRL_LED_LABEL[d.led_state] ? d.led_state : (d.status === "online" ? "healthy" : "off");
  const [cls, txt] = IRL_LED_LABEL[key];
  return `<span class="pill-tag ${cls}">${txt}</span>`;
}

function renderDeviceInspector() {
  if (!state.inspectedDeviceId) return;
  const d = state.devices.find((x) => x.device_id === state.inspectedDeviceId);
  if (!d) return;

  document.getElementById("sheetDeviceTitle").textContent = d.device_id;
  const slotA = d.partition === "ota_0";
  const slotB = d.partition === "ota_1";

  document.getElementById("deviceSheetBody").innerHTML = `
    <div class="inspector-section">
      <div class="rollout-head-row">
        <span class="pill-tag ${d.status === "online" ? "tag-ok" : "tag-muted"}">${d.status === "online" ? "En ligne" : "Hors ligne"}</span>
        ${ledTagHtml(d)}
        <button type="button" class="btn btn-subtle pressable" onclick="toggleCanary('${esc(d.device_id)}', ${!!d.is_canary})">
          Rôle : ${d.is_canary ? "Canary 10 %" : "Production"}
        </button>
      </div>
      <div class="metrics-grid">
        <div class="metric-tile"><span class="micro-label">Version active</span><strong class="metric-val">v${esc(d.version)}</strong></div>
        <div class="metric-tile"><span class="micro-label">État OTA</span><strong class="metric-val">${esc(d.ota_state)}</strong></div>
        <div class="metric-tile"><span class="micro-label">Température SoC</span><strong class="metric-val">${d.temp_c.toFixed(1)} °C</strong></div>
        <div class="metric-tile"><span class="micro-label">Signal Wi-Fi</span><strong class="metric-val">${d.rssi_dbm} dBm</strong></div>
        <div class="metric-tile"><span class="micro-label">Heap libre</span><strong class="metric-val">${Math.round(d.free_heap / 1024)} Ko</strong></div>
        <div class="metric-tile"><span class="micro-label">Boots / Rollbacks</span><strong class="metric-val">${d.boot_count} / ${d.rollback_count}</strong></div>
      </div>
    </div>

    <div class="inspector-section">
      <span class="micro-label">Partitions Flash A/B (8 Mo QIO)</span>
      <div class="slots-visual">
        <div class="slot-box ${slotA ? "is-running" : ""}">
          <span class="micro-label">Slot A · ota_0</span>
          <strong>${slotA ? `v${esc(d.version)} (Actif)` : "Standby"}</strong>
        </div>
        <div class="slot-box ${slotB ? "is-running" : ""}">
          <span class="micro-label">Slot B · ota_1</span>
          <strong>${slotB ? `v${esc(d.version)} (Actif)` : "Standby"}</strong>
        </div>
      </div>
      <div style="display:flex;gap:0.4rem;flex-wrap:wrap;">
        <span class="pill-tag ${d.secure_boot ? "tag-ok" : "tag-warn"}">${d.secure_boot ? "Secure Boot v2 actif" : "Boot Dev"}</span>
        <span class="pill-tag ${d.flash_enc ? "tag-ok" : "tag-warn"}">${d.flash_enc ? "Flash Encryption AES-XTS" : "Flash en clair"}</span>
      </div>
    </div>

    <div class="inspector-section">
      <span class="micro-label">Tests Zero-Trust &amp; Robustesse</span>
      <p class="hint-text">Simuler une attaque ou coupure ciblée sur cet ESP32-S3 :</p>
      <div class="attack-grid">
        <button type="button" class="btn btn-subtle pressable" onclick="triggerAttackTest('${esc(d.device_id)}', 'unsigned')">Non signé</button>
        <button type="button" class="btn btn-subtle pressable" onclick="triggerAttackTest('${esc(d.device_id)}', 'tampered')">Altéré (1 octet)</button>
        <button type="button" class="btn btn-subtle pressable" onclick="triggerAttackTest('${esc(d.device_id)}', 'network_cut')">Coupure 45 %</button>
        <button type="button" class="btn btn-subtle pressable" onclick="triggerAttackTest('${esc(d.device_id)}', 'downgrade')">Downgrade</button>
      </div>
    </div>
  `;
}

/* --- Rendus principaux --- */
let lastHudEventId = null;
function renderEvents() {
  const filtered = state.sevFilter === "all"
    ? state.events
    : state.events.filter((ev) => ev.severity === state.sevFilter);

  document.getElementById("eventsFeed").innerHTML = filtered.slice(0, 40).map((ev) => `
    <div class="event-row">
      <span class="ev-dot sev-${esc(ev.severity)}"></span>
      <div class="ev-content">
        <div class="ev-head">
          <span><span class="ev-type">${esc(ev.event_type)}</span> · <code>${esc(ev.device_id)}</code></span>
          <span>${esc(ev.created_at.slice(11, 19))}</span>
        </div>
        <div class="ev-detail">${esc(ev.detail)}</div>
      </div>
    </div>
  `).join("") || `<p class="empty-state">Aucun événement pour ce filtre.</p>`;

  const hud = document.getElementById("twin3dLogs");
  if (!hud) return;
  const topEvents = state.events.slice(0, 4);
  if (lastHudEventId === null) lastHudEventId = topEvents[0]?.id ?? 0;
  hud.innerHTML = topEvents.map((ev) => {
    const isNew = ev.id > lastHudEventId ? " is-new" : "";
    return `
      <div class="twin-log-row${isNew}">
        <span class="ev-dot sev-${esc(ev.severity)}"></span>
        <span class="twin-log-time">${esc(ev.created_at.slice(11, 19))}</span>
        <span class="twin-log-type">${esc(ev.event_type)}</span>
        <code class="twin-log-dev">${esc(ev.device_id)}</code>
        <span class="twin-log-detail">${esc(ev.detail)}</span>
      </div>`;
  }).join("") || `<div class="twin-log-empty">En attente d'événements…</div>`;
  if (topEvents[0]) lastHudEventId = Math.max(lastHudEventId, topEvents[0].id);
}

function renderAll(health) {
  const pill = document.getElementById("healthPill");
  pill.className = `status-pill ${health.mqtt_connected ? "is-ok" : "is-warn"}`;
  document.getElementById("healthText").textContent = health.mqtt_connected ? "MQTT TLS Connecté" : "MQTT déconnecté";

  const online = state.devices.filter((d) => d.status === "online").length;
  const total = state.devices.length;
  document.getElementById("kpiOnline").textContent = `${online} / ${total}`;
  document.getElementById("kpiOnlineBar").style.width = total ? `${Math.round((online / total) * 100)}%` : "0%";
  const onlineSub = document.getElementById("kpiOnlineSub");
  onlineSub.className = `pill-tag ${online === total && total > 0 ? "tag-ok" : "tag-warn"}`;
  onlineSub.textContent = total === 0 ? "Aucun" : (online === total ? "100 % sain" : "Partiel");

  const verCounts = {};
  state.devices.forEach((d) => { verCounts[d.version] = (verCounts[d.version] || 0) + 1; });
  const topVer = Object.entries(verCounts).sort((a, b) => b[1] - a[1])[0];
  document.getElementById("kpiVersion").textContent = topVer ? `v${topVer[0]}` : "—";
  document.getElementById("kpiVersionSub").textContent = topVer ? `${topVer[1]} / ${total} objets` : "En attente";

  const blocked = state.events.filter((e) => e.severity === "critical").length;
  document.getElementById("kpiBlocked").textContent = String(blocked);
  const blockedTag = document.getElementById("kpiBlockedTag");
  blockedTag.className = `pill-tag ${blocked > 0 ? "tag-warn" : "tag-ok"}`;
  blockedTag.textContent = blocked > 0 ? `${blocked} bloqué${blocked > 1 ? "s" : ""}` : "Nominal";

  // Appareils
  document.getElementById("devicesList").innerHTML = state.devices.map((d) => {
    const ledCls = d.led_state ? `led-${d.led_state}` : (d.status === "online" ? "led-healthy" : "led-off");
    return `
    <div class="device-row" role="listitem" tabindex="0" data-device-id="${esc(d.device_id)}">
      <div class="dev-identity">
        <span class="dev-dot ${esc(ledCls)}"></span>
        <div>
          <div class="dev-name">${esc(d.device_id)}</div>
          <div class="dev-sub">${d.secure_boot ? "Secure Boot v2" : "Dev"} · ${d.flash_enc ? "AES-XTS" : "Clair"}</div>
        </div>
      </div>

      <div>
        <button type="button" class="pill-tag ${d.is_canary ? "tag-info" : "tag-muted"} pressable"
                onclick="toggleCanary('${esc(d.device_id)}', ${!!d.is_canary}, event)">
          ${d.is_canary ? "Canary 10 %" : "Production"}
        </button>
      </div>

      <div class="slot-pills">
        <span class="slot-pill ${d.partition === "ota_0" ? "is-active" : ""}">A</span>
        <span class="slot-pill ${d.partition === "ota_1" ? "is-active" : ""}">B</span>
        <span class="slot-pill is-active">v${esc(d.version)}</span>
      </div>

      <div class="health-cell">${d.temp_c.toFixed(1)} °C · ${d.rssi_dbm} dBm · ${Math.round(d.free_heap / 1024)} Ko</div>

      <div>
        <span class="pill-tag ${d.rollback_count > 0 ? "tag-warn" : (d.ota_state === "VALID" ? "tag-ok" : "tag-info")}">
          ${d.rollback_count > 0 ? `RB ×${d.rollback_count}` : esc(d.ota_state)}
        </span>
      </div>

      <span class="chevron" aria-hidden="true">›</span>
    </div>
  `;
  }).join("") || `<p class="empty-state">En attente de télémétrie MQTT TLS…</p>`;

  document.querySelectorAll(".device-row").forEach((row) => {
    row.addEventListener("click", () => openDeviceInspector(row.dataset.deviceId));
    row.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        openDeviceInspector(row.dataset.deviceId);
      }
    });
  });

  // Catalogue versions
  const sel = document.getElementById("rolloutVersion");
  const prevSel = sel.value;
  sel.innerHTML = `<option value="">Sélectionner un firmware signé…</option>` +
    state.firmwares.map((f) => `<option value="${esc(f.version)}">v${esc(f.version)} (${Math.round(f.size / 1024)} Ko)</option>`).join("");
  if (prevSel) sel.value = prevSel;

  document.getElementById("firmwaresList").innerHTML = state.firmwares.map((f) => `
    <div class="release-row">
      <div>
        <div class="release-ver">v${esc(f.version)} <span class="pill-tag tag-ok">RSA-3072</span></div>
        <div class="release-meta">${Math.round(f.size / 1024)} Ko · ${esc(f.notes || "Build vérifié")}</div>
      </div>
      <button type="button" class="sha-btn pressable" onclick="copyText('${esc(f.sha256)}')" title="Copier SHA-256">
        ${esc(f.sha256.slice(0, 12))}…
      </button>
    </div>
  `).join("") || `<p class="empty-state">Aucun firmware publié.</p>`;

  // Rollout actif & indicateur pipeline
  const latest = state.rollouts[0];
  const banner = document.getElementById("haltBanner");
  const steps = document.querySelectorAll("#pipelineSteps .step-chip");
  steps.forEach((s) => { s.className = "step-chip"; });

  if (latest) {
    document.getElementById("kpiRollout").textContent = `v${latest.version}`;
    document.getElementById("kpiRolloutSub").textContent = `État : ${latest.state}`;
    banner.classList.toggle("hidden", latest.state !== "halted_rollback");

    if (latest.state === "canary_in_progress") {
      steps[0].classList.add("is-active");
      steps[1].classList.add("is-active");
    } else if (latest.state === "canary_passed") {
      steps[0].classList.add("is-done");
      steps[1].classList.add("is-done");
      steps[2].classList.add("is-active");
    } else if (latest.state === "rolling_out_all") {
      steps[0].classList.add("is-done");
      steps[1].classList.add("is-done");
      steps[2].classList.add("is-active");
    } else if (latest.state === "completed") {
      steps.forEach((s) => s.classList.add("is-done"));
    } else if (latest.state === "halted_rollback") {
      steps[0].classList.add("is-done");
      steps[1].classList.add("is-halted");
    }

    const canPromote = latest.state === "canary_passed";
    const canAbort = ["canary_in_progress", "canary_passed", "rolling_out_all"].includes(latest.state);
    const chips = latest.targets.map((t) => {
      const cls = t.status === "validated" ? "tag-ok" : ((t.status === "rolled_back" || t.status === "rejected") ? "tag-crit" : "tag-info");
      return `<span class="pill-tag ${cls}">${esc(t.device_id)} · ${esc(t.wave)} (${esc(t.status)})</span>`;
    }).join("");

    document.getElementById("activeRolloutBox").innerHTML = `
      <div class="rollout-head-row">
        <span><strong>Déploiement #${latest.id}</strong> — <code>v${esc(latest.version)}</code> (${latest.canary_percent} % Canary)</span>
        ${rolloutTag(latest.state)}
      </div>
      <div class="wave-grid">${chips}</div>
      <div class="rollout-actions">
        <button type="button" class="btn btn-ok pressable" ${canPromote ? "" : "disabled"} onclick="promoteRollout(${latest.id})">Promouvoir à 100 %</button>
        <button type="button" class="btn btn-danger pressable" ${canAbort ? "" : "disabled"} onclick="abortRollout(${latest.id})">Arrêter</button>
      </div>
    `;
  } else {
    document.getElementById("kpiRollout").textContent = "Inactif";
    document.getElementById("kpiRolloutSub").textContent = "Vague Canary 10 % → Validation → 100 %";
    banner.classList.add("hidden");
  }

  updateCanaryReadout();
  renderEvents();
  if (deviceSheetCtrl.isOpen()) renderDeviceInspector();
  window.__latestFleetDevices = state.devices;
  window.dispatchEvent(new CustomEvent("fleet:update", { detail: state.devices }));
}

let refreshInFlight = false;
async function refreshAll() {
  if (refreshInFlight) return;
  refreshInFlight = true;
  try {
    const [health, devices, firmwares, rollouts, events] = await Promise.all([
      apiFetch("/api/health"),
      apiFetch("/api/devices"),
      apiFetch("/api/firmwares"),
      apiFetch("/api/rollouts"),
      apiFetch("/api/events?limit=80"),
    ]);
    state.devices = devices;
    state.firmwares = firmwares;
    state.rollouts = rollouts;
    state.events = events;
    renderAll(health);
  } catch (err) {
    console.error(err);
  } finally {
    refreshInFlight = false;
  }
}

refreshAll();
setInterval(() => {
  if (!document.hidden) refreshAll();
}, 900);
