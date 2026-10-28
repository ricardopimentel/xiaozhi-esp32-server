// ============================================================================
// XIAOZHI COMPANION APP - CORE & TELEMETRIA EM TEMPO REAL
// ============================================================================

window.APP_STATE = {
  snapshot: null,
  activeGames: {},
  currentTab: "pet",
  ws: null,
  pomoInterval: null,
  lastPetSentAt: 0,
};

const ACCESSORY_EMOJI_MAP = {
  0: "",
  1: "🕶️",
  2: "🎩",
  3: "👑",
  4: "👨‍🍳",
  5: "👓",
  6: "🎧",
  7: "🎀",
};

function haptic(pattern = 25) {
  try {
    if (navigator.vibrate) navigator.vibrate(pattern);
  } catch (_) {}
}

function showToast(msg, isAchievement = false) {
  const wrap = document.getElementById("toast-container");
  if (!wrap) return;
  const el = document.createElement("div");
  el.className = "toast" + (isAchievement ? " achievement" : "");
  el.innerHTML = msg;
  wrap.appendChild(el);
  setTimeout(() => {
    el.style.opacity = "0";
    el.style.transition = "opacity 0.3s";
    setTimeout(() => el.remove(), 320);
  }, isAchievement ? 4200 : 2600);
}

function notifyUnlocked(list) {
  if (!Array.isArray(list) || !list.length) return;
  haptic([40, 60, 80]);
  list.forEach((ach) => {
    showToast(
      `🏆 <strong>Figurinha Desbloqueada:</strong> ${ach.emoji} ${ach.title} (+${ach.reward} 🪙)`,
      true
    );
  });
  spawnParticles("🏆", 6);
}

function spawnParticles(emoji = "💖", count = 5) {
  const layer = document.getElementById("fx-layer");
  if (!layer) return;
  for (let i = 0; i < count; i++) {
    const p = document.createElement("span");
    p.className = "float-particle";
    p.textContent = emoji;
    p.style.left = `${18 + Math.random() * 64}%`;
    p.style.bottom = `${14 + Math.random() * 30}%`;
    p.style.animationDelay = `${i * 0.08}s`;
    layer.appendChild(p);
    setTimeout(() => p.remove(), 1250);
  }
}

async function apiPost(path, body = {}) {
  try {
    const res = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await res.json();
    if (!data.success && data.error) {
      showToast(`⚠️ ${data.error}`);
    }
    if (data.unlocked) notifyUnlocked(data.unlocked);
    if (data.speech) updateSpeechTexts(data.speech);
    if (data.data) renderSnapshot(data.data);
    return data;
  } catch (err) {
    showToast("⚠️ Erro de conexão com o servidor.");
    return { success: false };
  }
}

function switchTab(tabId) {
  haptic(15);
  window.APP_STATE.currentTab = tabId;
  document.querySelectorAll(".tab-section").forEach((s) => s.classList.remove("active"));
  const target = document.getElementById(`tab-${tabId}`);
  if (target) target.classList.add("active");

  document.querySelectorAll(".nav-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.tab === tabId);
  });
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function updateSpeechTexts(text) {
  if (!text) return;
  const s1 = document.getElementById("robot-speech-text");
  const s2 = document.getElementById("arena-speech");
  if (s1) s1.textContent = text;
  if (s2) s2.textContent = text;
}

function renderSnapshot(snap) {
  if (!snap) return;
  window.APP_STATE.snapshot = snap;
  const prof = snap.profile || {};
  const rob = snap.robot || {};
  const rout = snap.routine || {};
  const cats = snap.catalogs || {};

  // Header
  document.getElementById("pet-name-display").textContent = prof.pet_name || "Luquinhas";
  document.getElementById("botcoins-val").textContent = prof.botcoins ?? 0;

  const dot = document.getElementById("conn-dot");
  const sub = document.getElementById("robot-status-sub");
  const persShort = String(rob.personality || "Sarcástica").split(",")[0];
  if (rob.connected) {
    dot.classList.add("online");
    sub.textContent = `Online na Mesa • ${persShort}`;
  } else {
    dot.classList.remove("online");
    sub.textContent = `Modo Virtual • ${persShort}`;
  }

  // Fala recente
  if (snap.last_speech && snap.last_speech.text) {
    updateSpeechTexts(snap.last_speech.text);
  }

  // Rosto OLED
  const bezel = document.getElementById("oled-bezel");
  bezel.className = "oled-bezel";
  if (rob.is_sick) bezel.classList.add("emo-sick");
  else if (rob.emotion_code === "loving") bezel.classList.add("emo-loving");
  else if (rob.emotion_code === "embarrassed") bezel.classList.add("emo-embarrassed");
  else if (rob.emotion_code === "cold") bezel.classList.add("emo-cold");
  else if (rob.emotion_code === "happy") bezel.classList.add("emo-happy");

  const pomo = prof.pomodoro || {};
  const accId = pomo.active && !prof.equipped_accessory ? 5 : (prof.equipped_accessory || 0);
  const accEl = document.getElementById("oled-accessory");
  if (accEl) {
    accEl.textContent = ACCESSORY_EMOJI_MAP[accId] || "";
    accEl.className = "oled-accessory" + (accId === 7 ? " acc-bowtie" : "");
  }

  // Sensores
  document.getElementById("sens-temp").textContent = `${Number(rob.temperature_celsius ?? 26).toFixed(1)}°C`;
  document.getElementById("sens-hum").textContent = `${Math.round(rob.humidity_percent ?? 50)}%`;
  document.getElementById("sens-light").textContent = `${Math.round(rob.light_percent ?? 80)}%`;
  document.getElementById("sens-age").textContent = `${rob.age_days ?? 1}d`;

  // Barras Tamagotchi
  const hunger = Math.max(0, Math.min(100, Math.round(rob.hunger ?? 80)));
  const fun = Math.max(0, Math.min(100, Math.round(rob.playfulness ?? 75)));
  const health = Math.max(0, Math.min(100, Math.round(rob.health ?? 95)));
  const bond = Math.max(0, Math.round(rob.bond_points ?? 40));

  document.getElementById("val-hunger").textContent = `${hunger}%`;
  document.getElementById("bar-hunger").style.width = `${hunger}%`;
  document.getElementById("val-fun").textContent = `${fun}%`;
  document.getElementById("bar-fun").style.width = `${fun}%`;
  document.getElementById("val-health").textContent = `${health}%`;
  document.getElementById("bar-health").style.width = `${health}%`;
  document.getElementById("val-bond").textContent = `${bond} pts`;
  document.getElementById("bar-bond").style.width = `${Math.min(100, bond)}%`;
  document.getElementById("emo-badge").textContent = rob.is_sick ? "🤒 Doentinho" : (rob.emotion || "Feliz");
  document.getElementById("sick-alert").style.display = rob.is_sick ? "block" : "none";

  const arenaFun = document.getElementById("arena-fun-pill");
  if (arenaFun) arenaFun.textContent = `🎮 ${fun}%`;

  // Estatísticas de Jogos
  const cnt = prof.counters || {};
  document.getElementById("gstat-played").textContent = cnt.games_played ?? 0;
  document.getElementById("gstat-won").textContent = cnt.games_won_user ?? 0;
  document.getElementById("gstat-dice").textContent = cnt.dice_rolls ?? 0;

  // Rotina
  document.getElementById("routine-icon").textContent = rout.icon || "🤖";
  document.getElementById("routine-title").textContent = rout.title || "Ativo na Mesa";
  document.getElementById("routine-desc").textContent = rout.desc || "";

  // Pomodoro
  syncPomodoroUI(pomo);

  // Catálogos
  if (cats.foods) renderFoods(cats.foods);
  if (cats.medicines) renderMedicines(cats.medicines);
  if (cats.accessories) renderAccessories(cats.accessories, prof);
  if (cats.achievements) renderAchievements(cats.achievements, prof);
  if (cats.puppet_reactions) renderPuppet(cats.puppet_reactions);
}

function renderFoods(foods) {
  const grid = document.getElementById("foods-grid");
  if (!grid) return;
  grid.innerHTML = foods
    .map(
      (f) => `
    <div class="item-card" onclick="feedRobot('${f.id}', '${f.emoji}')">
      <div class="item-top">
        <span class="item-emoji">${f.emoji}</span>
        <span class="price-tag">🪙 ${f.cost}</span>
      </div>
      <div>
        <div class="item-name">${f.name}</div>
        <div class="item-desc">${f.desc}</div>
      </div>
      <div class="item-badges">
        ${f.hunger_gain ? `<span class="mini-badge">+${f.hunger_gain}% Fome</span>` : ""}
        ${f.fun_gain ? `<span class="mini-badge">+${f.fun_gain}% Brinc.</span>` : ""}
        ${f.health_gain ? `<span class="mini-badge">+${f.health_gain}% Saúde</span>` : ""}
      </div>
    </div>
  `
    )
    .join("");
}

function renderMedicines(meds) {
  const grid = document.getElementById("meds-grid");
  if (!grid) return;
  grid.innerHTML = meds
    .map(
      (m) => `
    <div class="item-card" onclick="healRobot('${m.id}', '${m.emoji}')">
      <div class="item-top">
        <span class="item-emoji">${m.emoji}</span>
        <span class="price-tag">🪙 ${m.cost}</span>
      </div>
      <div>
        <div class="item-name">${m.name}</div>
        <div class="item-desc">${m.desc}</div>
      </div>
      <div class="item-badges">
        <span class="mini-badge">+${m.health_gain}% Saúde</span>
        ${m.cures_sick ? `<span class="mini-badge" style="color:#6ee7b7;">Cura Doença</span>` : ""}
      </div>
    </div>
  `
    )
    .join("");
}

function renderAccessories(accs, prof) {
  const grid = document.getElementById("accessories-grid");
  if (!grid) return;
  const owned = prof.owned_accessories || [0];
  const equipped = prof.equipped_accessory || 0;

  grid.innerHTML = accs
    .map((a) => {
      const isOwned = owned.includes(a.id);
      const isEq = equipped === a.id;
      const badge = isEq
        ? `<span class="price-tag free">Equipado ✓</span>`
        : isOwned
        ? `<span class="price-tag" style="color:#67e8f9;border-color:#22d3ee;">No Armário</span>`
        : `<span class="price-tag">🪙 ${a.cost}</span>`;

      return `
      <div class="item-card ${isEq ? "equipped" : ""}" onclick="equipOrBuyAccessory(${a.id})">
        <div class="item-top">
          <span class="item-emoji">${a.emoji}</span>
          ${badge}
        </div>
        <div>
          <div class="item-name">${a.name}</div>
          <div class="item-desc">${a.desc}</div>
        </div>
      </div>`;
    })
    .join("");
}

function renderAchievements(achs, prof) {
  const grid = document.getElementById("achievements-grid");
  if (!grid) return;
  const unlocked = prof.unlocked_achievements || {};
  const count = Object.keys(unlocked).length;
  document.getElementById("ach-count-label").textContent = `${count} / ${achs.length}`;

  grid.innerHTML = achs
    .map((a) => {
      const dateStr = unlocked[a.id];
      return `
      <div class="item-card" style="opacity:${dateStr ? "1" : "0.48"};border-color:${dateStr ? "rgba(245,158,11,0.45)" : "var(--border)"};">
        <div class="item-top">
          <span class="item-emoji">${dateStr ? a.emoji : "🔒"}</span>
          <span class="price-tag ${dateStr ? "free" : ""}">${dateStr ? "Conquistado" : `+${a.reward} 🪙`}</span>
        </div>
        <div>
          <div class="item-name">${a.title}</div>
          <div class="item-desc">${a.desc}</div>
        </div>
        ${dateStr ? `<span style="font-size:0.62rem;color:#94a3b8;">📅 ${dateStr}</span>` : ""}
      </div>`;
    })
    .join("");
}

function renderPuppet(reactions) {
  const grid = document.getElementById("puppet-grid");
  if (!grid) return;
  grid.innerHTML = reactions
    .map(
      (r) => `
    <button class="btn btn-ghost" style="padding:13px 10px;justify-content:flex-start;" onclick="triggerPuppet('${r.id}', '${r.emoji}')">
      <span style="font-size:1.35rem;">${r.emoji}</span>
      <span>${r.label}</span>
    </button>
  `
    )
    .join("");
}

// ============================================================================
// AÇÕES DE CUIDADO, LOJA, POMODORO & FESTA
// ============================================================================
async function feedRobot(foodId, emoji) {
  haptic(35);
  const res = await apiPost("/api/app/feed", { food_id: foodId });
  if (res.success) {
    spawnParticles(emoji || "🍔", 6);
    showToast(`${emoji} Enviado para o robô!`);
  }
}

async function healRobot(medId, emoji) {
  haptic(35);
  const res = await apiPost("/api/app/heal", { med_id: medId });
  if (res.success) {
    spawnParticles(emoji || "💊", 6);
    showToast(`${emoji} Tratamento aplicado no robô!`);
  }
}

function quickHeal() {
  healRobot("pill", "💊");
}

function runMedicalScan() {
  haptic(25);
  const box = document.getElementById("scan-result-box");
  const rob = (window.APP_STATE.snapshot && window.APP_STATE.snapshot.robot) || {};
  box.style.display = "block";
  const statusTxt = rob.is_sick
    ? "⚠️ Diagnóstico: Virose digital detectada! Recomendado aplicar Cápsula Revitalizante."
    : `✅ Diagnóstico: Circuitos saudáveis (${Math.round(rob.health ?? 95)}%), sensores térmicos em ${Number(rob.temperature_celsius ?? 26).toFixed(1)}°C e motores calibrados!`;
  box.textContent = statusTxt;
}

async function doPet() {
  haptic(20);
  spawnParticles("💖", 4);
  const now = Date.now();
  if (now - window.APP_STATE.lastPetSentAt < 1100) return;
  window.APP_STATE.lastPetSentAt = now;
  await apiPost("/api/app/pet", {});
}

async function equipOrBuyAccessory(accId) {
  haptic(30);
  const res = await apiPost("/api/app/accessory", { accessory_id: accId });
  if (res.success) {
    spawnParticles("✨", 5);
  }
}

async function triggerPuppet(reactionId, emoji) {
  haptic(25);
  await apiPost("/api/app/puppet", { reaction_id: reactionId });
  showToast(`${emoji} Expressão enviada ao visor do robô!`);
}

async function sendCustomSpeech() {
  const inp = document.getElementById("input-custom-speech");
  const txt = (inp.value || "").trim();
  if (!txt) return;
  haptic(25);
  inp.value = "";
  await apiPost("/api/app/puppet", { speech: txt });
  updateSpeechTexts(txt);
  showToast("🗣️ Fala enviada para o alto-falante do robô!");
}

async function triggerDanceParty() {
  haptic([40, 40, 60]);
  const syncHa = document.getElementById("chk-sync-ha").checked;
  const res = await apiPost("/api/app/dance", { sync_ha_lights: syncHa });
  if (res.success) {
    spawnParticles("🎉", 8);
    showToast("🎧 Modo Festa ativado na tela do robô!");
  }
}

async function promptPetRename() {
  const cur = (window.APP_STATE.snapshot && window.APP_STATE.snapshot.profile.pet_name) || "Luquinhas";
  const next = prompt("Qual apelido você quer exibir no App para o seu robô?", cur);
  if (next && next.trim()) {
    await apiPost("/api/app/profile", { pet_name: next.trim() });
  }
}

// Pomodoro
function syncPomodoroUI(pomo) {
  const btn = document.getElementById("btn-pomo-toggle");
  const pill = document.getElementById("pomo-status-pill");
  const timerEl = document.getElementById("pomo-timer-text");
  const sel = document.getElementById("pomo-minutes");

  if (window.APP_STATE.pomoInterval) {
    clearInterval(window.APP_STATE.pomoInterval);
    window.APP_STATE.pomoInterval = null;
  }

  if (pomo && pomo.active && pomo.ends_at > 0) {
    btn.textContent = "⏹ Parar";
    pill.textContent = "👓 Focando em silêncio...";
    pill.style.color = "#22d3ee";
    sel.disabled = true;

    const tick = () => {
      const rem = Math.max(0, Math.round(pomo.ends_at - Date.now() / 1000));
      const mm = String(Math.floor(rem / 60)).padStart(2, "0");
      const ss = String(rem % 60).padStart(2, "0");
      timerEl.textContent = `${mm}:${ss}`;
      if (rem <= 0) {
        clearInterval(window.APP_STATE.pomoInterval);
        fetchInitialState();
      }
    };
    tick();
    window.APP_STATE.pomoInterval = setInterval(tick, 1000);
  } else {
    btn.textContent = "▶ Iniciar";
    pill.textContent = "Inativo";
    pill.style.color = "var(--text-muted)";
    sel.disabled = false;
    timerEl.textContent = `${String(sel.value || 25).padStart(2, "0")}:00`;
  }
}

async function togglePomodoro() {
  haptic(30);
  const pomo = (window.APP_STATE.snapshot && window.APP_STATE.snapshot.profile.pomodoro) || {};
  const mins = parseInt(document.getElementById("pomo-minutes").value || "25", 10);
  await apiPost("/api/app/pomodoro", { active: !pomo.active, duration_min: mins });
}

// Modal Helpers
function openModal(html) {
  document.getElementById("modal-content").innerHTML = html;
  document.getElementById("app-modal").classList.add("open");
}

function closeModal() {
  document.getElementById("app-modal").classList.remove("open");
}

// Interação de Carinho no Visor OLED + Olhos seguindo o toque
function setupOledTouchPad() {
  const bezel = document.getElementById("oled-bezel");
  const eyes = document.getElementById("oled-eyes");
  if (!bezel || !eyes) return;

  let dragging = false;
  let moveCounter = 0;

  const moveEyes = (clientX, clientY) => {
    const rect = bezel.getBoundingClientRect();
    const nx = ((clientX - rect.left) / rect.width - 0.5) * 24;
    const ny = ((clientY - rect.top) / rect.height - 0.5) * 14;
    eyes.style.transform = `translate(${nx.toFixed(1)}px, ${ny.toFixed(1)}px)`;
  };

  bezel.addEventListener("pointerdown", (e) => {
    dragging = true;
    moveEyes(e.clientX, e.clientY);
    doPet();
  });

  bezel.addEventListener("pointermove", (e) => {
    if (!dragging) return;
    moveEyes(e.clientX, e.clientY);
    moveCounter++;
    if (moveCounter % 18 === 0) doPet();
  });

  const resetEyes = () => {
    dragging = false;
    eyes.style.transform = "translate(0px, 0px)";
  };
  bezel.addEventListener("pointerup", resetEyes);
  bezel.addEventListener("pointerleave", resetEyes);
}

// Detecção de Agitar o Celular (Shake-to-Roll)
function setupShakeToRoll() {
  let lastShake = 0;
  let lastX = null, lastY = null, lastZ = null;
  window.addEventListener("devicemotion", (e) => {
    const acc = e.accelerationIncludingGravity;
    if (!acc) return;
    if (lastX !== null) {
      const delta = Math.abs(acc.x - lastX) + Math.abs(acc.y - lastY) + Math.abs(acc.z - lastZ);
      if (delta > 23 && Date.now() - lastShake > 2200) {
        lastShake = Date.now();
        if (typeof window.onPhoneShake === "function") {
          window.onPhoneShake();
        }
      }
    }
    lastX = acc.x;
    lastY = acc.y;
    lastZ = acc.z;
  });
}

// Conexão WebSocket em Tempo Real
function connectAppWebSocket() {
  const proto = location.protocol === "https:" ? "wss:" : "ws:";
  const wsUrl = `${proto}//${location.host}/ws/app`;
  const ws = new WebSocket(wsUrl);
  window.APP_STATE.ws = ws;

  ws.onmessage = (ev) => {
    try {
      const msg = JSON.parse(ev.data);
      if (msg.event === "init") {
        window.APP_STATE.activeGames = msg.active_games || {};
        renderSnapshot(msg.data);
      } else if (msg.event === "state_update") {
        if (msg.unlocked) notifyUnlocked(msg.unlocked);
        renderSnapshot(msg.data);
      } else if (msg.event === "telemetry" && window.APP_STATE.snapshot) {
        window.APP_STATE.snapshot.robot = msg.robot;
        window.APP_STATE.snapshot.routine = msg.routine;
        renderSnapshot(window.APP_STATE.snapshot);
      } else if (msg.event === "robot_speech" && msg.speech) {
        updateSpeechTexts(msg.speech.text);
      } else if (msg.event === "robot_speaking") {
        window.IS_ROBOT_SPEAKING = Boolean(msg.speaking);
        if (typeof window.onRobotSpeakingChanged === "function") {
          window.onRobotSpeakingChanged(window.IS_ROBOT_SPEAKING);
        }
      } else if (msg.event === "game_update") {
        window.APP_STATE.activeGames[msg.game_type] = msg.game;
        if (msg.data) renderSnapshot(msg.data);
        if (typeof window.onServerGameUpdate === "function") {
          window.onServerGameUpdate(msg.game_type, msg.game);
        }
      }
    } catch (_) {}
  };

  ws.onclose = () => {
    setTimeout(connectAppWebSocket, 3000);
  };
}

async function fetchInitialState() {
  try {
    const res = await fetch("/api/app/state");
    const data = await res.json();
    if (data.success) {
      window.APP_STATE.activeGames = data.active_games || {};
      renderSnapshot(data);
    }
  } catch (_) {}
}

document.addEventListener("DOMContentLoaded", () => {
  checkStandaloneMode();
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/app/sw.js").catch(() => {});
  }
  const pomoSel = document.getElementById("pomo-minutes");
  if (pomoSel) {
    pomoSel.addEventListener("change", () => {
      const pomo = (window.APP_STATE.snapshot && window.APP_STATE.snapshot.profile.pomodoro) || {};
      if (!pomo.active) {
        document.getElementById("pomo-timer-text").textContent = `${String(pomoSel.value).padStart(2, "0")}:00`;
      }
    });
  }
  const speechInp = document.getElementById("input-custom-speech");
  if (speechInp) {
    speechInp.addEventListener("keydown", (e) => {
      if (e.key === "Enter") sendCustomSpeech();
    });
  }
  setupOledTouchPad();
  setupShakeToRoll();
  fetchInitialState();
  connectAppWebSocket();
});

// ============================================================================
// PWA INSTALLATION LOGIC (Instalação Direta no Android)
// ============================================================================
window.addEventListener("pwa-prompt-ready", () => {
  const banner = document.getElementById("pwa-install-banner");
  if (banner && !isStandaloneApp()) banner.style.display = "flex";
  const topBtn = document.getElementById("topbar-install-btn");
  if (topBtn && !isStandaloneApp()) topBtn.style.display = "inline-flex";
});

window.addEventListener("beforeinstallprompt", (e) => {
  e.preventDefault();
  window.deferredInstallPrompt = e;
  const banner = document.getElementById("pwa-install-banner");
  if (banner && !isStandaloneApp()) banner.style.display = "flex";
  const topBtn = document.getElementById("topbar-install-btn");
  if (topBtn && !isStandaloneApp()) topBtn.style.display = "inline-flex";
});

window.addEventListener("appinstalled", () => {
  window.deferredInstallPrompt = null;
  const banner = document.getElementById("pwa-install-banner");
  if (banner) banner.style.display = "none";
  const topBtn = document.getElementById("topbar-install-btn");
  if (topBtn) topBtn.style.display = "none";
  showToast("🎉 Aplicativo instalado na tela inicial com sucesso!");
});

function isStandaloneApp() {
  return window.matchMedia("(display-mode: standalone)").matches || window.navigator.standalone === true;
}

async function triggerAppInstall() {
  if (isStandaloneApp()) {
    showToast("✅ O aplicativo já está instalado e rodando em modo nativo!");
    return;
  }

  let promptEvent = window.deferredInstallPrompt;
  if (!promptEvent) {
    showToast("📲 Abrindo instalador do Android...");
    promptEvent = await new Promise((resolve) => {
      const onReady = () => {
        cleanup();
        resolve(window.deferredInstallPrompt);
      };
      const timer = setTimeout(() => {
        cleanup();
        resolve(window.deferredInstallPrompt);
      }, 1500);
      function cleanup() {
        clearTimeout(timer);
        window.removeEventListener("pwa-prompt-ready", onReady);
      }
      window.addEventListener("pwa-prompt-ready", onReady);
    });
  }

  if (promptEvent) {
    try {
      await promptEvent.prompt();
      const choice = await promptEvent.userChoice;
      if (choice && choice.outcome === "accepted") {
        showToast("🎉 Instalando Meu Robô na sua tela inicial!");
        const banner = document.getElementById("pwa-install-banner");
        if (banner) banner.style.display = "none";
        const topBtn = document.getElementById("topbar-install-btn");
        if (topBtn) topBtn.style.display = "none";
      }
      window.deferredInstallPrompt = null;
      return;
    } catch (err) {
      console.warn("[PWA] Erro ao invocar prompt nativo:", err);
    }
  }

  // Se por restrição do Chrome em rede local HTTP o evento antes do clique não foi liberado:
  showToast("💡 Toque nos 3 pontinhos (⋮) do navegador e selecione 'Instalar aplicativo'!");
}

function dismissInstallBanner() {
  const banner = document.getElementById("pwa-install-banner");
  if (banner) banner.style.display = "none";
}

function openInstallGuide() {
  const modal = document.getElementById("install-guide-modal");
  if (modal) modal.classList.add("open");
}

function closeInstallGuide() {
  const modal = document.getElementById("install-guide-modal");
  if (modal) modal.classList.remove("open");
}

function checkStandaloneMode() {
  if (isStandaloneApp()) {
    const banner = document.getElementById("pwa-install-banner");
    if (banner) banner.style.display = "none";
    const topBtn = document.getElementById("topbar-install-btn");
    if (topBtn) topBtn.style.display = "none";
  }
}
