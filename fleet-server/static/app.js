const apiKeyInput = document.getElementById("apiKeyInput");
apiKeyInput.value = localStorage.getItem("fleet_api_key") || "isims-ota-admin-key-2026";
apiKeyInput.addEventListener("change", () => localStorage.setItem("fleet_api_key", apiKeyInput.value.trim()));

let sevFilter = "all";
document.querySelectorAll(".pill").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".pill").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    sevFilter = btn.dataset.sev;
    refreshAll();
  });
});

function authHeaders() {
  return { "X-API-Key": apiKeyInput.value.trim() };
}

function esc(str) {
  const d = document.createElement("div");
  d.textContent = str ?? "";
  return d.innerHTML;
}

function statusBadge(status) {
  if (status === "online") return `<span class="badge badge-ok">En ligne</span>`;
  return `<span class="badge badge-muted">Hors ligne</span>`;
}

function rolloutBadge(state) {
  const map = {
    canary_in_progress: ["badge-info", "Canary en cours"],
    canary_passed: ["badge-ok", "Canary validé"],
    rolling_out_all: ["badge-info", "Déploiement 100%"],
    completed: ["badge-ok", "Terminé"],
    halted_rollback: ["badge-crit", "ARRÊT AUTO (Rollback)"],
    aborted: ["badge-warn", "Interrompu"],
  };
  const [cls, label] = map[state] || ["badge-muted", state];
  return `<span class="badge ${cls}">${label}</span>`;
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

async function toggleCanary(deviceId, currentVal) {
  try {
    await apiFetch(`/api/devices/${encodeURIComponent(deviceId)}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json", ...authHeaders() },
      body: JSON.stringify({ is_canary: !currentVal }),
    });
    refreshAll();
  } catch (err) {
    alert("Erreur modification Canary : " + err.message);
  }
}

async function promoteRollout(id) {
  try {
    await apiFetch(`/api/rollouts/${id}/promote`, { method: "POST", headers: authHeaders() });
    refreshAll();
  } catch (err) {
    alert("Promotion refusée : " + err.message);
  }
}

async function abortRollout(id) {
  try {
    await apiFetch(`/api/rollouts/${id}/abort`, { method: "POST", headers: authHeaders() });
    refreshAll();
  } catch (err) {
    alert("Erreur arrêt : " + err.message);
  }
}

document.getElementById("rolloutForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const version = document.getElementById("rolloutVersion").value;
  const canary_percent = Number(document.getElementById("canaryPct").value || 10);
  if (!version) return;
  try {
    await apiFetch("/api/rollouts", {
      method: "POST",
      headers: { "Content-Type": "application/json", ...authHeaders() },
      body: JSON.stringify({ version, canary_percent, auto_promote: false }),
    });
    refreshAll();
  } catch (err) {
    alert("Erreur lancement Canary : " + err.message);
  }
});

document.getElementById("uploadForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const msgEl = document.getElementById("uploadMsg");
  msgEl.textContent = "Vérification RSA-3072...";
  const fd = new FormData();
  fd.append("version", document.getElementById("fwVersion").value.trim());
  fd.append("notes", document.getElementById("fwNotes").value.trim());
  fd.append("signature", document.getElementById("fwSignature").value.trim());
  fd.append("file", document.getElementById("fwFile").files[0]);
  try {
    const res = await apiFetch("/api/firmwares", { method: "POST", headers: authHeaders(), body: fd });
    msgEl.style.color = "#34d399";
    msgEl.textContent = `Firmware v${res.version} vérifié et publié.`;
    e.target.reset();
    refreshAll();
  } catch (err) {
    msgEl.style.color = "#f87171";
    msgEl.textContent = `Rejeté : ${err.message}`;
  }
});

async function refreshAll() {
  try {
    const [health, devices, firmwares, rollouts, events] = await Promise.all([
      apiFetch("/api/health"),
      apiFetch("/api/devices"),
      apiFetch("/api/firmwares"),
      apiFetch("/api/rollouts"),
      apiFetch("/api/events?limit=80"),
    ]);

    const hb = document.getElementById("healthBadge");
    hb.className = health.mqtt_connected ? "badge badge-ok" : "badge badge-warn";
    hb.textContent = health.mqtt_connected ? "Serveur & MQTT TLS OK" : "MQTT déconnecté";

    const online = devices.filter((d) => d.status === "online");
    document.getElementById("kpiOnline").textContent = `${online.length} / ${devices.length}`;

    const verCounts = {};
    devices.forEach((d) => { verCounts[d.version] = (verCounts[d.version] || 0) + 1; });
    const topVer = Object.entries(verCounts).sort((a, b) => b[1] - a[1])[0];
    document.getElementById("kpiVersion").textContent = topVer ? `v${topVer[0]}` : "—";

    const blockedCount = events.filter((ev) => ev.severity === "critical").length;
    document.getElementById("kpiBlocked").textContent = String(blockedCount);

    // Table appareils
    document.getElementById("devicesBody").innerHTML = devices.map((d) => `
      <tr>
        <td><code>${esc(d.device_id)}</code></td>
        <td>
          <button class="pill ${d.is_canary ? "active" : ""}" onclick="toggleCanary('${esc(d.device_id)}', ${!!d.is_canary})">
            ${d.is_canary ? "Canary 10%" : "Production"}
          </button>
        </td>
        <td><code>v${esc(d.version)}</code></td>
        <td><code>${esc(d.partition)}</code></td>
        <td><span class="badge ${d.ota_state === "VALID" ? "badge-ok" : "badge-warn"}">${esc(d.ota_state)}</span></td>
        <td>${d.temp_c.toFixed(1)}°C • ${d.rssi_dbm} dBm • ${Math.round(d.free_heap / 1024)} Ko</td>
        <td>${d.boot_count} / <strong style="color:${d.rollback_count > 0 ? "#f87171" : "inherit"}">${d.rollback_count}</strong></td>
        <td>${d.secure_boot ? "SBv2" : "Dev"} / ${d.flash_enc ? "Enc" : "Plain"}</td>
        <td>${statusBadge(d.status)}</td>
      </tr>
    `).join("") || `<tr><td colspan="9" class="muted">En attente de télémétrie MQTT...</td></tr>`;

    // Firmwares & select
    const sel = document.getElementById("rolloutVersion");
    const prevSel = sel.value;
    sel.innerHTML = `<option value="">Choisir un firmware signé...</option>` +
      firmwares.map((f) => `<option value="${esc(f.version)}">v${esc(f.version)} (${Math.round(f.size / 1024)} Ko)</option>`).join("");
    if (prevSel) sel.value = prevSel;

    document.getElementById("firmwaresBody").innerHTML = firmwares.map((f) => `
      <tr>
        <td><code>v${esc(f.version)}</code></td>
        <td>${Math.round(f.size / 1024)} Ko</td>
        <td><code>${esc(f.sha256.slice(0, 16))}…</code></td>
        <td class="muted">${esc(f.uploaded_at.slice(0, 19).replace("T", " "))}</td>
      </tr>
    `).join("") || `<tr><td colspan="4" class="muted">Aucun firmware publié.</td></tr>`;

    // Déploiement actif
    const latest = rollouts[0];
    const banner = document.getElementById("haltBanner");
    if (latest) {
      document.getElementById("kpiRollout").textContent = `v${latest.version} (${latest.state})`;
      banner.classList.toggle("hidden", latest.state !== "halted_rollback");
      const canPromote = latest.state === "canary_passed";
      const canAbort = ["canary_in_progress", "canary_passed", "rolling_out_all"].includes(latest.state);
      const targetsHtml = latest.targets.map((t) => {
        const cls = t.status === "validated" ? "badge-ok" : (t.status === "rolled_back" || t.status === "rejected" ? "badge-crit" : "badge-info");
        return `<span class="badge ${cls}">${esc(t.device_id)} (${esc(t.wave)}: ${esc(t.status)})</span>`;
      }).join("");
      document.getElementById("activeRolloutBox").innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <span><strong>Rollout #${latest.id}</strong> — <code>v${esc(latest.version)}</code> (${latest.canary_percent}% Canary)</span>
          ${rolloutBadge(latest.state)}
        </div>
        <div class="wave-list">${targetsHtml}</div>
        <div class="rollout-actions">
          <button class="btn btn-ok" ${canPromote ? "" : "disabled"} onclick="promoteRollout(${latest.id})">Promouvoir à 100%</button>
          <button class="btn btn-danger" ${canAbort ? "" : "disabled"} onclick="abortRollout(${latest.id})">Arrêter</button>
        </div>
      `;
    } else {
      document.getElementById("kpiRollout").textContent = "Inactif";
      banner.classList.add("hidden");
    }

    // Événements
    const filtered = sevFilter === "all" ? events : events.filter((ev) => ev.severity === sevFilter);
    document.getElementById("eventsFeed").innerHTML = filtered.slice(0, 40).map((ev) => `
      <div class="event-item sev-${esc(ev.severity)}">
        <div class="event-meta">
          <span><strong>${esc(ev.event_type)}</strong> • <code>${esc(ev.device_id)}</code></span>
          <span>${esc(ev.created_at.slice(11, 19))} UTC</span>
        </div>
        <div>${esc(ev.detail)}</div>
      </div>
    `).join("") || `<p class="muted">Aucun événement.</p>`;
  } catch (err) {
    console.error(err);
  }
}

refreshAll();
setInterval(refreshAll, 2000);
