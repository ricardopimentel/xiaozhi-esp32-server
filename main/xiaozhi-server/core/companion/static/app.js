// ============================================================================
// XIAOZHI COMPANION APP - CORE & TELEMETRIA EM TEMPO REAL
// ============================================================================

window.APP_STATE = {
  snapshot: null,
  activeGames: {},
  rpg: null,
  rpgPhoneAudio: false,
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
    const token = localStorage.getItem("companion_auth_token");
    const headers = { "Content-Type": "application/json" };
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }
    const res = await fetch(path, {
      method: "POST",
      headers,
      body: JSON.stringify(body),
    });
    if (res.status === 401 && !path.includes("/api/app/login")) {
      logoutUser(false);
      return { success: false, error: "Sessão expirada." };
    }
    const data = await res.json();
    if (!data.success && data.error && !path.includes("/api/app/login")) {
      showToast(`⚠️ ${data.error}`);
    }
    if (data.unlocked) notifyUnlocked(data.unlocked);
    if (data.speech) updateSpeechTexts(data.speech);
    if (data.data) renderSnapshot(data.data);
    return data;
  } catch (err) {
    if (!path.includes("/api/app/login")) {
      showToast("⚠️ Erro de conexão com o servidor.");
    }
    return { success: false };
  }
}

async function apiGet(path) {
  try {
    const token = localStorage.getItem("companion_auth_token");
    const headers = {};
    if (token) headers["Authorization"] = `Bearer ${token}`;
    const res = await fetch(path, { method: "GET", headers });
    if (res.status === 401) {
      logoutUser(false);
      return { success: false, error: "Sessão expirada." };
    }
    return await res.json();
  } catch (err) {
    return { success: false, error: err.message };
  }
}

function updateNavIndicator(tabId, animate = true) {
  const currentTab = tabId || (window.APP_STATE && window.APP_STATE.currentTab) || "pet";
  const nav = document.querySelector(".bottom-nav");
  const indicator = document.getElementById("nav-indicator");
  const activeBtn = document.querySelector(`.nav-btn[data-tab="${currentTab}"]`);
  if (!nav || !indicator || !activeBtn) return;

  const navRect = nav.getBoundingClientRect();
  const btnRect = activeBtn.getBoundingClientRect();
  if (btnRect.width <= 0 || navRect.width <= 0) return;

  const x = btnRect.left - navRect.left;
  const w = btnRect.width;

  if (!animate) {
    const prevTransition = indicator.style.transition;
    indicator.style.transition = "none";
    indicator.style.transform = `translateX(${x}px)`;
    indicator.style.width = `${w}px`;
    indicator.style.opacity = "1";
    indicator.offsetHeight; // reflow
    indicator.style.transition = prevTransition;
    return;
  }

  indicator.style.transform = `translateX(${x}px)`;
  indicator.style.width = `${w}px`;
  indicator.style.opacity = "1";
}

window.addEventListener("resize", () => {
  if (window.APP_STATE && window.APP_STATE.currentTab) {
    updateNavIndicator(window.APP_STATE.currentTab, false);
    if (window.APP_STATE.currentTab === "care") {
      updateCareSubtabSlider(window.APP_STATE.careSubtab || "foods", false);
    }
  }
});

function switchTab(tabId) {
  haptic(15);
  window.APP_STATE.currentTab = tabId;
  document.querySelectorAll(".tab-section").forEach((s) => s.classList.remove("active"));
  const target = document.getElementById(`tab-${tabId}`);
  if (target) target.classList.add("active");

  document.querySelectorAll(".nav-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.tab === tabId);
  });
  updateNavIndicator(tabId, true);
  window.scrollTo({ top: 0, behavior: "smooth" });

  // Move o card OLED com a carinha do robô para a tela de Cuidado quando estiver na aba Cuidar
  updateStageCardPlacement(tabId);

  if (typeof window.notifyGameFocus === "function") {
    if (tabId === "games" && typeof window.getActiveArenaGame === "function") {
      window.notifyGameFocus(window.getActiveArenaGame());
    } else {
      window.notifyGameFocus(null);
    }
  }

  if (tabId === "care") {
    requestAnimationFrame(() => {
      updateCareSubtabSlider(window.APP_STATE.careSubtab || "foods", false);
    });
  }

  if (tabId === "live") {
    initLiveSubtabs();
    loadHaShoppingList();
    loadHaMediaPlayers();
    loadMediaHistory();
  }
}

function updateStageCardPlacement(tabId) {
  const stageCard = document.querySelector(".robot-stage-card");
  if (!stageCard) return;
  if (tabId === "care") {
    const careSlot = document.getElementById("care-stage-slot");
    if (careSlot && stageCard.parentNode !== careSlot) {
      careSlot.appendChild(stageCard);
    }
  } else {
    const petSlot = document.getElementById("pet-stage-slot");
    if (petSlot && stageCard.parentNode !== petSlot) {
      petSlot.appendChild(stageCard);
    }
  }
}

function updateSpeechTexts(text) {
  if (!text) return;
  const s1 = document.getElementById("robot-speech-text");
  const s2 = document.getElementById("arena-speech");
  const s3 = document.getElementById("ph-bubble-text");
  if (s1) s1.textContent = text;
  if (s2) s2.textContent = text;
  if (s3) s3.textContent = text;
}

function renderSnapshot(snap) {
  if (!snap) return;
  window.APP_STATE.snapshot = snap;
  const prof = snap.profile || {};
  const rob = snap.robot || {};
  const rout = snap.routine || {};
  const cats = snap.catalogs || {};
  window.APP_STATE.catalogs = cats;

  // Header
  document.getElementById("pet-name-display").textContent = prof.pet_name || "Luquinhas";
  document.getElementById("botcoins-val").textContent = prof.botcoins ?? 0;
  const botWalletEl = document.getElementById("header-bot-wallet-val");
  if (botWalletEl) {
    const curHw = snap.house?.state?.bot_wallet ?? window.APP_STATE?.house?.state?.bot_wallet ?? 50;
    botWalletEl.textContent = curHw;
  }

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
  if (window.DYNAMIC_ISLAND && window.DYNAMIC_ISLAND.isExpanded) bezel.classList.add("island-open");

  // Renderiza HUDs e Dynamic Island
  renderRobotIsland(snap);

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
  const routEl = document.getElementById("routine-icon");
  if (routEl) {
    if (window.AppIcons && rout && rout.start !== undefined) {
      routEl.className = `glass-icon-squircle ${rout.start < 7 ? 'glass-purple' : rout.start < 9 ? 'glass-amber' : rout.start < 12 ? 'glass-cyan' : rout.start < 14 ? 'glass-green' : rout.start < 18 ? 'glass-purple' : 'glass-pink'}`;
      const iconName = rout.start < 7 ? 'clock' : rout.start < 9 ? 'sun' : rout.start < 12 ? 'bot' : rout.start < 14 ? 'utensils' : rout.start < 18 ? 'gamepad' : 'sparkles';
      routEl.innerHTML = window.AppIcons.get(iconName, { size: 24 });
    } else {
      routEl.textContent = rout.icon || "🤖";
    }
  }
  document.getElementById("routine-title").textContent = rout.title || "Ativo na Mesa";
  document.getElementById("routine-desc").textContent = rout.desc || "";

  if (snap.house) {
    window.APP_STATE.house = snap.house;
    const hState = snap.house.state || {};
    const hRoom = snap.house.current_room_info || {};
    const hTheme = snap.house.active_theme_info || {};
    const badgeEl = document.getElementById("house-hub-theme-badge");
    if (badgeEl && hTheme.badge) {
      badgeEl.textContent = `${hTheme.badge} • ${hRoom.emoji || "🏠"} ${hRoom.name || "Escritório"}`;
    }
    if (hState.current_room && hState.current_room !== "office") {
      document.getElementById("routine-title").textContent = `${hRoom.emoji || "🏠"} Na Casinha: ${hRoom.name || ""}`;
      document.getElementById("routine-desc").textContent = hState.activity_label || hState.away_message || "";
    }
    const routBtn = document.getElementById("btn-routine-house-toggle");
    if (routBtn) {
      routBtn.innerHTML =
        hState.current_room && hState.current_room !== "office"
          ? "🖥️ Chamar pro PC"
          : "🏠 Passear na Casa";
    }
    if (typeof window.syncMainStageHouseView === "function") {
      window.syncMainStageHouseView();
    }
  }

  // Pomodoro
  syncPomodoroUI(pomo);

  // Quick Timer: preserva a contagem local se estiver rodando
  if (snap.active_timer && snap.active_timer.active) {
    updateQuickTimerUI(snap.active_timer, false);
  } else if (!currentTimerEndTime || Date.now() >= currentTimerEndTime) {
    updateQuickTimerUI(null, false);
  }

  // Playlists Salvas
  if (snap.playlists) {
    renderPlaylists(snap.playlists);
  } else {
    renderPlaylists();
  }

  // Catálogos
  if (cats.foods) renderFoods(cats.foods);
  if (cats.medicines) renderMedicines(cats.medicines);
  if (cats.accessories) renderAccessories(cats.accessories, prof);
  if (cats.achievements) renderAchievements(cats.achievements, prof);
  if (cats.puppet_reactions) renderPuppet(cats.puppet_reactions);
}

function switchCareSubtab(subtab) {
  haptic(15);
  window.APP_STATE.careSubtab = subtab;
  const foodsBtn = document.getElementById("subtab-care-foods-btn");
  const medsBtn = document.getElementById("subtab-care-meds-btn");
  const foodsPanel = document.getElementById("care-panel-foods");
  const medsPanel = document.getElementById("care-panel-meds");

  if (subtab === "foods") {
    if (foodsBtn) foodsBtn.classList.add("active");
    if (medsBtn) medsBtn.classList.remove("active");
    if (foodsPanel) {
      foodsPanel.style.display = "block";
      foodsPanel.classList.add("active");
    }
    if (medsPanel) {
      medsPanel.style.display = "none";
      medsPanel.classList.remove("active");
    }
  } else {
    if (medsBtn) medsBtn.classList.add("active");
    if (foodsBtn) foodsBtn.classList.remove("active");
    if (foodsPanel) {
      foodsPanel.style.display = "none";
      foodsPanel.classList.remove("active");
    }
    if (medsPanel) {
      medsPanel.style.display = "block";
      medsPanel.classList.add("active");
    }
  }

  // Animação do brilho de selecionado deslizando suavemente
  updateCareSubtabSlider(subtab, true);
}
window.switchCareSubtab = switchCareSubtab;

function updateCareSubtabSlider(subtab, animate = true) {
  const current = subtab || (window.APP_STATE && window.APP_STATE.careSubtab) || "foods";
  const nav = document.getElementById("care-subtabs-nav");
  const slider = document.getElementById("care-subtab-slider");
  const btn = document.getElementById(`subtab-care-${current}-btn`);
  if (!nav || !slider || !btn) return;

  const x = btn.offsetLeft;
  const w = btn.offsetWidth;
  if (!w) return;

  if (!animate) {
    const prevTransition = slider.style.transition;
    slider.style.transition = "none";
    slider.style.transform = `translateX(${x}px)`;
    slider.style.width = `${w}px`;
    slider.offsetHeight; // reflow
    slider.style.transition = prevTransition;
    return;
  }

  slider.style.transform = `translateX(${x}px)`;
  slider.style.width = `${w}px`;
}
window.updateCareSubtabSlider = updateCareSubtabSlider;

function renderCarousel(trackId, dotsId, items, renderCardFn) {
  const track = document.getElementById(trackId);
  const dotsContainer = document.getElementById(dotsId);
  if (!track || !items || !items.length) return;

  // Lotes de 4 elementos por página
  const pages = [];
  for (let i = 0; i < items.length; i += 4) {
    pages.push(items.slice(i, i + 4));
  }

  track.innerHTML = pages
    .map(
      (pageItems, pageIdx) => `
    <div class="carousel-page" data-page="${pageIdx}">
      ${pageItems.map(renderCardFn).join("")}
    </div>
  `
    )
    .join("");

  // Bolinhas indicadoras de slide (dots)
  if (dotsContainer) {
    if (pages.length <= 1) {
      dotsContainer.innerHTML = "";
    } else {
      dotsContainer.innerHTML = pages
        .map(
          (_, idx) => `
        <button class="carousel-dot ${idx === 0 ? "active" : ""}" data-page="${idx}" title="Página ${idx + 1}" onclick="scrollCarouselPage('${trackId}', ${idx})"></button>
      `
        )
        .join("");
    }
  }

  // Atualiza bolinha ativa conforme usuário desliza com o dedo
  track.onscroll = () => {
    if (!dotsContainer) return;
    const pageWidth = track.clientWidth || 1;
    const pageIdx = Math.round(track.scrollLeft / pageWidth);
    const dots = dotsContainer.querySelectorAll(".carousel-dot");
    dots.forEach((dot, idx) => {
      dot.classList.toggle("active", idx === pageIdx);
    });
  };
}

function scrollCarouselPage(trackId, pageIdx) {
  haptic(10);
  const track = document.getElementById(trackId);
  if (!track) return;
  const targetX = pageIdx * track.clientWidth;
  track.scrollTo({ left: targetX, behavior: "smooth" });
}
window.scrollCarouselPage = scrollCarouselPage;

function stepCarousel(trackId, direction) {
  haptic(10);
  const track = document.getElementById(trackId);
  if (!track) return;
  const pageWidth = track.clientWidth || 1;
  const currentPage = Math.round(track.scrollLeft / pageWidth);
  const newPage = Math.max(0, currentPage + direction);
  track.scrollTo({ left: newPage * pageWidth, behavior: "smooth" });
}
window.stepCarousel = stepCarousel;

function renderFoods(foods) {
  const coinIcon = window.AppIcons ? window.AppIcons.get("coins", { size: 13, className: "text-amber" }) : "🪙";
  renderCarousel("foods-carousel-track", "foods-carousel-dots", foods, (f) => `
    <div class="item-card" onclick="feedRobot('${f.id}', '${f.emoji}')">
      <div class="item-top">
        <span class="item-emoji">${f.emoji}</span>
        <span class="price-tag">${coinIcon} ${f.cost}</span>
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
  `);
}

function renderMedicines(meds) {
  const coinIcon = window.AppIcons ? window.AppIcons.get("coins", { size: 13, className: "text-amber" }) : "🪙";
  renderCarousel("meds-carousel-track", "meds-carousel-dots", meds, (m) => `
    <div class="item-card" onclick="healRobot('${m.id}', '${m.emoji}')">
      <div class="item-top">
        <span class="item-emoji">${m.emoji}</span>
        <span class="price-tag">${coinIcon} ${m.cost}</span>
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
  `);
}

function renderAccessories(accs, prof) {
  const grid = document.getElementById("accessories-grid");
  if (!grid) return;
  const owned = prof.owned_accessories || [0];
  const equipped = prof.equipped_accessory || 0;
  const coinIcon = window.AppIcons ? window.AppIcons.get("coins", { size: 13, className: "text-amber" }) : "🪙";

  grid.innerHTML = accs
    .map((a) => {
      const isOwned = owned.includes(a.id);
      const isEq = equipped === a.id;
      const badge = isEq
        ? `<span class="price-tag free">Equipado ✓</span>`
        : isOwned
        ? `<span class="price-tag" style="color:#67e8f9;border-color:#22d3ee;">No Armário</span>`
        : `<span class="price-tag">${coinIcon} ${a.cost}</span>`;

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
  const coinIcon = window.AppIcons ? window.AppIcons.get("coins", { size: 13, className: "text-amber" }) : "🪙";

  grid.innerHTML = achs
    .map((a) => {
      const dateStr = unlocked[a.id];
      return `
      <div class="item-card" style="opacity:${dateStr ? "1" : "0.48"};border-color:${dateStr ? "rgba(245,158,11,0.45)" : "var(--border)"};">
        <div class="item-top">
          <span class="item-emoji">${dateStr ? a.emoji : "🔒"}</span>
          <span class="price-tag ${dateStr ? "free" : ""}">${dateStr ? "Conquistado" : `+${a.reward} ${coinIcon}`}</span>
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
function isRobotActionBlocked() {
  if (window.IS_ROBOT_SPEAKING || window.APP_STATE.isActionLocked) {
    haptic(15);
    showToast("⏳ Aguarde o robô terminar de falar...");
    return true;
  }
  return false;
}

async function feedRobot(foodId, emoji) {
  if (isRobotActionBlocked()) return;
  window.APP_STATE.isActionLocked = true;
  haptic(35);
  triggerCompanionFace("eating", 4200);
  try {
    const res = await apiPost("/api/app/feed", { food_id: foodId });
    if (res && res.success) {
      spawnParticles(emoji || "🍔", 6);
      showToast(`${emoji} Enviado para o robô!`);
    } else if (res && res.error) {
      showToast(`⚠️ ${res.error}`);
    }
  } finally {
    setTimeout(() => {
      window.APP_STATE.isActionLocked = false;
    }, 1500);
  }
}

async function healRobot(medId, emoji) {
  if (isRobotActionBlocked()) return;
  window.APP_STATE.isActionLocked = true;
  haptic(35);
  triggerCompanionFace("healing", 4200);
  try {
    const res = await apiPost("/api/app/heal", { med_id: medId });
    if (res && res.success) {
      spawnParticles(emoji || "💊", 6);
      showToast(`${emoji} Tratamento aplicado no robô!`);
    } else if (res && res.error) {
      showToast(`⚠️ ${res.error}`);
    }
  } finally {
    setTimeout(() => {
      window.APP_STATE.isActionLocked = false;
    }, 1500);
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
  if (isRobotActionBlocked()) return;
  const now = Date.now();
  if (now - (window.APP_STATE.lastPetSentAt || 0) < 1200) return;
  window.APP_STATE.lastPetSentAt = now;
  window.APP_STATE.isActionLocked = true;
  haptic(20);
  triggerCompanionFace("loving", 3000);
  spawnParticles("💖", 4);
  try {
    const res = await apiPost("/api/app/pet", {});
    if (res && res.error) {
      showToast(`⚠️ ${res.error}`);
    }
  } finally {
    setTimeout(() => {
      window.APP_STATE.isActionLocked = false;
    }, 1200);
  }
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

// Interação de Carinho no Visor OLED / LCD do Robô
function setupOledTouchPad() {
  const bezel = document.getElementById("oled-bezel");
  if (!bezel) return;

  let dragging = false;
  let moveCounter = 0;

  bezel.addEventListener("pointerdown", (e) => {
    if (e.target.closest("#oled-status-bar") || e.target.closest("#island-expanded-card") || (window.DYNAMIC_ISLAND && window.DYNAMIC_ISLAND.isExpanded)) return;
    dragging = true;
    moveCounter = 0;
    triggerCompanionFace("playing", 3000);
    doPet();
  });

  bezel.addEventListener("pointermove", (e) => {
    if (!dragging || (window.DYNAMIC_ISLAND && window.DYNAMIC_ISLAND.isExpanded)) return;
    moveCounter++;
    if (moveCounter % 15 === 0) {
      triggerCompanionFace("playing", 2500);
      doPet();
    }
  });

  const stopDrag = () => {
    dragging = false;
  };
  bezel.addEventListener("pointerup", stopDrag);
  bezel.addEventListener("pointerleave", stopDrag);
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
  const token = localStorage.getItem("companion_auth_token");
  const wsUrl = token
    ? `${proto}//${location.host}/ws/app?token=${encodeURIComponent(token)}`
    : `${proto}//${location.host}/ws/app`;
  const ws = new WebSocket(wsUrl);
  window.APP_STATE.ws = ws;

  ws.onopen = () => {
    if (
      window.APP_STATE.currentTab === "games" &&
      typeof window.getActiveArenaGame === "function" &&
      typeof window.notifyGameFocus === "function"
    ) {
      const activeG = window.getActiveArenaGame();
      if (activeG) window.notifyGameFocus(activeG);
    }
  };

  ws.onmessage = (ev) => {
    try {
      const msg = JSON.parse(ev.data);
      if (msg.event === "init") {
        window.APP_STATE.activeGames = msg.active_games || {};
        if (msg.rpg) {
          window.APP_STATE.rpg = msg.rpg;
        }
        if (msg.house) {
          window.APP_STATE.house = msg.house;
        }
        renderSnapshot(msg.data);
      } else if (msg.event === "state_update") {
        if (msg.unlocked) notifyUnlocked(msg.unlocked);
        renderSnapshot(msg.data);
      } else if (msg.event === "telemetry" && window.APP_STATE.snapshot) {
        window.APP_STATE.snapshot.robot = msg.robot;
        window.APP_STATE.snapshot.routine = msg.routine;
        if (msg.active_timer !== undefined) {
          window.APP_STATE.snapshot.active_timer = msg.active_timer;
        }
        if (msg.active_media_list !== undefined) {
          window.APP_STATE.snapshot.active_media_list = msg.active_media_list;
        }
        if (msg.last_speech && msg.last_speech.text) {
          updateSpeechTexts(msg.last_speech.text);
        }
        renderSnapshot(window.APP_STATE.snapshot);
      } else if (msg.event === "robot_speech") {
        const txt = (msg.speech && msg.speech.text) || msg.text;
        if (txt) {
          updateSpeechTexts(txt);
          triggerCompanionFace("speaking", 4500);
        }
      } else if (msg.event === "robot_speaking") {
        window.IS_ROBOT_SPEAKING = Boolean(msg.speaking);
        if (window._SPEAKING_WATCHDOG) {
          clearTimeout(window._SPEAKING_WATCHDOG);
          window._SPEAKING_WATCHDOG = null;
        }
        if (window.IS_ROBOT_SPEAKING) {
          triggerCompanionFace("speaking", 3500);
          window._SPEAKING_WATCHDOG = setTimeout(() => {
            if (window.IS_ROBOT_SPEAKING) {
              window.IS_ROBOT_SPEAKING = false;
              if (typeof window.onRobotSpeakingChanged === "function") {
                window.onRobotSpeakingChanged(false);
              }
            }
          }, 6000);
        }
        if (typeof window.onRobotSpeakingChanged === "function") {
          window.onRobotSpeakingChanged(window.IS_ROBOT_SPEAKING);
        }
      } else if (msg.event === "game_update") {
        const prevState = window.APP_STATE.activeGames[msg.game_type]
          ? JSON.parse(JSON.stringify(window.APP_STATE.activeGames[msg.game_type]))
          : null;
        window.APP_STATE.activeGames[msg.game_type] = msg.game;
        if (msg.data) renderSnapshot(msg.data);
        if (typeof window.onServerGameUpdate === "function") {
          window.onServerGameUpdate(msg.game_type, msg.game, prevState);
        }
      } else if (msg.event === "game_invite_received") {
        if (typeof window.onGameInviteReceived === "function") {
          window.onGameInviteReceived(msg.invite);
        }
      } else if (msg.event === "game_invite_accepted") {
        if (typeof window.onGameInviteAccepted === "function") {
          window.onGameInviteAccepted(msg.invite, msg.game_type);
        }
      } else if (msg.event === "game_invite_declined") {
        if (typeof window.onGameInviteDeclined === "function") {
          window.onGameInviteDeclined(msg.invite);
        }
      } else if (msg.event === "game_invite_canceled") {
        if (typeof window.onGameInviteCanceled === "function") {
          window.onGameInviteCanceled(msg.invite);
        }
      } else if (msg.event === "user_presence") {
        if (typeof window.onUserPresenceChanged === "function") {
          window.onUserPresenceChanged(msg.user_id, msg.online);
        }
      } else if (msg.event === "timer_started") {
        if (window.APP_STATE.snapshot) {
          window.APP_STATE.snapshot.active_timer = msg.active_timer;
        }
        updateQuickTimerUI(msg.active_timer, true);
        renderRobotIsland(window.APP_STATE.snapshot);
      } else if (msg.event === "timer_paused" || msg.event === "timer_resumed" || msg.event === "timer_updated") {
        if (window.APP_STATE.snapshot) {
          window.APP_STATE.snapshot.active_timer = msg.active_timer;
        }
        if (msg.event === "timer_resumed" && msg.active_timer) {
          currentTimerEndTime = Date.now() + (msg.active_timer.remaining_sec || 60) * 1000;
        }
        updateQuickTimerUI(msg.active_timer, true);
        renderRobotIsland(window.APP_STATE.snapshot);
      } else if (msg.event === "timer_expired") {
        if (window.APP_STATE.snapshot) {
          window.APP_STATE.snapshot.active_timer = null;
        }
        handleTimerExpired(msg);
        renderRobotIsland(window.APP_STATE.snapshot);
      } else if (msg.event === "timer_cancelled") {
        if (window.APP_STATE.snapshot) {
          window.APP_STATE.snapshot.active_timer = null;
        }
        updateQuickTimerUI(null, true);
        renderRobotIsland(window.APP_STATE.snapshot);
      } else if (msg.event === "media_display" && msg.media) {
        showLiveMediaOverlay(msg.media);
        loadMediaHistory();
      } else if (msg.event === "weather_display" && msg.weather) {
        showLiveWeatherOverlay(msg.weather);
      } else if (msg.event === "rpg_update") {
        const prevRpg = window.APP_STATE.rpg || {};
        window.APP_STATE.rpg = {
          ...prevRpg,
          active_campaign: msg.active_campaign !== undefined ? msg.active_campaign : prevRpg.active_campaign,
          saved_campaigns: msg.saved_campaigns !== undefined ? msg.saved_campaigns : (prevRpg.saved_campaigns || []),
          status_hint: msg.status_hint || "",
        };
        if (typeof window.onRpgServerUpdate === "function") {
          window.onRpgServerUpdate(msg);
        }
      } else if (msg.event === "rpg_dice_roll") {
        if (msg.active_campaign) {
          window.APP_STATE.rpg = {
            ...(window.APP_STATE.rpg || {}),
            active_campaign: msg.active_campaign,
          };
        }
        if (typeof window.onRpgDiceRoll === "function") {
          window.onRpgDiceRoll(msg.roll, msg.active_campaign);
        }
      } else if (msg.event === "rpg_audio" || msg.event === "rpg_audio_paused" || msg.event === "rpg_audio_stopped") {
        if (typeof window.onRpgAudioEvent === "function") {
          window.onRpgAudioEvent(msg);
        }
      } else if (msg.event === "house_update" && msg.house) {
        window.APP_STATE.house = msg.house;
        if (msg.reason === "voice_call" || (msg.house.state && msg.house.state.current_room === "office" && msg.house.state.status_tag && msg.house.state.status_tag.includes("Ouvindo"))) {
          if (typeof window.closePeekHouseToFace === "function") {
            window.closePeekHouseToFace();
          }
          triggerCompanionFace("listening", 5000);
        }
        if (window.APP_STATE.snapshot) {
          window.APP_STATE.snapshot.house = msg.house;
          renderSnapshot(window.APP_STATE.snapshot);
        }
        if (typeof window.onHouseServerUpdate === "function") {
          window.onHouseServerUpdate(msg);
        }
      }
    } catch (_) {}
  };

  ws.onclose = () => {
    // Reconecta apenas se o usuário estiver autenticado
    if (localStorage.getItem("companion_auth_token")) {
      setTimeout(connectAppWebSocket, 3000);
    }
  };
}

async function fetchInitialState() {
  try {
    const token = localStorage.getItem("companion_auth_token");
    const headers = {};
    if (token) headers["Authorization"] = `Bearer ${token}`;
    const res = await fetch("/api/app/state", { headers });
    const data = await res.json();
    if (data.success) {
      window.APP_STATE.activeGames = data.active_games || {};
      renderSnapshot(data);
    }
  } catch (_) {}
}

document.addEventListener("DOMContentLoaded", () => {
  checkStandaloneMode();
  initLiveSubtabs();
  setInterval(updateLiveClock, 1000);
  updateLiveClock();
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
  const mediaSearchInp = document.getElementById("input-media-search");
  if (mediaSearchInp) {
    mediaSearchInp.addEventListener("keydown", (e) => {
      if (e.key === "Enter") triggerMediaSearch("image");
    });
  }
  const speechInp = document.getElementById("input-custom-speech");
  if (speechInp) {
    speechInp.addEventListener("keydown", (e) => {
      if (e.key === "Enter") sendCustomSpeech();
    });
  }
  const shopInp = document.getElementById("ha-shopping-input");
  if (shopInp) {
    shopInp.addEventListener("keydown", (e) => {
      if (e.key === "Enter") addHaShoppingItem();
    });
  }
  setupOledTouchPad();
  setupShakeToRoll();
  initCompanionRobotFace();
  initVoiceInteraction();
  initLiquidTheme();
  initAuth();
  window.addEventListener("resize", () => updateNavIndicator(null, false));
});

// ============================================================================
// AUTENTICAÇÃO E GERENCIAMENTO DE SESSÃO
// ============================================================================
async function initAuth() {
  const token = localStorage.getItem("companion_auth_token");
  if (!token) {
    showLoginScreen();
    return;
  }

  // Se já temos os dados do usuário salvos em cache, popula imediatamente a interface
  const cachedUserStr = localStorage.getItem("companion_auth_user");
  if (cachedUserStr) {
    try {
      const cachedUser = JSON.parse(cachedUserStr);
      if (cachedUser) {
        window.APP_STATE.currentUser = cachedUser;
        const userNameDisplay = document.getElementById("current-user-name");
        if (userNameDisplay) userNameDisplay.textContent = cachedUser.name || cachedUser.username || "Usuário";
        const userPill = document.getElementById("topbar-user-pill");
        if (userPill) userPill.style.display = "inline-flex";
      }
    } catch (_) {}
  }

  try {
    const res = await fetch("/api/app/auth/verify", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ token }),
    });
    const data = await res.json();
    if (res.ok && data.success && data.user) {
      localStorage.setItem("companion_auth_user", JSON.stringify(data.user));
      onAuthSuccess(data.user);
    } else {
      localStorage.removeItem("companion_auth_token");
      localStorage.removeItem("companion_auth_user");
      showLoginScreen("Sessão expirada. Faça login novamente.");
    }
  } catch (err) {
    // Se for erro temporário de rede mas temos token salvo, mantém a sessão ativa e tenta reconectar
    if (token) {
      console.warn("Verificação de auth offline ou em segundo plano, mantendo sessão ativa.");
      fetchInitialState();
      connectAppWebSocket();
      setTimeout(() => updateNavIndicator(null, false), 100);
    } else {
      showLoginScreen("Servidor temporariamente indisponível.");
    }
  }
}

function showLoginScreen(errorText = null) {
  document.documentElement.classList.remove("has-auth-token");
  document.documentElement.classList.add("needs-auth-login");
  document.body.classList.add("unauthenticated");
  const screen = document.getElementById("login-screen");
  const shell = document.getElementById("app-shell");
  const userPill = document.getElementById("topbar-user-pill");
  const nav = document.querySelector(".bottom-nav");

  if (shell) shell.style.display = "none";
  if (nav) nav.style.display = "none";
  if (userPill) userPill.style.display = "none";
  if (screen) {
    screen.classList.remove("fade-out");
    screen.style.display = "flex";
  }

  const errBanner = document.getElementById("login-error-msg");
  if (errBanner) {
    if (errorText) {
      errBanner.textContent = errorText;
      errBanner.style.display = "flex";
    } else {
      errBanner.style.display = "none";
    }
  }

  setTimeout(() => {
    const inp = document.getElementById("login-username");
    if (inp) inp.focus();
  }, 100);
}

function onAuthSuccess(user) {
  document.documentElement.classList.remove("needs-auth-login");
  document.documentElement.classList.add("has-auth-token");
  document.body.classList.remove("unauthenticated");
  window.APP_STATE.currentUser = user;
  if (user) {
    try {
      localStorage.setItem("companion_auth_user", JSON.stringify(user));
    } catch (_) {}
  }
  const screen = document.getElementById("login-screen");
  const shell = document.getElementById("app-shell");
  const userPill = document.getElementById("topbar-user-pill");
  const userNameDisplay = document.getElementById("current-user-name");
  const nav = document.querySelector(".bottom-nav");

  if (userNameDisplay) {
    userNameDisplay.textContent = user.name || user.username || "Usuário";
  }
  if (userPill) {
    userPill.style.display = "inline-flex";
  }

  if (screen) {
    screen.classList.add("fade-out");
    setTimeout(() => {
      screen.style.display = "none";
    }, 340);
  }

  if (shell) {
    shell.style.display = "block";
  }
  if (nav) {
    nav.style.display = "flex";
  }

  fetchInitialState();
  connectAppWebSocket();
  setTimeout(() => updateNavIndicator(null, false), 100);
}

async function submitLogin() {
  const usernameInp = document.getElementById("login-username");
  const passwordInp = document.getElementById("login-password");
  const errBanner = document.getElementById("login-error-msg");
  const btnSubmit = document.getElementById("login-btn-submit");
  const btnText = document.getElementById("login-btn-text");

  const username = usernameInp ? usernameInp.value.trim() : "";
  const password = passwordInp ? passwordInp.value : "";

  if (!username || !password) {
    if (errBanner) {
      errBanner.textContent = "Preencha o usuário e a senha.";
      errBanner.style.display = "flex";
    }
    return;
  }

  if (btnSubmit) btnSubmit.disabled = true;
  if (btnText) btnText.textContent = "Entrando...";
  if (errBanner) errBanner.style.display = "none";

  try {
    const res = await fetch("/api/app/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password }),
    });
    const data = await res.json();

    if (res.ok && data.success && data.token) {
      localStorage.setItem("companion_auth_token", data.token);
      onAuthSuccess(data.user);
      haptic([30, 50]);
      showToast(`👋 Bem-vindo(a), <strong>${data.user.name || data.user.username}</strong>!`);
      if (passwordInp) passwordInp.value = "";
    } else {
      haptic([80, 50, 80]);
      if (errBanner) {
        errBanner.textContent = data.error || "Usuário ou senha incorretos.";
        errBanner.style.display = "flex";
      }
    }
  } catch (err) {
    if (errBanner) {
      errBanner.textContent = "Erro ao conectar com o servidor.";
      errBanner.style.display = "flex";
    }
  } finally {
    if (btnSubmit) btnSubmit.disabled = false;
    if (btnText) btnText.textContent = "Entrar no Aplicativo";
  }
}

async function logoutUser(notify = true) {
  const token = localStorage.getItem("companion_auth_token");
  if (token) {
    try {
      await fetch("/api/app/logout", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ token }),
      });
    } catch (_) {}
  }

  localStorage.removeItem("companion_auth_token");
  localStorage.removeItem("companion_auth_user");
  window.APP_STATE.currentUser = null;

  if (window.APP_STATE.ws) {
    try {
      window.APP_STATE.ws.close();
    } catch (_) {}
    window.APP_STATE.ws = null;
  }

  showLoginScreen();
  if (notify) {
    showToast("👋 Você saiu do aplicativo.");
  }
}

function toggleLoginPasswordVisibility() {
  const pwd = document.getElementById("login-password");
  const eye = document.getElementById("login-eye-icon");
  if (!pwd) return;
  if (pwd.type === "password") {
    pwd.type = "text";
    if (eye) eye.innerHTML = '<path d="m9.88 9.88a3 3 0 1 0 4.24 4.24"/><path d="M10.73 5.08A10.43 10.43 0 0 1 12 5c7 0 10 7 10 7a13.16 13.16 0 0 1-1.67 2.68"/><path d="M6.61 6.61A13.526 13.526 0 0 0 2 12s3 7 10 7a9.74 9.74 0 0 0 5.39-1.61"/><line x1="2" x2="22" y1="2" y2="22"/>';
  } else {
    pwd.type = "password";
    if (eye) eye.innerHTML = '<path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z"/><circle cx="12" cy="12" r="3"/>';
  }
}

// ============================================================================
// TEMAS DE FUNDO COLORIDO LIQUID GLASS (Chuva & Cores em Blur)
// ============================================================================
const LIQUID_THEMES = [
  { id: "tokyo", name: "Tokyo Cyber Rain (Néon)", label: "Tokyo" },
  { id: "aurora", name: "Aurora Boreal (Esmeralda/Cyan)", label: "Aurora" },
  { id: "sunset", name: "Pôr do Sol (Vaporwave)", label: "Sunset" },
  { id: "cosmos", name: "Cosmos (Nebulosa Azul/Violeta)", label: "Cosmos" }
];

function setLiquidTheme(themeId) {
  document.body.classList.remove("theme-tokyo", "theme-aurora", "theme-sunset", "theme-cosmos");
  document.body.classList.add(`theme-${themeId}`);
  localStorage.setItem("companion_liquid_theme", themeId);
  const theme = LIQUID_THEMES.find((t) => t.id === themeId) || LIQUID_THEMES[0];
  const lbl = document.getElementById("theme-btn-label");
  if (lbl) lbl.textContent = theme.label;
}

function cycleLiquidTheme() {
  haptic(20);
  const current = localStorage.getItem("companion_liquid_theme") || "tokyo";
  const idx = LIQUID_THEMES.findIndex((t) => t.id === current);
  const next = LIQUID_THEMES[(idx + 1) % LIQUID_THEMES.length];
  setLiquidTheme(next.id);
  if (window.showToast) {
    showToast(`🎨 Tema de Fundo: <strong>${next.name}</strong>`);
  }
}

function initLiquidTheme() {
  const saved = localStorage.getItem("companion_liquid_theme") || "tokyo";
  setLiquidTheme(saved);
}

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

// ============================================================================
// SIMULADOR VISUAL REAL DO ESP32 (LCD / OLED 60 FPS)
// ============================================================================
window.COMPANION_FACE_STATE = {
  currentEmotion: "idle",
  until: 0,
  idleVariantIndex: 0,
  lastIdleSwitch: 0,
};

function triggerCompanionFace(emotion, durationMs = 3500) {
  window.COMPANION_FACE_STATE.currentEmotion = emotion;
  window.COMPANION_FACE_STATE.until = performance.now() + durationMs;
}

function initCompanionRobotFace() {
  const canvas = document.getElementById("robot-face-canvas");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  if (!ctx) return;

  if (typeof facesDisplayMode !== "undefined") {
    facesDisplayMode = "lcd";
  }

  let lastTime = performance.now();

  function loop(now) {
    requestAnimationFrame(loop);
    const dt = (now - lastTime) / 1000;
    lastTime = now;
    const t = now / 1000;

    const state = window.COMPANION_FACE_STATE;
    const isSpecial = state.until > now && state.currentEmotion !== "idle";
    const emotion = isSpecial ? state.currentEmotion : "idle";

    const snap = window.APP_STATE && window.APP_STATE.snapshot;
    const pers = (snap && snap.robot && snap.robot.personality) ? snap.robot.personality.toLowerCase() : "sarcástica";

    let renderer = null;

    const isListening = (emotion === "listening" || isVoiceRecording);

    // 1. Ações ou interações prioritárias da tela do app (comendo, curando, brincando, falando, alarme)
    if (emotion === "eating" && typeof renderEmotionEating === "function") {
      renderer = renderEmotionEating;
    } else if ((emotion === "playing" || emotion === "loving") && typeof renderEmotionPlaying === "function") {
      renderer = renderEmotionPlaying;
    } else if (emotion === "healing" && typeof renderEmotionHealing === "function") {
      renderer = renderEmotionHealing;
    } else if (emotion === "speaking") {
      renderer = (pers.includes("sarc") && typeof renderSarcasticSmirkLaugh === "function")
        ? renderSarcasticSmirkLaugh
        : (typeof renderBasicWhistle === "function" ? renderBasicWhistle : renderEmotionPlaying);
    } else if (emotion === "alarm" && (typeof renderEmotionAlarmClock === "function" || typeof renderEmotionAlarm === "function")) {
      renderer = typeof renderEmotionAlarmClock === "function" ? renderEmotionAlarmClock : renderEmotionAlarm;
    } else if (emotion === "sleeping" && typeof renderEmotionSleeping === "function") {
      renderer = renderEmotionSleeping;
    } else if (emotion === "angry" && typeof renderEmotionAngry === "function") {
      renderer = renderEmotionAngry;
    } else if (emotion === "crying" && typeof renderEmotionCrying === "function") {
      renderer = renderEmotionCrying;
    } else if (emotion === "cold" && typeof renderEmotionCold === "function") {
      renderer = renderEmotionCold;
    } else if (emotion === "hot" && typeof renderEmotionHot === "function") {
      renderer = renderEmotionHot;
    } else if (emotion === "surprised" && typeof renderEmotionSurprised === "function") {
      renderer = renderEmotionSurprised;
    } else if (emotion === "dizzy" && typeof renderEmotionDizzy === "function") {
      renderer = renderEmotionDizzy;
    }

    // 2. Se não houver animação temporária disparada pelo app, reage aos SENSORES FÍSICOS EM TEMPO REAL e EMOÇÃO do robô físico!
    if (!renderer && snap && snap.robot) {
      const rob = snap.robot;

      // A) Carinho na cabeça / Proximidade física (obstacle_detected)
      if (rob.obstacle_detected) {
        if (typeof renderSensitiveHeartEyes === "function") {
          renderer = renderSensitiveHeartEyes;
        } else if (typeof renderEmotionPlaying === "function") {
          renderer = renderEmotionPlaying;
        }
      }
      // B) Batida na mesa / Susto / Sacudida (shock_detected)
      else if (rob.shock_detected) {
        if (typeof renderEmotionDizzy === "function") {
          renderer = renderEmotionDizzy;
        } else if (typeof renderEmotionSurprised === "function") {
          renderer = renderEmotionSurprised;
        }
      }
      // C) Ambiente escuro / Sensor de luz coberto (< 12%)
      else if (typeof rob.light_percent === "number" && rob.light_percent < 12) {
        if (typeof renderEmotionSleeping === "function") {
          renderer = renderEmotionSleeping;
        } else if (typeof renderSarcasticSnooze === "function") {
          renderer = renderSarcasticSnooze;
        }
      }
      // D) Frio no ambiente (< 18°C)
      else if (typeof rob.temperature_celsius === "number" && rob.temperature_celsius > 0 && rob.temperature_celsius < 18.0) {
        if (typeof renderEmotionCold === "function") {
          renderer = renderEmotionCold;
        }
      }
      // E) Calor excessivo no ambiente (>= 30°C)
      else if (typeof rob.temperature_celsius === "number" && rob.temperature_celsius >= 30.0) {
        if (typeof renderEmotionHot === "function") {
          renderer = renderEmotionHot;
        }
      }
      // F) Tamagotchi doente
      else if (rob.is_sick) {
        if (typeof renderEmotionCrying === "function") {
          renderer = renderEmotionCrying;
        }
      }
      // G) Fome crítica ou tédio crítico
      else if ((typeof rob.hunger === "number" && rob.hunger <= 15) || (typeof rob.playfulness === "number" && rob.playfulness <= 15)) {
        if (typeof renderEmotionAngry === "function") {
          renderer = renderEmotionAngry;
        }
      }
      // H) Código de emoção transmitido pelo robô físico (emotion_code)
      else if (rob.emotion_code && rob.emotion_code !== "neutral" && rob.emotion_code !== "idle") {
        const emoCode = String(rob.emotion_code).toLowerCase();
        if (emoCode === "sleeping" && typeof renderEmotionSleeping === "function") {
          renderer = renderEmotionSleeping;
        } else if (emoCode === "angry" && typeof renderEmotionAngry === "function") {
          renderer = renderEmotionAngry;
        } else if ((emoCode === "sad" || emoCode === "crying") && typeof renderEmotionCrying === "function") {
          renderer = renderEmotionCrying;
        } else if (emoCode === "cold" && typeof renderEmotionCold === "function") {
          renderer = renderEmotionCold;
        } else if ((emoCode === "embarrassed" || emoCode === "hot") && typeof renderEmotionHot === "function") {
          renderer = renderEmotionHot;
        } else if (emoCode === "surprised" && typeof renderEmotionSurprised === "function") {
          renderer = renderEmotionSurprised;
        } else if ((emoCode === "confused" || emoCode === "dizzy") && typeof renderEmotionDizzy === "function") {
          renderer = renderEmotionDizzy;
        } else if ((emoCode === "happy" || emoCode === "loving") && typeof renderSensitiveHeartEyes === "function") {
          renderer = renderSensitiveHeartEyes;
        }
      }
    }

    if (!renderer) {
      if (now - state.lastIdleSwitch > 9000) {
        state.lastIdleSwitch = now;
        state.idleVariantIndex = (state.idleVariantIndex + 1) % 5;
      }

      if (pers.includes("sarc")) {
        const sarcPool = [
          renderSarcasticIdle,
          renderSarcasticRoll,
          renderSarcasticJudging,
          renderSarcasticYawn,
          renderSarcasticDrop
        ].filter(fn => typeof fn === "function");
        renderer = (sarcPool.length > 0 ? sarcPool[state.idleVariantIndex % sarcPool.length] : null) || renderSarcasticIdle;
      } else if (pers.includes("sens")) {
        const sensPool = [
          renderSensitiveIdle,
          typeof renderSensitiveStarryEyes === "function" ? renderSensitiveStarryEyes : null,
          typeof renderSensitivePuppyEyes === "function" ? renderSensitivePuppyEyes : null,
          typeof renderSensitiveWinkKiss === "function" ? renderSensitiveWinkKiss : null,
          typeof renderSensitiveShyBlush === "function" ? renderSensitiveShyBlush : null,
          typeof renderSensitiveClingyTeary === "function" ? renderSensitiveClingyTeary : null
        ].filter(fn => typeof fn === "function");
        renderer = (sensPool.length > 0 ? sensPool[state.idleVariantIndex % sensPool.length] : null) || (typeof renderSensitiveIdle === "function" ? renderSensitiveIdle : renderSarcasticIdle);
      } else {
        const basicPool = [
          renderBasicIdle,
          typeof renderBasicWhistle === "function" ? renderBasicWhistle : null,
          typeof renderBasicWink === "function" ? renderBasicWink : null,
          typeof renderBasicCurious === "function" ? renderBasicCurious : null,
          typeof renderBasicLaugh === "function" ? renderBasicLaugh : null,
          typeof renderBasicCoolShades === "function" ? renderBasicCoolShades : null,
          typeof renderBasicEureka === "function" ? renderBasicEureka : null
        ].filter(fn => typeof fn === "function");
        renderer = (basicPool.length > 0 ? basicPool[state.idleVariantIndex % basicPool.length] : null) || (typeof renderBasicIdle === "function" ? renderBasicIdle : renderSarcasticIdle);
      }
    }

    if (!renderer && typeof renderSarcasticIdle === "function") {
      renderer = renderSarcasticIdle;
    }

    if (typeof renderer === "function") {
      try {
        renderer(ctx, t);
      } catch (err) {
        console.warn("[FaceRender] Erro ao renderizar:", err);
      }
    }

    // Se estiver ouvindo comando de voz / gravando áudio, sobrepõe APENAS as ondinhas sonoras nas laterais sem trocar os olhos nem criar caixas sob o relógio
    if (isListening && typeof renderListeningSoundWavesOnly === "function") {
      renderListeningSoundWavesOnly(ctx, t);
    }
  }

  requestAnimationFrame(loop);
}

// ============================================================================
// INTERAÇÃO POR VOZ COM O ROBÔ (Web Speech API + Microfone)
// ============================================================================
let voiceRecognition = null;
let isVoiceRecording = false;
let voiceFinalTranscript = "";

function initVoiceInteraction() {
  const micBtn = document.getElementById("voice-mic-btn");
  if (!micBtn) return;

  micBtn.addEventListener("click", () => {
    toggleVoiceRecording();
  });
}

async function toggleVoiceRecording() {
  if (isVoiceRecording) {
    stopVoiceRecording();
  } else {
    await prepareRobotAndStartRecording();
  }
}

async function prepareRobotAndStartRecording() {
  const hData = window.APP_STATE.house || {};
  const curRoom = hData.state?.current_room || "office";

  // Se o robô estiver fora do escritório na casinha, chama ele imediatamente para o escritório e restaura o visor TFT
  if (curRoom !== "office" || (typeof _phForceHouseView !== "undefined" && _phForceHouseView)) {
    const statusMain = document.getElementById("voice-status-main") || document.getElementById("voice-status-title");
    const statusSub = document.getElementById("voice-status-sub");
    if (statusMain) statusMain.textContent = "Chamando Luquinhas...";
    if (statusSub) statusSub.textContent = "Indo para o escritório conectar ao TFT...";

    if (typeof window.callLuquinhasToOffice === "function") {
      try {
        await window.callLuquinhasToOffice();
      } catch (e) {
        console.warn("Erro ao chamar Luquinhas para escritório:", e);
      }
    }
    if (typeof window.closePeekHouseToFace === "function") {
      window.closePeekHouseToFace();
    }
    // Breve pausa para o robô sentar no PC e o LCD físico comutar para o rosto
    await new Promise((resolve) => setTimeout(resolve, 500));
  }

  startVoiceRecording();
}

function startVoiceRecording() {
  const micBtn = document.getElementById("voice-mic-btn");
  const statusMain = document.getElementById("voice-status-main");
  const statusSub = document.getElementById("voice-status-sub");
  const waveAnim = document.getElementById("voice-wave-anim");

  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRecognition) {
    const manualText = prompt("Seu navegador não suporta reconhecimento de voz direto. Digite sua mensagem para o robô:");
    if (manualText && manualText.trim()) {
      sendVoiceInteraction(manualText.trim());
    }
    return;
  }

  try {
    voiceRecognition = new SpeechRecognition();
    voiceRecognition.lang = "pt-BR";
    voiceRecognition.interimResults = true;
    voiceRecognition.continuous = false;
    voiceFinalTranscript = "";

    voiceRecognition.onstart = () => {
      isVoiceRecording = true;
      haptic(30);
      if (typeof window.closePeekHouseToFace === "function") {
        window.closePeekHouseToFace();
      }
      if (micBtn) micBtn.classList.add("recording");
      if (waveAnim) waveAnim.style.display = "flex";
      if (statusMain) statusMain.textContent = "Ouvindo você...";
      if (statusSub) statusSub.textContent = "Fale agora com o robô...";
      triggerCompanionFace("listening", 12000);
    };

    voiceRecognition.onresult = (event) => {
      let interim = "";
      for (let i = event.resultIndex; i < event.results.length; ++i) {
        if (event.results[i].isFinal) {
          voiceFinalTranscript += event.results[i][0].transcript;
        } else {
          interim += event.results[i][0].transcript;
        }
      }
      const live = voiceFinalTranscript || interim;
      if (statusSub && live) {
        statusSub.textContent = `"${live}"`;
      }
    };

    voiceRecognition.onerror = (event) => {
      console.warn("[Voice] Erro no reconhecimento:", event.error);
      isVoiceRecording = false;
      if (micBtn) micBtn.classList.remove("recording", "processing");
      if (waveAnim) waveAnim.style.display = "none";
      if (statusMain) statusMain.textContent = "Toque para falar";
      if (statusSub) {
        if (event.error === "not-allowed") {
          statusSub.textContent = "Permissão de microfone negada no navegador";
        } else {
          statusSub.textContent = "Áudio não compreendido. Tente novamente!";
        }
      }
    };

    voiceRecognition.onend = () => {
      isVoiceRecording = false;
      if (micBtn) micBtn.classList.remove("recording");
      if (waveAnim) waveAnim.style.display = "none";

      const query = voiceFinalTranscript.trim();
      if (query) {
        sendVoiceInteraction(query);
      } else {
        if (statusMain) statusMain.textContent = "Toque para falar";
        if (statusSub) statusSub.textContent = "Pressione para interagir por áudio";
      }
    };

    voiceRecognition.start();
  } catch (err) {
    console.warn("[Voice] Falha ao iniciar reconhecimento:", err);
    isVoiceRecording = false;
  }
}

function stopVoiceRecording() {
  if (voiceRecognition && isVoiceRecording) {
    try {
      voiceRecognition.stop();
    } catch (e) {}
  }
  isVoiceRecording = false;
  const micBtn = document.getElementById("voice-mic-btn");
  if (micBtn) micBtn.classList.remove("recording");
  const waveAnim = document.getElementById("voice-wave-anim");
  if (waveAnim) waveAnim.style.display = "none";
}

async function sendVoiceInteraction(text) {
  const micBtn = document.getElementById("voice-mic-btn");
  const statusMain = document.getElementById("voice-status-main");
  const statusSub = document.getElementById("voice-status-sub");

  if (micBtn) micBtn.classList.add("processing");
  if (statusMain) statusMain.textContent = "Pensando...";
  if (statusSub) statusSub.textContent = `"${text}"`;
  triggerCompanionFace("listening", 4000);

  try {
    const res = await apiPost("/api/app/interact", { text: text });
    if (res && res.success) {
      const reply = res.robot_response || res.response || "Comando executado!";
      updateSpeechTexts(reply);
      triggerCompanionFace("speaking", 4500);
      showToast(`🤖 ${reply.slice(0, 45)}...`);
      if (statusMain) statusMain.textContent = "Robô respondeu!";
      if (statusSub) statusSub.textContent = `"${reply.slice(0, 50)}..."`;
    } else {
      showToast(res && res.error ? `Erro: ${res.error}` : "Não foi possível obter resposta.");
      if (statusMain) statusMain.textContent = "Toque para falar";
      if (statusSub) statusSub.textContent = "Tente falar novamente!";
    }
  } catch (err) {
    console.error("[Voice] Erro ao enviar interação:", err);
    showToast("Erro ao conectar com o robô.");
    if (statusMain) statusMain.textContent = "Toque para falar";
    if (statusSub) statusSub.textContent = "Erro de conexão";
  } finally {
    if (micBtn) micBtn.classList.remove("processing");
    setTimeout(() => {
      if (statusMain && !isVoiceRecording) statusMain.textContent = "Toque para falar";
      if (statusSub && !isVoiceRecording) statusSub.textContent = "Pressione para interagir por áudio";
    }, 5000);
  }
}

// ============================================================================
// AÇÕES RÁPIDAS: TIMER / TEMPORIZADOR
// ============================================================================
let selectedTimerMinutes = 5;
let timerCountdownInterval = null;
let currentTimerEndTime = 0;

function selectTimerPreset(minutes) {
  haptic(15);
  selectedTimerMinutes = minutes;
  document.querySelectorAll(".timer-preset-btn").forEach((btn) => {
    btn.classList.toggle("active", parseInt(btn.textContent) === minutes);
  });
  const customEl = document.getElementById("timer-custom-min");
  if (customEl) customEl.textContent = minutes;
  const display = document.getElementById("quick-timer-display");
  if (display && !currentTimerEndTime) {
    display.textContent = `${String(minutes).padStart(2, "0")}:00`;
  }
}

function adjustTimerMinutes(delta) {
  haptic(15);
  selectedTimerMinutes = Math.max(1, Math.min(120, selectedTimerMinutes + delta));
  const customEl = document.getElementById("timer-custom-min");
  if (customEl) customEl.textContent = selectedTimerMinutes;
  document.querySelectorAll(".timer-preset-btn").forEach((btn) => {
    btn.classList.toggle("active", parseInt(btn.textContent) === selectedTimerMinutes);
  });
  const display = document.getElementById("quick-timer-display");
  if (display && !currentTimerEndTime) {
    display.textContent = `${String(selectedTimerMinutes).padStart(2, "0")}:00`;
  }
}

async function startQuickTimer() {
  haptic(30);
  const labelInp = document.getElementById("quick-timer-label");
  const label = (labelInp && labelInp.value) ? labelInp.value.trim() : "Timer";
  const durationSec = selectedTimerMinutes * 60;

  // Início otimista instantâneo no UI para não travar nem sumir
  const localSnap = {
    active: true,
    duration_sec: durationSec,
    remaining_sec: durationSec,
    label: label,
  };
  if (window.APP_STATE.snapshot) {
    window.APP_STATE.snapshot.active_timer = localSnap;
  }
  updateQuickTimerUI(localSnap, true);

  try {
    const res = await apiPost("/api/app/timer", {
      action: "start",
      duration_seconds: durationSec,
      label: label,
    });

    if (res && res.success) {
      showToast(`⏱️ Timer de ${selectedTimerMinutes} min iniciado!`);
      if (res.active_timer) {
        if (window.APP_STATE.snapshot) {
          window.APP_STATE.snapshot.active_timer = res.active_timer;
        }
        updateQuickTimerUI(res.active_timer, true);
      }
    } else {
      showToast(res && res.error ? `Erro: ${res.error}` : "Erro ao iniciar timer.");
      updateQuickTimerUI(null, true);
    }
  } catch (err) {
    showToast("Erro ao conectar com o servidor.");
    updateQuickTimerUI(null, true);
  }
}

async function cancelQuickTimer() {
  haptic(20);
  updateQuickTimerUI(null, true);

  try {
    const res = await apiPost("/api/app/timer", { action: "cancel" });
    if (res && res.success) {
      showToast("Timer cancelado.");
    }
  } catch (err) {
    console.warn("[Timer] Erro ao cancelar:", err);
  }
}

function updateQuickTimerUI(timerSnap, isExplicitAction = false) {
  const display = document.getElementById("quick-timer-display");
  const badge = document.getElementById("quick-timer-badge");
  const btnStart = document.getElementById("btn-timer-toggle");
  const btnCancel = document.getElementById("btn-timer-cancel");

  if (!timerSnap || !timerSnap.active) {
    if (isExplicitAction || !currentTimerEndTime || Date.now() >= currentTimerEndTime) {
      clearInterval(timerCountdownInterval);
      timerCountdownInterval = null;
      currentTimerEndTime = 0;
      if (window.APP_STATE.snapshot) window.APP_STATE.snapshot.active_timer = null;

      if (display) {
        display.className = "timer-big-display";
        display.textContent = `${String(selectedTimerMinutes).padStart(2, "0")}:00`;
      }
      if (badge) {
        badge.textContent = "Parado";
        badge.style.background = "rgba(34,211,238,0.15)";
        badge.style.color = "#38bdf8";
      }
      if (btnStart) {
        btnStart.innerHTML = `<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="5 3 19 12 5 21 5 3"/></svg> Iniciar Timer Agora`;
        btnStart.className = "btn btn-cyan btn-block";
      }
      if (btnCancel) btnCancel.style.display = "none";
    }
    return;
  }

  const newEndTime = Date.now() + (timerSnap.remaining_sec || timerSnap.duration_sec || 300) * 1000;
  if (!currentTimerEndTime || Math.abs(currentTimerEndTime - newEndTime) > 3000) {
    currentTimerEndTime = newEndTime;
  }

  if (badge) {
    badge.textContent = `Ativo • ${timerSnap.label || "Timer"}`;
    badge.style.background = "rgba(16,185,129,0.2)";
    badge.style.color = "#34d399";
  }
  if (display) display.className = "timer-big-display running";
  if (btnCancel) btnCancel.style.display = "inline-flex";

  if (btnStart) {
    btnStart.innerHTML = `⏱️ Em Contagem (${timerSnap.label || "Timer"})`;
    btnStart.className = "btn btn-glass btn-block";
  }

  if (!timerCountdownInterval) {
    const tick = () => {
      const remMs = currentTimerEndTime - Date.now();
      const remSec = Math.max(0, Math.ceil(remMs / 1000));
      const m = Math.floor(remSec / 60);
      const s = remSec % 60;
      if (display) {
        display.textContent = `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
      }
      if (remSec <= 0) {
        clearInterval(timerCountdownInterval);
        timerCountdownInterval = null;
        currentTimerEndTime = 0;
        handleTimerExpired({ label: timerSnap.label });
      }
    };
    tick();
    timerCountdownInterval = setInterval(tick, 1000);
  }
}

function handleTimerExpired(msg) {
  const display = document.getElementById("quick-timer-display");
  if (display) {
    display.className = "timer-big-display expired";
    display.textContent = "00:00 - ACABOU!";
  }
  const badge = document.getElementById("quick-timer-badge");
  if (badge) {
    badge.textContent = "⏰ Finalizado!";
    badge.style.background = "rgba(239,68,68,0.25)";
    badge.style.color = "#f87171";
  }
  triggerCompanionFace("alarm", 7500);
  haptic([80, 50, 80, 50, 120]);
  showToast(`⏰ O Timer de ${msg.label || "tempo"} acabou!`);
  setTimeout(() => updateQuickTimerUI(null, true), 8000);
}

// ============================================================================
// PLAYLISTS PERSONALIZADAS & GERENCIAMENTO
// ============================================================================
const DEFAULT_PLAYLISTS = [
  { id: "pl_lofi", name: "☕ Lofi Hip Hop", url: "https://www.youtube.com/watch?v=rFZHOHl-L8A" },
  { id: "pl_pop", name: "🔥 Pop Hits", url: "https://www.youtube.com/playlist?list=PLMC9KNkIncKtPzgY-5rmhvj7fax8fdxoj" },
  { id: "pl_rock", name: "🎸 Rock Clássico", url: "https://www.youtube.com/watch?v=erfv9QasZAw" },
  { id: "pl_sertanejo", name: "🤠 Sertanejo", url: "https://www.youtube.com/watch?v=K44oVjSPbbk" },
  { id: "pl_chuva", name: "🌧️ Sons de Chuva", url: "https://www.youtube.com/watch?v=eTeD8DAta4c" }
];

function getStoredPlaylists() {
  if (window.APP_STATE.snapshot && window.APP_STATE.snapshot.playlists && window.APP_STATE.snapshot.playlists.length > 0) {
    return window.APP_STATE.snapshot.playlists;
  }
  try {
    const local = localStorage.getItem("companion_playlists");
    if (local) {
      const parsed = JSON.parse(local);
      if (Array.isArray(parsed) && parsed.length > 0) return parsed;
    }
  } catch (_) {}
  return DEFAULT_PLAYLISTS;
}

function renderPlaylists(playlists = null) {
  const container = document.getElementById("ha-playlists-container");
  if (!container) return;
  const list = playlists || getStoredPlaylists();
  window.APP_STATE.currentPlaylists = list;
  try {
    localStorage.setItem("companion_playlists", JSON.stringify(list));
  } catch (_) {}

  const currentUrl = (document.getElementById("ha-youtube-url")?.value || "").trim();

  container.innerHTML = list.map((p) => {
    const isSelected = currentUrl && p.url && currentUrl === p.url.trim();
    return `
      <div class="playlist-chip-group ${isSelected ? 'selected' : ''}" id="chip-group-${p.id}">
        <button type="button" class="playlist-chip-main" onclick="selectAndSetPlaylist('${p.id}')" title="${escapeHtml(p.url)}">
          <span>${escapeHtml(p.name)}</span>
        </button>
        <div class="playlist-chip-actions">
          <button type="button" class="playlist-chip-btn edit" onclick="event.stopPropagation(); openEditPlaylistModal('${p.id}')" title="Editar Playlist">
            <svg xmlns="http://www.w3.org/2000/svg" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>
          </button>
          <button type="button" class="playlist-chip-btn del" onclick="event.stopPropagation(); deletePlaylist('${p.id}')" title="Excluir Playlist">
            <svg xmlns="http://www.w3.org/2000/svg" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>
          </button>
        </div>
      </div>
    `;
  }).join("");
}

function selectAndSetPlaylist(id) {
  haptic(20);
  const list = window.APP_STATE.currentPlaylists || getStoredPlaylists();
  const found = list.find((p) => p.id === id);
  if (!found) return;

  const inp = document.getElementById("ha-youtube-url");
  if (inp) {
    inp.value = found.url;
    inp.focus();
  }
  document.querySelectorAll(".playlist-chip-group").forEach((el) => {
    el.classList.toggle("selected", el.id === `chip-group-${id}`);
  });
  showToast(`🎵 Playlist "${found.name}" selecionada!`);
}

function openAddPlaylistModal() {
  haptic(15);
  const title = document.getElementById("playlist-modal-title");
  const idInp = document.getElementById("playlist-edit-id");
  const nameInp = document.getElementById("playlist-name-input");
  const urlInp = document.getElementById("playlist-url-input");
  const modal = document.getElementById("playlist-modal");

  if (title) title.innerHTML = `
    <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="text-cyan"><path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/></svg>
    Nova Playlist
  `;
  if (idInp) idInp.value = "";
  if (nameInp) nameInp.value = "";
  if (urlInp) {
    const currentInp = document.getElementById("ha-youtube-url");
    urlInp.value = currentInp && currentInp.value ? currentInp.value.trim() : "";
  }
  if (modal) {
    modal.classList.add("open");
    modal.classList.add("active");
  }
  if (nameInp) setTimeout(() => nameInp.focus(), 150);
}

function openEditPlaylistModal(id) {
  haptic(15);
  const list = window.APP_STATE.currentPlaylists || getStoredPlaylists();
  const found = list.find((p) => p.id === id);
  if (!found) return;

  const title = document.getElementById("playlist-modal-title");
  const idInp = document.getElementById("playlist-edit-id");
  const nameInp = document.getElementById("playlist-name-input");
  const urlInp = document.getElementById("playlist-url-input");
  const modal = document.getElementById("playlist-modal");

  if (title) title.innerHTML = `
    <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="text-purple"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>
    Editar Playlist
  `;
  if (idInp) idInp.value = found.id;
  if (nameInp) nameInp.value = found.name;
  if (urlInp) urlInp.value = found.url;
  if (modal) {
    modal.classList.add("open");
    modal.classList.add("active");
  }
  if (nameInp) setTimeout(() => nameInp.focus(), 150);
}

function closePlaylistModal() {
  haptic(10);
  const modal = document.getElementById("playlist-modal");
  if (modal) {
    modal.classList.remove("open");
    modal.classList.remove("active");
  }
}

async function savePlaylistModal() {
  haptic(25);
  const idInp = document.getElementById("playlist-edit-id");
  const nameInp = document.getElementById("playlist-name-input");
  const urlInp = document.getElementById("playlist-url-input");

  const id = idInp ? idInp.value.trim() : "";
  const name = nameInp ? nameInp.value.trim() : "";
  const url = urlInp ? urlInp.value.trim() : "";

  if (!name) {
    showToast("Por favor, digite um nome para a playlist.");
    if (nameInp) nameInp.focus();
    return;
  }
  if (!url) {
    showToast("Por favor, cole a URL do YouTube ou termo de busca.");
    if (urlInp) urlInp.focus();
    return;
  }

  let list = [...(window.APP_STATE.currentPlaylists || getStoredPlaylists())];
  if (id) {
    const idx = list.findIndex((p) => p.id === id);
    if (idx !== -1) {
      list[idx] = { ...list[idx], name, url };
    } else {
      list.push({ id, name, url });
    }
  } else {
    const newId = `pl_${Date.now()}`;
    list.push({ id: newId, name, url });
  }

  renderPlaylists(list);
  closePlaylistModal();
  showToast(`✅ Playlist "${name}" salva!`);

  try {
    await apiPost("/api/app/ha/playlists/save", { playlists: list });
  } catch (err) {
    console.warn("[Playlists] Erro ao salvar no servidor:", err);
  }
}

async function deletePlaylist(id) {
  haptic(25);
  let list = [...(window.APP_STATE.currentPlaylists || getStoredPlaylists())];
  const found = list.find((p) => p.id === id);
  const name = found ? found.name : "Playlist";

  list = list.filter((p) => p.id !== id);
  if (list.length === 0) {
    list = [...DEFAULT_PLAYLISTS];
  }

  renderPlaylists(list);
  showToast(`🗑️ "${name}" removida.`);

  try {
    await apiPost("/api/app/ha/playlists/save", { playlists: list });
  } catch (err) {
    console.warn("[Playlists] Erro ao deletar no servidor:", err);
  }
}

async function resetDefaultPlaylists() {
  haptic(20);
  const list = [...DEFAULT_PLAYLISTS];
  renderPlaylists(list);
  closePlaylistModal();
  showToast("🔄 Playlists padrão restauradas!");

  try {
    await apiPost("/api/app/ha/playlists/save", { playlists: list });
  } catch (err) {
    console.warn("[Playlists] Erro ao restaurar no servidor:", err);
  }
}

// Vincula funções ao escopo global (window) para acesso irrestrito dos botões inline
window.selectAndSetPlaylist = selectAndSetPlaylist;
window.openAddPlaylistModal = openAddPlaylistModal;
window.openEditPlaylistModal = openEditPlaylistModal;
window.closePlaylistModal = closePlaylistModal;
window.savePlaylistModal = savePlaylistModal;
window.deletePlaylist = deletePlaylist;
window.resetDefaultPlaylists = resetDefaultPlaylists;

// ============================================================================
// MÚSICA & REPRODUTOR DE YOUTUBE (HOME ASSISTANT)
// ============================================================================
async function loadHaMediaPlayers() {
  try {
    const res = await apiGet("/api/app/ha/media/players");
    if (res && res.success && res.players) {
      const sel = document.getElementById("ha-player-select");
      if (!sel) return;
      const currentVal = sel.value;
      sel.innerHTML = "";
      res.players.forEach((p) => {
        const opt = document.createElement("option");
        opt.value = p.entity_id;
        const icon = p.type === "tv" ? "📺" : (p.type === "projector" ? "📽️" : "🔊");
        opt.textContent = `${icon} ${p.name} (${p.entity_id})`;
        sel.appendChild(opt);
      });
      if (currentVal && [...sel.options].some(o => o.value === currentVal)) {
        sel.value = currentVal;
      }
    }
  } catch (err) {
    console.warn("[MediaPlayers] Falha ao carregar reprodutores:", err);
  }
}

function setYouTubeUrl(url) {
  haptic(15);
  const inp = document.getElementById("ha-youtube-url");
  if (inp) inp.value = url;
}

async function playHaYouTube() {
  haptic(25);
  const sel = document.getElementById("ha-player-select");
  const inp = document.getElementById("ha-youtube-url");
  const statusEl = document.getElementById("ha-media-status");

  const entityId = sel ? sel.value : "media_player.home";
  const url = inp ? inp.value.trim() : "";

  if (!url) {
    showToast("Cole o link de uma música ou playlist do YouTube.");
    if (inp) inp.focus();
    return;
  }

  if (statusEl) statusEl.textContent = `Enviando para ${entityId}...`;

  try {
    const res = await apiPost("/api/app/ha/media/play", {
      entity_id: entityId,
      url: url,
    });
    if (res && res.success) {
      showToast(`🎶 ${res.message || "Reprodução iniciada!"}`);
      if (statusEl) statusEl.textContent = `▶️ Reproduzindo em ${sel ? sel.options[sel.selectedIndex].text : entityId}`;
    } else {
      showToast(res && res.error ? `Erro: ${res.error}` : "Falha ao enviar mídia.");
      if (statusEl) statusEl.textContent = `Erro ao tocar no player.`;
    }
  } catch (err) {
    console.error("[YouTubePlay] Erro:", err);
    showToast("Erro ao conectar com Home Assistant.");
    if (statusEl) statusEl.textContent = `Erro de conexão.`;
  }
}

async function controlHaMedia(action) {
  haptic(20);
  const sel = document.getElementById("ha-player-select");
  const statusEl = document.getElementById("ha-media-status");
  const entityId = sel ? sel.value : "media_player.home";

  try {
    const res = await apiPost("/api/app/ha/media/control", {
      entity_id: entityId,
      action: action,
    });
    if (res && res.success) {
      const actLabel = action === "pause" ? "Pausado" : (action === "stop" ? "Parado" : "Retomado");
      showToast(`Playback: ${actLabel}`);
      if (statusEl) statusEl.textContent = `${actLabel} em ${entityId}`;
    }
  } catch (err) {
    console.error("[MediaControl] Erro:", err);
  }
}

// ============================================================================
// LISTA DE COMPRAS DO HOME ASSISTANT
// ============================================================================
let haShoppingItemsCache = [];
let currentShoppingFilter = "needs_action";

async function loadHaShoppingList() {
  const container = document.getElementById("ha-shopping-list-container");
  try {
    const res = await apiGet("/api/app/ha/shopping_list");
    if (res && res.success && Array.isArray(res.items)) {
      haShoppingItemsCache = res.items;
      renderHaShoppingList();
    } else {
      if (container) {
        container.innerHTML = `<div class="shopping-empty-box">${res && res.error ? res.error : "Erro ao carregar lista do Home Assistant."}</div>`;
      }
    }
  } catch (err) {
    console.warn("[ShoppingList] Erro ao carregar:", err);
    if (container) {
      container.innerHTML = `<div class="shopping-empty-box">Erro ao conectar com Home Assistant.</div>`;
    }
  }
}

function setShoppingFilter(filter) {
  haptic(15);
  currentShoppingFilter = filter;
  document.getElementById("shop-filter-needs")?.classList.toggle("active", filter === "needs_action");
  document.getElementById("shop-filter-completed")?.classList.toggle("active", filter === "completed");
  document.getElementById("shop-filter-all")?.classList.toggle("active", filter === "all");
  renderHaShoppingList();
}

function renderHaShoppingList() {
  const container = document.getElementById("ha-shopping-list-container");
  const badge = document.getElementById("ha-shopping-badge");
  if (!container) return;

  const pendingCount = haShoppingItemsCache.filter((i) => i.status === "needs_action").length;
  if (badge) {
    badge.textContent = `${pendingCount} ${pendingCount === 1 ? "item pendente" : "itens pendentes"}`;
  }

  let filtered = haShoppingItemsCache;
  if (currentShoppingFilter === "needs_action") {
    filtered = haShoppingItemsCache.filter((i) => i.status === "needs_action");
  } else if (currentShoppingFilter === "completed") {
    filtered = haShoppingItemsCache.filter((i) => i.status === "completed");
  }

  if (filtered.length === 0) {
    const emptyMsg = currentShoppingFilter === "completed"
      ? "Nenhum item marcado como comprado ainda."
      : "Sua lista de compras está vazia! Adicione itens acima.";
    container.innerHTML = `<div class="shopping-empty-box">${emptyMsg}</div>`;
    return;
  }

  container.innerHTML = "";
  filtered.forEach((item) => {
    const isCompleted = item.status === "completed";
    const row = document.createElement("div");
    row.className = `shopping-item-row${isCompleted ? " completed" : ""}`;

    const checkBtn = document.createElement("button");
    checkBtn.className = `shopping-checkbox${isCompleted ? " checked" : ""}`;
    checkBtn.innerHTML = isCompleted
      ? `<svg xmlns="http://www.w3.org/2000/svg" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>`
      : "";
    checkBtn.title = isCompleted ? "Marcar como pendente" : "Marcar como comprado";
    checkBtn.onclick = () => toggleHaShoppingItem(item.summary, item.status);

    const textSpan = document.createElement("span");
    textSpan.className = "shopping-item-text";
    textSpan.textContent = item.summary;

    const delBtn = document.createElement("button");
    delBtn.className = "shopping-del-btn";
    delBtn.title = "Excluir da lista";
    delBtn.innerHTML = `<svg xmlns="http://www.w3.org/2000/svg" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/></svg>`;
    delBtn.onclick = () => removeHaShoppingItem(item.summary);

    row.appendChild(checkBtn);
    row.appendChild(textSpan);
    row.appendChild(delBtn);
    container.appendChild(row);
  });
}

async function addHaShoppingItem() {
  haptic(25);
  const inp = document.getElementById("ha-shopping-input");
  if (!inp) return;
  const val = inp.value.trim();
  if (!val) {
    showToast("Digite o nome do produto.");
    inp.focus();
    return;
  }

  inp.value = "";
  try {
    const res = await apiPost("/api/app/ha/shopping_list/add", { item: val });
    if (res && res.success && Array.isArray(res.items)) {
      haShoppingItemsCache = res.items;
      renderHaShoppingList();
      showToast(`🛒 "${val}" adicionado à lista!`);
    } else {
      showToast(res && res.error ? `Erro: ${res.error}` : "Erro ao adicionar item.");
    }
  } catch (err) {
    console.error("[ShoppingAdd] Erro:", err);
    showToast("Erro de conexão ao adicionar.");
  }
}

async function toggleHaShoppingItem(itemSummary, currentStatus) {
  haptic(20);
  const nextStatus = currentStatus === "completed" ? "needs_action" : "completed";
  try {
    const res = await apiPost("/api/app/ha/shopping_list/toggle", {
      item: itemSummary,
      status: nextStatus,
    });
    if (res && res.success && Array.isArray(res.items)) {
      haShoppingItemsCache = res.items;
      renderHaShoppingList();
      if (nextStatus === "completed") {
        showToast(`✅ "${itemSummary}" comprado!`);
      }
    }
  } catch (err) {
    console.error("[ShoppingToggle] Erro:", err);
  }
}

async function removeHaShoppingItem(itemSummary) {
  haptic(20);
  try {
    const res = await apiPost("/api/app/ha/shopping_list/remove", { item: itemSummary });
    if (res && res.success && Array.isArray(res.items)) {
      haShoppingItemsCache = res.items;
      renderHaShoppingList();
      showToast(`🗑️ "${itemSummary}" removido.`);
    }
  } catch (err) {
    console.error("[ShoppingRemove] Erro:", err);
  }
}

// ============================================================================
// DYNAMIC ISLAND & SAMSUNG NOW BAR (EMPILHÁVEL & COMPACTA NO TOPO)
// ============================================================================

window.DYNAMIC_ISLAND = {
  stack: [],
  currentIndex: 0,
  activeTab: null, // 'tv_music' | 'home_music' | 'timer' | 'vitals'
  isExpanded: false,
};

// Intervalo do Relógio e Renderizador Global
setInterval(() => {
  const d = new Date();
  const timeStr = `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
  const clk = document.getElementById("oled-clock");
  if (clk) clk.textContent = timeStr;

  if (window.APP_STATE && window.APP_STATE.snapshot) {
    renderRobotIsland(window.APP_STATE.snapshot);
  }
}, 1000);

// Auto-cycling suave dos slides a cada 4.5 segundos
let islandAutoCycleTimer = null;
function ensureIslandAutoCycle() {
  if (islandAutoCycleTimer) return;
  islandAutoCycleTimer = setInterval(() => {
    const islandState = window.DYNAMIC_ISLAND;
    if (!islandState || islandState.isExpanded) return;
    if (!islandState.stack || islandState.stack.length <= 1) return;

    islandState.currentIndex = (islandState.currentIndex + 1) % islandState.stack.length;
    transitionPillSlide();
  }, 4500);
}

function transitionPillSlide() {
  const pill = document.getElementById("island-mini-pill");
  if (pill) {
    pill.style.opacity = "0.3";
    pill.style.transform = "scale(0.94)";
    setTimeout(() => {
      renderRobotIsland(window.APP_STATE ? window.APP_STATE.snapshot : null);
      pill.style.opacity = "1";
      pill.style.transform = "";
    }, 130);
  } else {
    renderRobotIsland(window.APP_STATE ? window.APP_STATE.snapshot : null);
  }
}

function jumpToIslandSlide(idx) {
  haptic(20);
  const islandState = window.DYNAMIC_ISLAND;
  if (!islandState || !islandState.stack || idx >= islandState.stack.length) return;
  islandState.currentIndex = idx;
  transitionPillSlide();
  if (islandAutoCycleTimer) clearInterval(islandAutoCycleTimer);
  islandAutoCycleTimer = null;
  ensureIslandAutoCycle();
}

function buildIslandStack(snap) {
  const stack = [];
  if (!snap) return stack;

  // 1. Músicas ativas (TV e Google Home)
  const mediaList = snap.active_media_list || (snap.active_media ? [snap.active_media] : []);
  for (const m of mediaList) {
    if (m && (m.state === "playing" || m.state === "paused")) {
      const isTv = m.device_type === "tv" || (m.device && m.device.toLowerCase().includes("tv")) || (m.entity_id && m.entity_id.includes("tv"));
      stack.push({
        id: isTv ? "tv_music" : "home_music",
        type: isTv ? "tv_music" : "home_music",
        device: isTv ? "TV da Sala" : "Google Home",
        deviceType: isTv ? "tv" : "speaker",
        entity_id: m.entity_id || (isTv ? "media_player.tv" : "media_player.home"),
        title: m.title || (isTv ? "Vídeo na TV" : "Música no Google Home"),
        artist: m.artist || "",
        duration: m.duration || 0,
        position: m.position || 0,
        state: m.state,
        icon: isTv ? "▶ TV" : "♪ Home",
      });
    }
  }

  // 2. Timer Ativo
  if (snap.active_timer && snap.active_timer.active) {
    stack.push({
      id: "timer",
      type: "timer",
      timer: snap.active_timer,
      icon: "⏱️",
    });
  }

  // 3. Vitals Tamagotchi (sempre disponível na pilha como opção rápida)
  const rob = snap.robot || {};
  stack.push({
    id: "vitals",
    type: "vitals",
    rob: rob,
    icon: "❤️",
  });

  return stack;
}

function renderRobotIsland(snap) {
  if (!snap) return;
  const islandState = window.DYNAMIC_ISLAND;
  const stack = buildIslandStack(snap);
  islandState.stack = stack;

  ensureIslandAutoCycle();

  if (stack.length === 0) {
    renderPillClock();
    return;
  }

  // Ajusta o índice ativo
  if (islandState.currentIndex >= stack.length) {
    islandState.currentIndex = 0;
  }
  const currentItem = stack[islandState.currentIndex];

  const pill = document.getElementById("island-mini-pill");
  const content = document.getElementById("island-pill-content");
  const dotsRow = document.getElementById("island-dots-row");
  const floatNoteLeft = document.getElementById("floating-music-note-left");
  const floatNoteRight = document.getElementById("floating-music-note-right");

  if (!pill || !content) return;

  // Atualiza classes do pill
  pill.className = "island-mini-pill";

  // Notinhas flutuantes ao redor do rosto do robô (Vermelho na TV, Roxo no Google Home)
  const hasMusicPlaying = stack.some(s => (s.type === "tv_music" || s.type === "home_music") && s.state === "playing");
  const activeMusicItem = stack.find(s => (s.type === "tv_music" || s.type === "home_music") && s.state === "playing");

  const noteColor = (activeMusicItem && activeMusicItem.type === "tv_music") ? "#ef4444" : "#a855f7";
  const noteShadow = (activeMusicItem && activeMusicItem.type === "tv_music")
    ? "drop-shadow(0 0 10px rgba(239, 68, 68, 0.85))"
    : "drop-shadow(0 0 10px rgba(168, 85, 247, 0.85))";

  // Determina estágio do timer para cor dinâmica
  const timerItem = stack.find(s => s.type === "timer");
  let timerPct = 1.0;
  if (timerItem && timerItem.timer) {
    let rem = timerItem.timer.remaining_sec || 0;
    if (!timerItem.timer.paused) {
      if (!currentTimerEndTime || Math.abs(currentTimerEndTime - (Date.now() + rem * 1000)) > 3000) {
        currentTimerEndTime = Date.now() + rem * 1000;
      }
      rem = Math.max(0, Math.ceil((currentTimerEndTime - Date.now()) / 1000));
    }
    const tot = Math.max(1, timerItem.timer.duration_sec || 300);
    timerPct = Math.max(0, Math.min(1, rem / tot));
  }

  // Controla as bolinhas indicadoras embaixo da pílula
  if (dotsRow) {
    if (stack.length > 1) {
      dotsRow.style.display = "flex";
      dotsRow.innerHTML = stack.map((item, idx) => {
        const isActive = idx === islandState.currentIndex;
        let subClass = "";
        if (item.type === "tv_music") subClass = "tv";
        else if (item.type === "home_music") subClass = "home";
        else if (item.type === "timer") {
          subClass = "timer " + (timerPct <= 0.20 ? "stage-red" : timerPct <= 0.50 ? "stage-amber" : "stage-green");
        } else {
          subClass = "vitals";
        }
        return `<span class="island-dot ${isActive ? 'active ' + subClass : ''}" onclick="jumpToIslandSlide(${idx})" title="Ir para ${item.device || item.type}"></span>`;
      }).join("");
    } else {
      dotsRow.style.display = "none";
    }
  }

  if (floatNoteLeft) {
    floatNoteLeft.style.display = hasMusicPlaying ? "block" : "none";
    floatNoteLeft.style.color = noteColor;
    floatNoteLeft.style.filter = noteShadow;
  }
  if (floatNoteRight) {
    floatNoteRight.style.display = hasMusicPlaying ? "block" : "none";
    floatNoteRight.style.color = noteColor;
    floatNoteRight.style.filter = noteShadow;
  }

  // Calcula progresso e estado para TV e Home
  const isPaused = currentItem.state === "paused";
  const duration = currentItem.duration || 100;
  const pos = currentItem.position || 45;
  const mediaPct = duration > 0 ? Math.min(1, Math.max(0, pos / duration)) : 0.65;
  const mediaOffset = (47.12 * (1 - mediaPct)).toFixed(1);

  // Calcula estado para Timer
  let timerText = "";
  let timerOffset = "0.0";
  let timerColor = "#10b981";
  if (currentItem.type === "timer") {
    const timerSnap = currentItem.timer;
    let remSec = timerSnap.remaining_sec || 0;
    if (!timerSnap.paused && currentTimerEndTime) {
      remSec = Math.max(0, Math.ceil((currentTimerEndTime - Date.now()) / 1000));
    }
    const m = Math.floor(remSec / 60);
    const s = remSec % 60;
    timerText = `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}${timerSnap.paused ? " ⏸" : ""}`;
    const totalSec = Math.max(1, timerSnap.duration_sec || 300);
    const pct = Math.max(0, Math.min(1, remSec / totalSec));
    timerOffset = (47.12 * (1 - pct)).toFixed(1);

    if (pct <= 0.20) {
      pill.classList.add("urgent-red");
      timerColor = "#ef4444";
    } else if (pct <= 0.50) {
      pill.classList.add("urgent-amber");
      timerColor = "#f59e0b";
    }
  }

  // Chave única para verificar se o conteúdo estático mudou (evita resetar o scroll do marquee a cada 2s)
  const currentKey = `${currentItem.id}_${currentItem.title || ''}_${currentItem.state || ''}_${currentItem.type}`;
  if (content.dataset.lastKey === currentKey) {
    if (currentItem.type === "tv_music" || currentItem.type === "home_music") {
      const ringFg = content.querySelector(".pill-ring-fg");
      if (ringFg) ringFg.setAttribute("stroke-dashoffset", mediaOffset);
    } else if (currentItem.type === "timer") {
      const ringFg = content.querySelector(".pill-ring-fg");
      if (ringFg) ringFg.setAttribute("stroke-dashoffset", timerOffset);
      const timeEl = content.querySelector(".pill-timer-text");
      if (timeEl) timeEl.textContent = timerText;
    }
  } else {
    content.dataset.lastKey = currentKey;

    if (currentItem.type === "tv_music") {
      pill.classList.add("mode-tv");
      content.innerHTML = `
        <div class="pill-ring-orbit" style="color:#ef4444;">
          <svg class="pill-ring-svg" viewBox="0 0 20 20">
            <circle cx="10" cy="10" r="7.5" fill="none" class="pill-ring-bg" stroke-width="2"/>
            <circle cx="10" cy="10" r="7.5" fill="none" class="pill-ring-fg" stroke-width="2" stroke-dasharray="47.12" stroke-dashoffset="${mediaOffset}"/>
          </svg>
          <span class="pill-ring-icon" style="color:#ef4444;">▶</span>
        </div>
        <div class="pill-marquee-box">
          <span class="pill-marquee-text">${isPaused ? '⏸ ' : ''}${currentItem.title}</span>
        </div>
        <div class="pill-live-bars ${isPaused ? 'paused' : ''}" style="color:#ef4444;">
          <span class="bar b1"></span>
          <span class="bar b2"></span>
          <span class="bar b3"></span>
        </div>
      `;
    } else if (currentItem.type === "home_music") {
      pill.classList.add("mode-home");
      content.innerHTML = `
        <div class="pill-ring-orbit" style="color:#a855f7;">
          <svg class="pill-ring-svg" viewBox="0 0 20 20">
            <circle cx="10" cy="10" r="7.5" fill="none" class="pill-ring-bg" stroke-width="2"/>
            <circle cx="10" cy="10" r="7.5" fill="none" class="pill-ring-fg" stroke-width="2" stroke-dasharray="47.12" stroke-dashoffset="${mediaOffset}"/>
          </svg>
          <span class="pill-ring-icon" style="color:#a855f7;">♪</span>
        </div>
        <div class="pill-marquee-box">
          <span class="pill-marquee-text">${isPaused ? '⏸ ' : ''}${currentItem.title}</span>
        </div>
        <div class="pill-live-bars ${isPaused ? 'paused' : ''}" style="color:#a855f7;">
          <span class="bar b1"></span>
          <span class="bar b2"></span>
          <span class="bar b3"></span>
        </div>
      `;
    } else if (currentItem.type === "timer") {
      pill.classList.add("mode-timer");
      content.innerHTML = `
        <div class="pill-ring-orbit" style="color:${timerColor};">
          <svg class="pill-ring-svg" viewBox="0 0 20 20">
            <circle cx="10" cy="10" r="7.5" fill="none" class="pill-ring-bg" stroke-width="2"/>
            <circle cx="10" cy="10" r="7.5" fill="none" class="pill-ring-fg" stroke-width="2" stroke-dasharray="47.12" stroke-dashoffset="${timerOffset}"/>
          </svg>
          <span class="pill-ring-dot" style="background:${timerColor};box-shadow:0 0 6px ${timerColor};"></span>
        </div>
        <span class="pill-timer-text" style="color:${timerColor};">${timerText}</span>
      `;
    } else if (currentItem.type === "vitals") {
    pill.classList.add("mode-vitals");
    const rob = currentItem.rob || {};
    const hunger = Math.max(0, Math.min(100, Math.round(rob.hunger ?? 80)));
    const fun = Math.max(0, Math.min(100, Math.round(rob.playfulness ?? 75)));
    const health = Math.max(0, Math.min(100, Math.round(rob.health ?? 95)));
    content.innerHTML = `
      <div class="pill-vitals-items">
        <span class="v-item">🍗 ${hunger}%</span>
        <span class="v-sep">•</span>
        <span class="v-item">🎮 ${fun}%</span>
        <span class="v-sep">•</span>
        <span class="v-item">❤️ ${health}%</span>
      </div>
    `;
    }
  }

  // Se o card expandido estiver aberto, atualiza o conteúdo
  if (islandState.isExpanded) {
    renderIslandExpanded();
  }
}

function updateLiveClock() {
  const clockEl = document.getElementById("oled-clock");
  if (clockEl) {
    const d = new Date();
    clockEl.textContent = `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
  }
}

function renderPillClock() {
  updateLiveClock();
  const pill = document.getElementById("island-mini-pill");
  const content = document.getElementById("island-pill-content");
  const dotsRow = document.getElementById("island-dots-row");
  if (pill) pill.className = "island-mini-pill mode-idle";
  if (dotsRow) dotsRow.style.display = "none";
  if (content) content.innerHTML = `<span class="status-dot"></span> <span class="pill-idle-txt">Online</span>`;
  const leftNote = document.getElementById("floating-music-note-left");
  const rightNote = document.getElementById("floating-music-note-right");
  if (leftNote) leftNote.style.display = "none";
  if (rightNote) rightNote.style.display = "none";
}

function handleIslandPillClick(e) {
  haptic(25);
  toggleIslandExpansion();
}

function toggleIslandExpansion(forcedState = null) {
  const islandState = window.DYNAMIC_ISLAND;
  const expCard = document.getElementById("island-expanded-card");
  const bezel = document.getElementById("oled-bezel");

  const willOpen = forcedState !== null ? forcedState : !islandState.isExpanded;
  islandState.isExpanded = willOpen;

  if (willOpen) {
    if (bezel) bezel.classList.add("island-open");
    if (expCard) expCard.style.display = "block";
    if (!islandState.activeTab && islandState.stack.length > 0) {
      islandState.activeTab = islandState.stack[islandState.currentIndex].id;
    }
    renderIslandExpanded();
  } else {
    if (bezel) bezel.classList.remove("island-open");
    if (expCard) expCard.style.display = "none";
  }
}

function selectIslandTab(tabId) {
  haptic(20);
  window.DYNAMIC_ISLAND.activeTab = tabId;
  const idx = window.DYNAMIC_ISLAND.stack.findIndex(s => s.id === tabId);
  if (idx !== -1) {
    window.DYNAMIC_ISLAND.currentIndex = idx;
  }
  renderIslandExpanded();
  renderRobotIsland(window.APP_STATE ? window.APP_STATE.snapshot : null);
}

function renderIslandExpanded() {
  const snap = window.APP_STATE ? window.APP_STATE.snapshot : null;
  if (!snap) return;

  const islandState = window.DYNAMIC_ISLAND;
  const tabsContainer = document.getElementById("island-expanded-tabs");
  const body = document.getElementById("island-expanded-body");
  if (!body) return;

  const stack = islandState.stack.length > 0 ? islandState.stack : buildIslandStack(snap);
  if (!islandState.activeTab && stack.length > 0) {
    islandState.activeTab = stack[0].id;
  }

  // 1. Renderiza Abas do Cabeçalho
  if (tabsContainer) {
    tabsContainer.innerHTML = stack.map(item => {
      const isActive = item.id === islandState.activeTab;
      const isTv = item.type === "tv_music";
      const icon = item.type === "tv_music" ? "📺 TV" :
                   item.type === "home_music" ? "🔊 Home" :
                   item.type === "timer" ? "⏱️ Timer" : "❤️ Vitals";
      return `
        <button type="button" class="island-tab-btn ${isActive ? 'active' : ''} ${isTv ? 'tv' : ''}" onclick="selectIslandTab('${item.id}')">
          ${icon}
        </button>
      `;
    }).join("");
  }

  // 2. Renderiza Conteúdo da Aba Ativa
  const activeItem = stack.find(s => s.id === islandState.activeTab) || stack[0];
  if (!activeItem) return;

  if (activeItem.type === "tv_music" || activeItem.type === "home_music") {
    const isTv = activeItem.type === "tv_music";
    const entityId = activeItem.entity_id;
    const isPlaying = activeItem.state === "playing";
    const pls = snap.playlists || [];

    const chipsHtml = pls.map(p => `
      <div class="island-chip" onclick="islandSelectPlaylistDevice('${entityId}', '${p.url}', '${p.name}')" title="Tocar na ${activeItem.device}">
        ${p.name}
      </div>
    `).join("");

    body.innerHTML = `
      <div class="island-player-ui">
        <div class="player-main-row">
          <div class="vinyl-disc ${isPlaying ? '' : 'paused'}">
            <div class="vinyl-center-hole" style="background:${isTv ? '#ef4444' : '#a855f7'};">${isTv ? '▶' : '♪'}</div>
          </div>
          <div class="player-info-col">
            <div class="player-title" title="${activeItem.title}">${activeItem.title}</div>
            <div class="player-device-badge ${isTv ? 'tv' : ''}">
              ${isTv ? '📺' : '🔊'} ${activeItem.device} • ${isPlaying ? 'Tocando' : 'Pausado'}
            </div>
          </div>
        </div>

        <div class="player-controls-row">
          <button class="btn-island-ctrl" onclick="islandPrevTrackDevice('${entityId}')" title="Playlist Anterior">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor"><polygon points="19 20 9 12 19 4 19 20"/><line x1="5" y1="19" x2="5" y2="5" stroke="currentColor" stroke-width="2.5"/></svg>
          </button>
          
          <button class="btn-island-ctrl primary" onclick="islandPlayPauseDevice('${entityId}', '${isPlaying ? 'pause' : 'play'}')" title="${isPlaying ? 'Pausar' : 'Reproduzir'}" style="background:${isTv ? 'linear-gradient(135deg, #ef4444, #dc2626)' : 'linear-gradient(135deg, #a855f7, #9333ea)'};">
            ${isPlaying ? `
              <svg width="17" height="17" viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="4" width="4" height="16" rx="1"/><rect x="14" y="4" width="4" height="16" rx="1"/></svg>
            ` : `
              <svg width="17" height="17" viewBox="0 0 24 24" fill="currentColor"><polygon points="6 4 20 12 6 20 6 4"/></svg>
            `}
          </button>

          <button class="btn-island-ctrl" onclick="islandNextTrackDevice('${entityId}')" title="Próxima Playlist">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor"><polygon points="5 4 15 12 5 20 5 4"/><line x1="19" y1="5" x2="19" y2="19" stroke="currentColor" stroke-width="2.5"/></svg>
          </button>

          <button class="btn-island-ctrl" onclick="islandStopMusicDevice('${entityId}')" title="Parar Reprodução" style="color:#f87171;">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor"><rect x="5" y="5" width="14" height="14" rx="2"/></svg>
          </button>
        </div>

        ${pls.length > 0 ? `
          <div class="island-playlists-chips">
            ${chipsHtml}
          </div>
        ` : ''}
      </div>
    `;

  } else if (activeItem.type === "timer") {
    const timer = activeItem.timer || snap.active_timer || {};
    let remSec = timer.remaining_sec || 0;
    if (timer.active && !timer.paused && currentTimerEndTime) {
      remSec = Math.max(0, Math.ceil((currentTimerEndTime - Date.now()) / 1000));
    }
    const m = Math.floor(remSec / 60);
    const s = remSec % 60;
    const timeStr = `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
    const isPaused = timer.paused;

    body.innerHTML = `
      <div class="island-timer-ui">
        <div class="timer-big-clock ${isPaused ? 'paused' : ''}">
          ${timeStr}
        </div>
        <div class="timer-label-tag">
          ${timer.active ? (isPaused ? '⏸ Pausado' : `⏳ Contando (${timer.label || 'Timer'})`) : 'Timer Inativo'}
        </div>

        <div class="timer-actions-row">
          ${timer.active ? `
            <button class="btn-island-action ${isPaused ? 'primary' : 'warning'}" onclick="islandTimerPauseResume()">
              ${isPaused ? '▶ Retomar' : '⏸ Pausar'}
            </button>
            <button class="btn-island-action danger" onclick="islandTimerStop()">
              ⏹ Parar
            </button>
          ` : `
            <button class="btn-island-action primary" onclick="islandTimerStartDefault()">
              ▶ Iniciar (5 Min)
            </button>
          `}
        </div>

        <div class="timer-quick-add-row">
          <button class="btn-timer-chip" onclick="islandTimerAdd(60)">+1 Min</button>
          <button class="btn-timer-chip" onclick="islandTimerAdd(300)">+5 Min</button>
          <button class="btn-timer-chip" onclick="islandTimerAdd(600)">+10 Min</button>
        </div>
      </div>
    `;

  } else if (activeItem.type === "vitals") {
    const rob = snap.robot || {};
    const hunger = Math.max(0, Math.min(100, Math.round(rob.hunger ?? 80)));
    const fun = Math.max(0, Math.min(100, Math.round(rob.playfulness ?? 75)));
    const health = Math.max(0, Math.min(100, Math.round(rob.health ?? 95)));

    body.innerHTML = `
      <div class="island-vitals-ui">
        <div class="vital-stat-bar-item">
          <div class="vital-stat-header">
            <span>🍗 Fome</span>
            <span>${hunger}%</span>
          </div>
          <div class="vital-track">
            <div class="vital-fill hunger" style="width: ${hunger}%"></div>
          </div>
        </div>

        <div class="vital-stat-bar-item">
          <div class="vital-stat-header">
            <span>🎮 Diversão</span>
            <span>${fun}%</span>
          </div>
          <div class="vital-track">
            <div class="vital-fill fun" style="width: ${fun}%"></div>
          </div>
        </div>

        <div class="vital-stat-bar-item">
          <div class="vital-stat-header">
            <span>❤️ Saúde</span>
            <span>${health}%</span>
          </div>
          <div class="vital-track">
            <div class="vital-fill health" style="width: ${health}%"></div>
          </div>
        </div>

        <div class="vitals-quick-actions-row">
          <button class="btn-vital-action" onclick="islandQuickFeed()" title="Dar um lanche">
            🍗 Alimentar
          </button>
          <button class="btn-vital-action" onclick="islandQuickPet()" title="Fazer carinho">
            💖 Carinho
          </button>
          <button class="btn-vital-action" onclick="islandQuickHeal()" title="Remédio">
            💊 Medicar
          </button>
        </div>
      </div>
    `;
  }
}

// Ações Específicas por Dispositivo (TV e Google Home)
async function islandPlayPauseDevice(entityId, action) {
  haptic(25);
  try {
    const res = await apiPost("/api/app/ha/media/control", { entity_id: entityId, action: action });
    if (res && res.success) {
      showToast(action === "pause" ? "⏸ Reprodução pausada" : "▶ Reproduzindo");
      const snap = window.APP_STATE ? window.APP_STATE.snapshot : null;
      if (snap && snap.active_media_list) {
        const item = snap.active_media_list.find(m => m.entity_id === entityId);
        if (item) item.state = (action === "pause" ? "paused" : "playing");
      }
      renderRobotIsland(snap);
    }
  } catch (e) {
    console.error(e);
  }
}

async function islandStopMusicDevice(entityId) {
  haptic(25);
  try {
    const res = await apiPost("/api/app/ha/media/control", { entity_id: entityId, action: "stop" });
    if (res && res.success) {
      showToast("⏹ Reprodução parada");
      const snap = window.APP_STATE ? window.APP_STATE.snapshot : null;
      if (snap && snap.active_media_list) {
        snap.active_media_list = snap.active_media_list.filter(m => m.entity_id !== entityId);
      }
      renderRobotIsland(snap);
    }
  } catch (e) {
    console.error(e);
  }
}

let islandCurrentPlaylistIndex = 0;
async function islandNextTrackDevice(entityId) {
  haptic(25);
  const snap = window.APP_STATE ? window.APP_STATE.snapshot : null;
  const pls = (snap && snap.playlists) || [];
  if (!pls.length) {
    showToast("Nenhuma playlist cadastrada.");
    return;
  }
  islandCurrentPlaylistIndex = (islandCurrentPlaylistIndex + 1) % pls.length;
  const pl = pls[islandCurrentPlaylistIndex];
  await islandSelectPlaylistDevice(entityId, pl.url, pl.name);
}

async function islandPrevTrackDevice(entityId) {
  haptic(25);
  const snap = window.APP_STATE ? window.APP_STATE.snapshot : null;
  const pls = (snap && snap.playlists) || [];
  if (!pls.length) {
    showToast("Nenhuma playlist cadastrada.");
    return;
  }
  islandCurrentPlaylistIndex = (islandCurrentPlaylistIndex - 1 + pls.length) % pls.length;
  const pl = pls[islandCurrentPlaylistIndex];
  await islandSelectPlaylistDevice(entityId, pl.url, pl.name);
}

async function islandSelectPlaylistDevice(entityId, url, name) {
  haptic(30);
  const devName = entityId.includes("tv") ? "TV da Sala" : "Google Home";
  showToast(`🎵 Enviando "${name}" para ${devName}...`);

  try {
    const res = await apiPost("/api/app/ha/media/play", { entity_id: entityId, url: url });
    if (res && res.success) {
      showToast(`🎶 Reproduzindo em ${devName}: ${name}`);
      const snap = window.APP_STATE ? window.APP_STATE.snapshot : null;
      if (snap) {
        if (!snap.active_media_list) snap.active_media_list = [];
        let existing = snap.active_media_list.find(m => m.entity_id === entityId);
        if (!existing) {
          existing = { entity_id: entityId, device: devName, device_type: entityId.includes("tv") ? "tv" : "speaker" };
          snap.active_media_list.push(existing);
        }
        existing.title = name;
        existing.state = "playing";
        renderRobotIsland(snap);
      }
    } else {
      showToast(res && res.error ? res.error : "Erro ao reproduzir.");
    }
  } catch (e) {
    showToast("Erro ao conectar ao player.");
  }
}

// Ações do Timer da Ilha Dinâmica
async function islandTimerPauseResume() {
  haptic(25);
  const snap = window.APP_STATE ? window.APP_STATE.snapshot : null;
  const timer = (snap && snap.active_timer) || {};
  const isPaused = timer.paused;
  const action = isPaused ? "resume" : "pause";

  try {
    const res = await apiPost("/api/app/timer", { action: action });
    if (res && res.success) {
      if (res.active_timer) {
        snap.active_timer = res.active_timer;
        if (action === "resume") {
          currentTimerEndTime = Date.now() + (res.active_timer.remaining_sec || 60) * 1000;
        }
      }
      renderRobotIsland(snap);
      showToast(isPaused ? "▶ Timer retomado" : "⏸ Timer pausado");
    }
  } catch (e) {
    console.error(e);
  }
}

async function islandTimerStop() {
  haptic(25);
  await cancelQuickTimer();
  const snap = window.APP_STATE ? window.APP_STATE.snapshot : null;
  if (snap) snap.active_timer = null;
  renderRobotIsland(snap);
  showToast("⏹ Timer finalizado");
}

async function islandTimerStartDefault() {
  haptic(25);
  selectedTimerMinutes = 5;
  await startQuickTimer();
}

async function islandTimerAdd(seconds) {
  haptic(20);
  try {
    const res = await apiPost("/api/app/timer", { action: "add", duration_seconds: seconds });
    if (res && res.success && res.active_timer) {
      const snap = window.APP_STATE ? window.APP_STATE.snapshot : null;
      if (snap) snap.active_timer = res.active_timer;
      currentTimerEndTime = Date.now() + (res.active_timer.remaining_sec || seconds) * 1000;
      renderRobotIsland(snap);
      const minAdd = Math.round(seconds / 60);
      showToast(`⏱️ +${minAdd} min adicionado ao timer!`);
    } else {
      showToast("Inicie o timer primeiro.");
    }
  } catch (e) {
    console.error(e);
  }
}

// Ações Rápidas de Vitals da Ilha Dinâmica
async function islandQuickFeed() {
  if (isRobotActionBlocked()) return;
  window.APP_STATE.isActionLocked = true;
  haptic(30);
  triggerCompanionFace("eating", 3500);
  try {
    const res = await apiPost("/api/app/feed", { food_id: "burger" });
    if (res && res.success) {
      showToast("🍔 Lanche delicioso entregue ao robô!");
    } else if (res && res.error) {
      showToast(`⚠️ ${res.error}`);
    }
  } catch (e) {
  } finally {
    setTimeout(() => {
      window.APP_STATE.isActionLocked = false;
    }, 1500);
  }
}

async function islandQuickPet() {
  if (isRobotActionBlocked()) return;
  window.APP_STATE.isActionLocked = true;
  haptic(30);
  triggerCompanionFace("loving", 3000);
  try {
    const res = await apiPost("/api/app/pet", {});
    if (res && res.success) {
      showToast("💖 O robô adorou o carinho!");
    } else if (res && res.error) {
      showToast(`⚠️ ${res.error}`);
    }
  } catch (e) {
  } finally {
    setTimeout(() => {
      window.APP_STATE.isActionLocked = false;
    }, 1200);
  }
}

async function islandQuickHeal() {
  if (isRobotActionBlocked()) return;
  window.APP_STATE.isActionLocked = true;
  haptic(30);
  triggerCompanionFace("happy", 3000);
  try {
    const res = await apiPost("/api/app/heal", { med_id: "vitamin" });
    if (res && res.success) {
      showToast("💊 Robô medicado e revigorado!");
    } else if (res && res.error) {
      showToast(`⚠️ ${res.error}`);
    }
  } catch (e) {
  } finally {
    setTimeout(() => {
      window.APP_STATE.isActionLocked = false;
    }, 1500);
  }
}

// ============================================================================
// CENTRAL MULTIMÍDIA DO LCD (BUSCA DE FOTOS & GIFS ANIMADOS DO GIPHY)
// ============================================================================
let liveMediaTimer = null;

function showLiveMediaOverlay(media) {
  if (!media) return;
  haptic(25);
  const overlay = document.getElementById("live-media-overlay");
  const thumb = document.getElementById("live-media-thumb");
  const title = document.getElementById("live-media-title");
  const desc = document.getElementById("live-media-desc");
  const tag = document.getElementById("live-media-type-tag");

  if (!overlay) return;

  if (title) title.textContent = media.title || "Mídia na Tela";
  if (desc) desc.textContent = media.extract || (media.type === "gif" ? "GIF Animado em loop no display da cabeça" : "Imagem em cores reais no display da cabeça");
  if (tag) tag.textContent = (media.type === "gif" ? "GIF" : "FOTO");

  const mediaSrc = media.url || media.full_url;
  if (thumb && mediaSrc) {
    thumb.src = mediaSrc;
  }

  overlay.style.display = "block";
  if (liveMediaTimer) clearTimeout(liveMediaTimer);
  liveMediaTimer = setTimeout(() => {
    closeLiveMediaOverlay();
  }, (media.duration_ms || 12000));
}
window.showLiveMediaOverlay = showLiveMediaOverlay;

function closeLiveMediaOverlay(e) {
  if (e && e.stopPropagation) e.stopPropagation();
  const overlay = document.getElementById("live-media-overlay");
  if (overlay) overlay.style.display = "none";
  if (liveMediaTimer) clearTimeout(liveMediaTimer);
}
window.closeLiveMediaOverlay = closeLiveMediaOverlay;

async function triggerMediaSearch(type) {
  const inp = document.getElementById("input-media-search");
  const query = inp ? inp.value.trim() : "";
  if (!query) {
    showToast("⚠️ Digite um termo para pesquisar!");
    if (inp) inp.focus();
    return;
  }

  haptic(20);
  showToast(`🔍 Pesquisando ${type === "gif" ? "GIF" : "imagem"} de "${query}"...`);

  try {
    const res = await apiPost("/api/companion/media/search", { query, type });
    if (res && res.success && res.data) {
      showLiveMediaOverlay(res.data);
      showToast(`✨ ${type === "gif" ? "GIF" : "Imagem"} enviada para o LCD da cabeça!`);
      loadMediaHistory();
    } else {
      showToast(`⚠️ ${res.error || "Nenhum resultado encontrado."}`);
    }
  } catch (err) {
    showToast("⚠️ Erro ao buscar mídia.");
  }
}
window.triggerMediaSearch = triggerMediaSearch;

async function loadMediaHistory() {
  try {
    const res = await apiGet("/api/companion/media/recent");
    const container = document.getElementById("media-history-container");
    const section = document.getElementById("media-history-section");
    if (!container || !section) return;

    const items = (res && res.items) || [];
    if (!items.length) {
      section.style.display = "none";
      return;
    }

    section.style.display = "block";
    container.innerHTML = items.map((item) => `
      <div class="media-history-item" onclick='replayMediaHistory(${JSON.stringify(item)})' title="${item.title || "Mídia"}">
        <img src="${item.url}" alt="${item.title || ""}" loading="lazy">
      </div>
    `).join("");
  } catch (_) {}
}
window.loadMediaHistory = loadMediaHistory;

async function replayMediaHistory(item) {
  if (!item || !item.url) return;
  haptic(15);
  showLiveMediaOverlay(item);
  await apiPost("/api/companion/media/display", item);
  showToast(`📺 Enviando "${item.title || "Mídia"}" para o LCD da cabeça!`);
}
window.replayMediaHistory = replayMediaHistory;


/* ========================================================================== */
/* CARD METEOROLÓGICO VISUAL COM CÉU ANIMADO (LCD DA CABEÇA & PWA)            */
/* ========================================================================== */
let liveWeatherTimer = null;

function showLiveWeatherOverlay(weather) {
  if (!weather) return;
  haptic(25);
  const overlay = document.getElementById("live-weather-overlay");
  if (!overlay) return;

  const sky = document.getElementById("live-weather-sky");
  const celestial = document.getElementById("sky-celestial");
  const rainBox = document.getElementById("sky-rain-box");
  const tempEl = document.getElementById("live-weather-temp");
  const cityEl = document.getElementById("live-weather-city");
  const descEl = document.getElementById("live-weather-desc");
  const humEl = document.getElementById("live-weather-hum");
  const windEl = document.getElementById("live-weather-wind");
  const rainEl = document.getElementById("live-weather-rain");

  if (tempEl) tempEl.textContent = `${weather.temp != null ? weather.temp : "--"}°C`;
  if (cityEl) cityEl.textContent = weather.city || "Paraíso";
  if (descEl) {
    let desc = weather.condition_text || "Previsão do Tempo";
    if (weather.temp_min != null && weather.temp_max != null) {
      desc += ` • Mín ${weather.temp_min}° / Máx ${weather.temp_max}°`;
    }
    descEl.textContent = desc;
  }
  if (humEl) humEl.textContent = `💧 ${weather.humidity != null ? weather.humidity : 0}%`;
  if (windEl) windEl.textContent = `💨 ${weather.wind != null ? weather.wind : 0} km/h`;
  if (rainEl) rainEl.textContent = `🌧️ ${weather.rain_prob != null ? weather.rain_prob : 0}%`;

  const isDay = weather.is_day !== 0;
  const cond = weather.condition || "sunny";

  if (sky) {
    sky.className = "live-weather-sky";
    if (isDay) {
      if (cond === "rain" || cond === "thunderstorm") {
        sky.classList.add("sky-day-rain");
      } else if (cond === "cloudy" || cond === "partly_cloudy") {
        sky.classList.add("sky-day-cloudy");
      } else {
        sky.classList.add("sky-day-clear");
      }
    } else {
      if (cond === "rain" || cond === "thunderstorm") {
        sky.classList.add("sky-night-rain");
      } else if (cond === "cloudy" || cond === "partly_cloudy") {
        sky.classList.add("sky-night-cloudy");
      } else {
        sky.classList.add("sky-night-clear");
      }
    }
  }

  if (celestial) {
    celestial.className = "sky-celestial";
    celestial.classList.add(isDay ? "celestial-sun" : "celestial-moon");
  }

  if (rainBox) {
    if (cond === "rain" || cond === "thunderstorm") {
      rainBox.classList.add("active");
    } else {
      rainBox.classList.remove("active");
    }
  }

  overlay.style.display = "block";
  if (liveWeatherTimer) clearTimeout(liveWeatherTimer);
  liveWeatherTimer = setTimeout(() => {
    overlay.style.display = "none";
  }, 10000);
}
window.showLiveWeatherOverlay = showLiveWeatherOverlay;

function closeLiveWeatherOverlay(e) {
  if (e && e.stopPropagation) e.stopPropagation();
  const overlay = document.getElementById("live-weather-overlay");
  if (overlay) overlay.style.display = "none";
  if (liveWeatherTimer) clearTimeout(liveWeatherTimer);
}
window.closeLiveWeatherOverlay = closeLiveWeatherOverlay;

async function triggerLiveWeather() {
  haptic(20);
  showToast("🌤️ Consultando clima para o robô...");
  try {
    const res = await apiPost("/api/companion/weather/display", { location: "Paraíso do Tocantins", duration: 14 });
    if (res && res.success && (res.data || res.weather)) {
      const w = res.data || res.weather;
      showLiveWeatherOverlay(w);
      showToast(`🌤️ ${w.temp}°C em ${w.city || "Paraíso"} enviado para o LCD!`);
    } else {
      showToast(`⚠️ ${res && res.error ? res.error : "Não foi possível obter dados do clima."}`);
    }
  } catch (err) {
    console.error("Erro ao consultar clima:", err);
    showToast("⚠️ Erro ao consultar clima.");
  }
}
window.triggerLiveWeather = triggerLiveWeather;

// ==========================================
// NAVEGAÇÃO DE SUB-ABAS NA TELA AO VIVO
// ==========================================
function switchLiveSubtab(group) {
  if (typeof haptic === 'function') haptic(12);
  const validGroups = ['media', 'routine', 'interaction', 'all'];
  if (!validGroups.includes(group)) group = 'media';

  localStorage.setItem('live_active_subtab', group);

  document.querySelectorAll('.live-subtab-btn').forEach(btn => {
    btn.classList.toggle('active', btn.dataset.subtab === group);
  });

  document.querySelectorAll('.live-card').forEach(card => {
    const cardGroup = card.dataset.liveGroup;
    const shouldShow = (group === 'all' || cardGroup === group);
    if (shouldShow) {
      card.style.display = '';
      card.classList.remove('live-card-fadein');
      void card.offsetWidth; // force reflow for smooth animation
      card.classList.add('live-card-fadein');
    } else {
      card.style.display = 'none';
      card.classList.remove('live-card-fadein');
    }
  });
}

function initLiveSubtabs() {
  const saved = localStorage.getItem('live_active_subtab') || 'media';
  switchLiveSubtab(saved);
}

window.switchLiveSubtab = switchLiveSubtab;
window.initLiveSubtabs = initLiveSubtabs;
