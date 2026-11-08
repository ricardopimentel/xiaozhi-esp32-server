function getMyUserId() {
  const u = window.APP_STATE && window.APP_STATE.currentUser;
  return (u && (u.id || u.user_id || u.username)) || "u_admin";
}

// ============================================================================
// XIAOZHI COMPANION APP - MOTOR GRÁFICO & ANIMAÇÕES DOS 6 JOGOS MOBILE (v3)
// ============================================================================

let CURRENT_GAME = null;
let ROBOT_TURN_TIMER = null;
let BUSY_ACTION = false;
let IS_ANIMATING = false;
window.IS_ROBOT_SPEAKING = false;
let ROBOT_SPEAKING_TIMER = null;

function updateSpeakingBadgesOnly(speaking) {
  try {
    const hintEls = document.querySelectorAll(".die-action-hint");
    hintEls.forEach((hint) => {
      const spBadge = hint.querySelector(".badge-speaking");
      if (speaking) {
        if (!spBadge) {
          hint.insertAdjacentHTML("afterbegin", '<span class="badge-speaking">🗣️ Robô falando...</span>');
        }
      } else {
        if (spBadge) spBadge.remove();
      }
    });
    const turnBanners = document.querySelectorAll(".turn-banner.speaking-turn");
    turnBanners.forEach((tb) => {
      if (!speaking) {
        tb.classList.remove("speaking-turn");
      }
    });
  } catch (e) {
    console.warn("[updateSpeakingBadgesOnly]", e);
  }
}

function setRobotSpeaking(speaking, durationMs) {
  clearTimeout(ROBOT_SPEAKING_TIMER);
  window.IS_ROBOT_SPEAKING = Boolean(speaking);
  if (speaking) {
    ROBOT_SPEAKING_TIMER = setTimeout(() => {
      window.IS_ROBOT_SPEAKING = false;
      if (CURRENT_GAME && window.APP_STATE.activeGames[CURRENT_GAME]) {
        if (!IS_ANIMATING && !BUSY_ACTION) {
          renderGameArena(CURRENT_GAME, window.APP_STATE.activeGames[CURRENT_GAME]);
        } else {
          updateSpeakingBadgesOnly(false);
        }
        scheduleRobotTurnIfNeeded(CURRENT_GAME, window.APP_STATE.activeGames[CURRENT_GAME]);
      }
    }, durationMs || 6500);
  }
}

window.onRobotSpeakingChanged = (speaking) => {
  setRobotSpeaking(speaking);
  if (CURRENT_GAME && window.APP_STATE.activeGames[CURRENT_GAME]) {
    if (IS_ANIMATING || BUSY_ACTION) {
      updateSpeakingBadgesOnly(speaking);
      return;
    }
    renderGameArena(CURRENT_GAME, window.APP_STATE.activeGames[CURRENT_GAME]);
    if (!speaking) {
      scheduleRobotTurnIfNeeded(CURRENT_GAME, window.APP_STATE.activeGames[CURRENT_GAME]);
    }
  }
};

function triggerRobotTurnNow(gameType) {
  if (BUSY_ACTION || IS_ANIMATING) return;
  const st = window.APP_STATE.activeGames[gameType];
  if (!st || st.status === "finished") return;
  if (st.turn === "robot") {
    showToast("🤖 Fazendo jogada do robô...");
    sendGameAction(gameType, "robot_turn", { expected_seq: st.action_seq || 0 });
  }
}

function onGameItemClicked(gameType) {
  const st = window.APP_STATE.activeGames[gameType];
  if (!st || st.status === "finished") return;
  if (st.turn === "robot") {
    if (!BUSY_ACTION && !IS_ANIMATING) {
      triggerRobotTurnNow(gameType);
    } else {
      showToast("✨ Concluindo animação...");
    }
    return;
  }
  if (window.IS_ROBOT_SPEAKING) {
    showToast("🗣️ Aguarde o robô terminar de falar...");
    return;
  }
  if (IS_ANIMATING || BUSY_ACTION) {
    showToast("✨ Movendo pelo tabuleiro...");
    return;
  }
}
let LAST_ANIMATED_SEQ = {};
let QUEUED_MAX_SEQ = {};
let WHEEL_ROTATION_DEG = 0;
let GAME_SOUND_ENABLED = true;
let _audioCtx = null;

const GAME_TITLES = {
  pixel_house: "🏠 Casa do Luquinhas • Pixel Home",
  ai_rpg: "🐉 AI RPG • Crônicas D20",
  monopoly: "🎩 Banco Imobiliário • TO",
  life: "🎡 Jogo da Vida",
  snakes_ladders: "🪜 Escadas e Escorregadores",
  jokenpo: "✌️ Jokenpô Ao Vivo",
  treasure: "💎 Caça ao Tesouro",
  oracle: "🔮 Oráculo de Silício",
  uno: "🃏 UNO • Duelo Robótico",
  millionaire: "🏆 Show do Milhão",
};

const MONO_ULTRA_SHORT = {
  0: "INÍCIO",
  1: "Paraíso",
  2: "B. Sayão",
  3: "Sorte",
  4: "Imposto",
  5: "Cadeia",
  6: "Estrondo",
  7: "Porto Nac.",
  8: "Solar TO",
  9: "Graciosa",
  10: "Cofre",
  11: "Av. JK",
  12: "Girassóis",
  13: "Sorte",
  14: "Jalapão",
  15: "Polícia!",
  16: "Fervedouro",
  17: "Paulista",
  18: "Taxa Luxo",
  19: "Ipanema",
};

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const escapeHtml = (s) =>
  String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");

// ============================================================================
// SINTETIZADOR DE EFEITOS SONOROS LEVES (WEB AUDIO API)
// ============================================================================
function getAudioCtx() {
  if (!GAME_SOUND_ENABLED) return null;
  try {
    if (!_audioCtx) {
      const Ctx = window.AudioContext || window.webkitAudioContext;
      if (Ctx) _audioCtx = new Ctx();
    }
    if (_audioCtx && _audioCtx.state === "suspended") {
      _audioCtx.resume().catch(() => {});
    }
    return _audioCtx;
  } catch (_) {
    return null;
  }
}

function playTone(freq, dur = 0.08, type = "sine", vol = 0.12, slideTo = null) {
  const ctx = getAudioCtx();
  if (!ctx) return;
  try {
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(freq, ctx.currentTime);
    if (slideTo) {
      osc.frequency.exponentialRampToValueAtTime(slideTo, ctx.currentTime + dur);
    }
    gain.gain.setValueAtTime(vol, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + dur);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + dur);
  } catch (_) {}
}

const GameSFX = {
  step(isRobot = false) {
    haptic(10);
    playTone(isRobot ? 310 : 420, 0.075, "triangle", 0.13, isRobot ? 430 : 590);
  },
  diceTick() {
    playTone(620 + Math.random() * 260, 0.035, "square", 0.05);
  },
  wheelTick() {
    haptic(6);
    playTone(920, 0.028, "triangle", 0.09, 480);
  },
  coin(positive = true) {
    haptic(positive ? [20, 30, 20] : 40);
    if (positive) {
      playTone(880, 0.09, "sine", 0.14);
      setTimeout(() => playTone(1318, 0.18, "sine", 0.15), 75);
    } else {
      playTone(330, 0.12, "sawtooth", 0.09, 195);
    }
  },
  ladder() {
    haptic([15, 25, 20, 25, 30]);
    [440, 554, 659, 880].forEach((f, i) =>
      setTimeout(() => playTone(f, 0.11, "triangle", 0.13), i * 95)
    );
  },
  slide() {
    haptic(45);
    playTone(740, 0.55, "sine", 0.14, 190);
  },
  siren() {
    haptic([40, 40, 60]);
    playTone(680, 0.22, "sawtooth", 0.08, 460);
    setTimeout(() => playTone(680, 0.22, "sawtooth", 0.08, 460), 230);
  },
  boom() {
    haptic([60, 30, 80]);
    playTone(150, 0.32, "sawtooth", 0.18, 48);
  },
  magic() {
    [523, 659, 784, 1046].forEach((f, i) =>
      setTimeout(() => playTone(f, 0.18, "sine", 0.1), i * 110)
    );
  },
  cardDraw() {
    haptic(15);
    playTone(520, 0.07, "triangle", 0.13, 840);
  },
  cardSnap() {
    haptic(25);
    playTone(850, 0.05, "square", 0.16, 210);
  },
  cardSwoosh() {
    playTone(340, 0.12, "sine", 0.11, 720);
  },
  cardSlide() {
    haptic(10);
    playTone(420, 0.06, "triangle", 0.09, 310);
  },
  wildBoom() {
    haptic([40, 30, 70]);
    [330, 440, 554, 659, 880].forEach((f, i) =>
      setTimeout(() => playTone(f, 0.18, "sine", 0.14), i * 45)
    );
    playTone(130, 0.35, "sawtooth", 0.22, 55);
  },
  skip() {
    haptic([30, 20, 30]);
    playTone(720, 0.12, "sawtooth", 0.15, 260);
  },
  unoAlert() {
    haptic([30, 30, 50, 40, 60]);
    [587, 740, 880, 1175].forEach((f, i) =>
      setTimeout(() => playTone(f, 0.16, "triangle", 0.18), i * 80)
    );
  },
  penaltyAlert() {
    haptic([50, 40, 50]);
    playTone(310, 0.14, "sawtooth", 0.2, 160);
    setTimeout(() => playTone(260, 0.18, "sawtooth", 0.22, 120), 160);
  },
};

function toggleGameSound() {
  GAME_SOUND_ENABLED = !GAME_SOUND_ENABLED;
  const btn = document.getElementById("btn-arena-sfx");
  if (btn) {
    btn.innerHTML = window.AppIcons
      ? window.AppIcons.get(GAME_SOUND_ENABLED ? "volume2" : "volumeX", { size: 16 })
      : (GAME_SOUND_ENABLED ? "🔊" : "🔇");
  }
  if (GAME_SOUND_ENABLED) GameSFX.coin(true);
}

// ============================================================================
// ARTES VETORIAIS (SVG CUSTOMIZADO PARA PEÕES, CARROS, DADOS, CASAS E MÃOS)
// ============================================================================
function svgPawn(who, jailed = false) {
  if (who === "user") {
    return `
      <div class="pawn-inner">
        <svg viewBox="0 0 44 50" width="34" height="38">
          <ellipse cx="22" cy="45" rx="13" ry="4" fill="rgba(0,0,0,0.45)"/>
          <path d="M10 42 C10 31, 34 31, 34 42 Z" fill="#06b6d4" stroke="#fff" stroke-width="2"/>
          <circle cx="22" cy="20" r="10.5" fill="#22d3ee" stroke="#fff" stroke-width="2"/>
          <path d="M12 14 L32 14 L29 5 L15 5 Z" fill="#0f172a" stroke="#38bdf8" stroke-width="1.5"/>
          <circle cx="18.5" cy="20" r="1.7" fill="#0f172a"/>
          <circle cx="25.5" cy="20" r="1.7" fill="#0f172a"/>
          <path d="M18.5 24 Q22 27 25.5 24" stroke="#0f172a" stroke-width="1.8" fill="none" stroke-linecap="round"/>
          ${jailed ? `
          <g class="svg-jail-bars">
            <rect x="3" y="3" width="38" height="44" fill="none" stroke="#334155" stroke-width="2.5" rx="3"/>
            <line x1="10" y1="3" x2="10" y2="47" stroke="#f1f5f9" stroke-width="2.6"/>
            <line x1="18" y1="3" x2="18" y2="47" stroke="#f1f5f9" stroke-width="2.6"/>
            <line x1="26" y1="3" x2="26" y2="47" stroke="#f1f5f9" stroke-width="2.6"/>
            <line x1="34" y1="3" x2="34" y2="47" stroke="#f1f5f9" stroke-width="2.6"/>
            <line x1="3" y1="14" x2="41" y2="14" stroke="#94a3b8" stroke-width="2.5"/>
            <line x1="3" y1="34" x2="41" y2="34" stroke="#94a3b8" stroke-width="2.5"/>
            <circle cx="10" cy="14" r="1.4" fill="#ffffff"/>
            <circle cx="26" cy="14" r="1.4" fill="#ffffff"/>
            <circle cx="10" cy="34" r="1.4" fill="#ffffff"/>
            <circle cx="26" cy="34" r="1.4" fill="#ffffff"/>
          </g>` : ""}
        </svg>
      </div>`;
  }
  return `
    <div class="pawn-inner">
      <svg viewBox="0 0 44 50" width="34" height="38">
        <ellipse cx="22" cy="45" rx="13" ry="4" fill="rgba(0,0,0,0.45)"/>
        <line x1="22" y1="3" x2="22" y2="10" stroke="#e879f9" stroke-width="2.2"/>
        <circle cx="22" cy="3.5" r="3" fill="#22d3ee"/>
        <rect x="9" y="10" width="26" height="22" rx="7" fill="#9333ea" stroke="#f3e8ff" stroke-width="2"/>
        <rect x="13" y="14" width="18" height="11" rx="4" fill="#090d16"/>
        <rect x="15.5" y="16.5" width="4.2" height="5.5" rx="1.5" fill="#22d3ee"/>
        <rect x="24.3" y="16.5" width="4.2" height="5.5" rx="1.5" fill="#22d3ee"/>
        <path d="M13 43 L16 32 L28 32 L31 43 Z" fill="#7e22ce" stroke="#f3e8ff" stroke-width="1.8"/>
        ${jailed ? `
          <g class="svg-jail-bars">
            <rect x="3" y="3" width="38" height="44" fill="none" stroke="#334155" stroke-width="2.5" rx="3"/>
            <line x1="10" y1="3" x2="10" y2="47" stroke="#f1f5f9" stroke-width="2.6"/>
            <line x1="18" y1="3" x2="18" y2="47" stroke="#f1f5f9" stroke-width="2.6"/>
            <line x1="26" y1="3" x2="26" y2="47" stroke="#f1f5f9" stroke-width="2.6"/>
            <line x1="34" y1="3" x2="34" y2="47" stroke="#f1f5f9" stroke-width="2.6"/>
            <line x1="3" y1="14" x2="41" y2="14" stroke="#94a3b8" stroke-width="2.5"/>
            <line x1="3" y1="34" x2="41" y2="34" stroke="#94a3b8" stroke-width="2.5"/>
            <circle cx="10" cy="14" r="1.4" fill="#ffffff"/>
            <circle cx="26" cy="14" r="1.4" fill="#ffffff"/>
            <circle cx="10" cy="34" r="1.4" fill="#ffffff"/>
            <circle cx="26" cy="34" r="1.4" fill="#ffffff"/>
          </g>` : ""}
      </svg>
    </div>`;
}

function svgLifeCar(who, info = {}, flipLeft = false) {
  const scaleStr = flipLeft ? "transform:scaleX(-1);" : "";
  if (who === "user") {
    return `
      <svg viewBox="0 0 64 44" width="42" height="30" style="${scaleStr}">
        <ellipse cx="32" cy="39" rx="25" ry="4" fill="rgba(0,0,0,0.45)"/>
        <!-- Passageiros na conversível -->
        <circle cx="28" cy="15" r="5.5" fill="#fde047" stroke="#0f172a" stroke-width="1.4"/>
        ${info.married ? `<circle cx="18" cy="16" r="5" fill="#f472b6" stroke="#fff" stroke-width="1.2"/>` : ""}
        ${info.pet ? `<circle cx="10" cy="18" r="4" fill="#fb923c" stroke="#fff" stroke-width="1"/>` : ""}
        <!-- Carroceria Ciano -->
        <path d="M6 28 L10 19 L37 19 L44 12 L48 19 L58 21 L59 31 L6 31 Z" fill="#06b6d4" stroke="#ffffff" stroke-width="2" stroke-linejoin="round"/>
        <path d="M37 19 L43 11 L46 19 Z" fill="#bae6fd" opacity="0.85"/>
        <circle cx="18" cy="33" r="6" fill="#0f172a" stroke="#e2e8f0" stroke-width="2"/>
        <circle cx="46" cy="33" r="6" fill="#0f172a" stroke="#e2e8f0" stroke-width="2"/>
        <circle cx="57" cy="25" r="2.2" fill="#fef08a"/>
      </svg>`;
  }
  return `
    <svg viewBox="0 0 64 44" width="42" height="30" style="${scaleStr}">
      <ellipse cx="32" cy="39" rx="24" ry="4" fill="rgba(168,85,247,0.45)"/>
      <!-- Mini Robô Piloto -->
      <rect x="21" y="8" width="16" height="12" rx="4" fill="#a855f7" stroke="#fff" stroke-width="1.4"/>
      <circle cx="26" cy="14" r="2" fill="#22d3ee"/>
      <circle cx="32" cy="14" r="2" fill="#22d3ee"/>
      ${info.married ? `<circle cx="14" cy="15" r="4.5" fill="#ec4899" stroke="#fff" stroke-width="1.2"/>` : ""}
      <!-- Hover-Car Roxo -->
      <path d="M7 29 Q10 19 22 19 L45 19 Q57 20 59 29 Z" fill="#7e22ce" stroke="#f3e8ff" stroke-width="2"/>
      <rect x="12" y="31" width="40" height="5" rx="2.5" fill="#22d3ee"/>
    </svg>`;
}

function svgDie3D(val, isRobot = false, isRolling = false) {
  const pipsMap = {
    1: [[21, 21]],
    2: [[12, 12], [30, 30]],
    3: [[11, 11], [21, 21], [31, 31]],
    4: [[12, 12], [30, 12], [12, 30], [30, 30]],
    5: [[11, 11], [31, 11], [21, 21], [11, 31], [31, 31]],
    6: [[12, 10], [30, 10], [12, 21], [30, 21], [12, 32], [30, 32]],
  };
  const pts = pipsMap[val] || pipsMap[6];
  const pipColor = isRobot ? "#581c87" : "#0f172a";
  return `
    <div class="die-3d ${isRobot ? "robot-die" : ""} ${isRolling ? "rolling" : ""}">
      <svg viewBox="0 0 42 42" width="38" height="38">
        ${pts.map(([cx, cy]) => `<circle cx="${cx}" cy="${cy}" r="3.7" fill="${pipColor}"/>`).join("")}
      </svg>
    </div>`;
}

function svgPropertyBuildings(level) {
  if (!level || level <= 0) return "";
  if (level >= 4) {
    return `<svg viewBox="0 0 22 12" width="18" height="10"><path d="M2 11 V5 L11 1 L20 5 V11 Z" fill="#fbbf24" stroke="#78350f" stroke-width="1.2"/><rect x="8" y="6" width="6" height="5" fill="#dc2626"/></svg>`;
  }
  return Array.from({ length: level })
    .map(
      () =>
        `<svg viewBox="0 0 12 11" width="9" height="8"><path d="M1 10 V5 L6 1 L11 5 V10 Z" fill="#4ade80" stroke="#064e3b" stroke-width="1.1"/></svg>`
    )
    .join("");
}

function svgLifeHouseArt(id) {
  if (id === "mansion") {
    return `<svg viewBox="0 0 80 52" width="66" height="44"><rect x="8" y="22" width="64" height="26" rx="3" fill="#fde68a" stroke="#f59e0b" stroke-width="2"/><polygon points="6,22 40,4 74,22" fill="#a855f7"/><rect x="33" y="31" width="14" height="17" rx="2" fill="#78350f"/><circle cx="40" cy="15" r="4" fill="#fef08a"/></svg>`;
  }
  if (id === "solar") {
    return `<svg viewBox="0 0 80 52" width="66" height="44"><rect x="12" y="24" width="46" height="22" rx="2" fill="#e0f2fe" stroke="#38bdf8" stroke-width="2"/><polygon points="8,24 35,8 62,24" fill="#0284c7"/><ellipse cx="62" cy="43" rx="14" ry="5" fill="#22d3ee"/><circle cx="66" cy="12" r="6" fill="#facc15"/></svg>`;
  }
  return `<svg viewBox="0 0 80 52" width="66" height="44"><rect x="22" y="10" width="36" height="38" rx="4" fill="#334155" stroke="#22d3ee" stroke-width="2"/><rect x="28" y="16" width="9" height="8" fill="#67e8f9"/><rect x="43" y="16" width="9" height="8" fill="#67e8f9"/><rect x="28" y="28" width="9" height="8" fill="#fde047"/><rect x="43" y="28" width="9" height="8" fill="#67e8f9"/></svg>`;
}

function svgLifeWheelRotor() {
  const colors = [
    "#ef4444", "#f97316", "#eab308", "#22c55e", "#06b6d4",
    "#3b82f6", "#8b5cf6", "#ec4899", "#14b8a6", "#f59e0b",
  ];
  const cx = 100, cy = 100, r = 92;
  let slices = "";
  let pegs = "";
  for (let i = 0; i < 10; i++) {
    const a1 = ((i * 36 - 18) * Math.PI) / 180;
    const a2 = (((i + 1) * 36 - 18) * Math.PI) / 180;
    const x1 = cx + r * Math.sin(a1);
    const y1 = cy - r * Math.cos(a1);
    const x2 = cx + r * Math.sin(a2);
    const y2 = cy - r * Math.cos(a2);
    const midDeg = i * 36;
    const midRad = (midDeg * Math.PI) / 180;
    const tx = cx + 64 * Math.sin(midRad);
    const ty = cy - 64 * Math.cos(midRad);

    slices += `<path d="M${cx},${cy} L${x1.toFixed(1)},${y1.toFixed(1)} A${r},${r} 0 0,1 ${x2.toFixed(1)},${y2.toFixed(1)} Z" fill="${colors[i]}" stroke="rgba(255,255,255,0.45)" stroke-width="1.2"/>`;
    slices += `<text x="${tx.toFixed(1)}" y="${ty.toFixed(1)}" fill="#ffffff" font-size="16" font-weight="900" text-anchor="middle" dominant-baseline="central" stroke="#0f172a" stroke-width="3" paint-order="stroke" transform="rotate(${midDeg}, ${tx.toFixed(1)}, ${ty.toFixed(1)})">${i + 1}</text>`;
    pegs += `<circle cx="${x1.toFixed(1)}" cy="${y1.toFixed(1)}" r="3.4" fill="#f8fafc" stroke="#0f172a" stroke-width="1.3"/>`;
  }
  return `
    <svg viewBox="0 0 200 200" width="150" height="150">
      <circle cx="100" cy="100" r="97" fill="#fbbf24" stroke="#78350f" stroke-width="3"/>
      ${slices}
      ${pegs}
    </svg>`;
}

function svgJokenpoHand(choice, who) {
  const main = who === "user" ? "#22d3ee" : "#c084fc";
  const dark = who === "user" ? "#083344" : "#3b0764";
  const flip = who === "robot" ? "transform:scaleX(-1);" : "";
  if (choice === "paper") {
    return `<svg viewBox="0 0 90 90" width="84" height="84" style="${flip}">
      <rect x="18" y="34" width="38" height="36" rx="12" fill="${main}" stroke="#fff" stroke-width="2.5"/>
      <rect x="22" y="10" width="8" height="28" rx="4" fill="${main}" stroke="#fff" stroke-width="2"/>
      <rect x="33" y="7" width="8" height="31" rx="4" fill="${main}" stroke="#fff" stroke-width="2"/>
      <rect x="44" y="10" width="8" height="28" rx="4" fill="${main}" stroke="#fff" stroke-width="2"/>
      <rect x="54" y="18" width="8" height="24" rx="4" fill="${main}" stroke="#fff" stroke-width="2"/>
      <rect x="52" y="42" width="18" height="9" rx="4.5" fill="${main}" stroke="#fff" stroke-width="2"/>
      <circle cx="37" cy="52" r="7" fill="${dark}"/>
    </svg>`;
  }
  if (choice === "scissors") {
    return `<svg viewBox="0 0 90 90" width="84" height="84" style="${flip}">
      <rect x="20" y="38" width="38" height="34" rx="12" fill="${main}" stroke="#fff" stroke-width="2.5"/>
      <rect x="26" y="8" width="10" height="35" rx="5" transform="rotate(-12 31 25)" fill="${main}" stroke="#fff" stroke-width="2.2"/>
      <rect x="42" y="8" width="10" height="35" rx="5" transform="rotate(12 47 25)" fill="${main}" stroke="#fff" stroke-width="2.2"/>
      <circle cx="39" cy="55" r="7" fill="${dark}"/>
    </svg>`;
  }
  // Rock (punho fechado padrão)
  return `<svg viewBox="0 0 90 90" width="84" height="84" style="${flip}">
    <rect x="18" y="24" width="52" height="44" rx="16" fill="${main}" stroke="#fff" stroke-width="2.8"/>
    <path d="M28 24 V42 M41 24 V42 M54 24 V42" stroke="${dark}" stroke-width="3" stroke-linecap="round"/>
    <rect x="24" y="44" width="28" height="11" rx="5.5" fill="${main}" stroke="#fff" stroke-width="2"/>
  </svg>`;
}

// ============================================================================
// GERENCIAMENTO DE ARENA E PROTEÇÃO ANTI-CONFLITO WEBSOCKET
// ============================================================================
window.getActiveArenaGame = function() {
  return CURRENT_GAME || null;
};

window.notifyGameFocus = function(gameType) {
  try {
    const ws = window.APP_STATE && window.APP_STATE.ws;
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ cmd: "game_focus", game_type: gameType || null }));
    }
  } catch (_) {}
};

async function openGame(gameType, directResume = false) {
  haptic(25);

  // Se for UNO e não for uma continuação explícita, SEMPRE abre o Pop-up Modal para selecionar jogadores!
  if (gameType === "uno" && !directResume) {
    showUnoLobbyModal();
    return;
  }

  CURRENT_GAME = gameType;
  window.notifyGameFocus(gameType);
  document.getElementById("games-hub-view").style.display = "none";
  document.getElementById("game-arena-view").style.display = "block";
  document.getElementById("arena-title").textContent = GAME_TITLES[gameType] || "Jogo";

  const speechCard = document.getElementById("arena-speech-card");
  if (speechCard) speechCard.style.display = (gameType === "ai_rpg" || gameType === "pixel_house") ? "none" : "flex";

  const arenaBody = document.getElementById("arena-body");
  if (arenaBody) arenaBody.innerHTML = "";

  if (gameType === "pixel_house") {
    await openPixelHouseArena();
    return;
  }

  if (gameType === "ai_rpg") {
    await openAiRpgArena();
    return;
  }

  const existing = window.APP_STATE.activeGames[gameType];
  if (existing && existing.status !== "finished") {
    const seq = existing.action_seq || 0;
    LAST_ANIMATED_SEQ[gameType] = seq;
    QUEUED_MAX_SEQ[gameType] = seq;
    renderGameArena(gameType, existing);
    scheduleRobotTurnIfNeeded(gameType, existing);
  } else {
    await startFreshGame(gameType);
  }
}

function closeGameArena() {
  if (ROBOT_TURN_TIMER) {
    clearTimeout(ROBOT_TURN_TIMER);
    ROBOT_TURN_TIMER = null;
  }
  if (typeof stopPixelHouseLoop === "function") {
    stopPixelHouseLoop();
  }
  GAME_ANIM_QUEUE.length = 0;
  CURRENT_GAME = null;
  window.notifyGameFocus(null);
  const speechCard = document.getElementById("arena-speech-card");
  if (speechCard) speechCard.style.display = "flex";
  const arenaBody = document.getElementById("arena-body");
  if (arenaBody) arenaBody.innerHTML = "";
  document.getElementById("game-arena-view").style.display = "none";
  document.getElementById("games-hub-view").style.display = "block";
}

window.ACTIVE_SENT_INVITE = null;
window.PENDING_INCOMING_INVITE = null;
window.INVITE_COUNTDOWN_TIMER = null;

// ============================================================================
// POP-UP MODAL FLUTUANTE DE SELEÇÃO DE JOGADORES DO UNO
// ============================================================================
window.showUnoLobbyModal = async function() {
  haptic(25);
  let overlay = document.getElementById("uno-modal-overlay");
  if (!overlay) {
    overlay = document.createElement("div");
    overlay.id = "uno-modal-overlay";
    overlay.className = "uno-modal-overlay";
    document.body.appendChild(overlay);
  }

  overlay.innerHTML = `
    <div class="uno-modal-card">
      <button class="uno-modal-close-btn" onclick="closeUnoLobbyModal()">✕</button>
      <div style="font-size:2.6rem;margin-bottom:6px;">🃏</div>
      <h3 style="font-weight:900;font-size:1.25rem;margin-bottom:4px;color:#f8fafc;">Jogar UNO</h3>
      <p style="color:#94a3b8;font-size:0.82rem;margin-bottom:16px;">Verificando quem está online no momento...</p>
      <div style="padding:20px 0;">
        <span class="spinner" style="display:inline-block;width:32px;height:32px;border:3px solid rgba(255,255,255,0.15);border-top-color:var(--cyan);border-radius:50%;animation:spin 0.8s linear infinite;"></span>
      </div>
    </div>
  `;
  overlay.style.display = "flex";

  let users = [];
  try {
    const res = await apiGet("/api/app/users/online");
    if (res && res.success && res.users) {
      users = res.users;
    }
  } catch (err) {
    console.warn("Falha ao buscar usuários online:", err);
  }

  renderUnoLobbyModalContent(users);
};

window.closeUnoLobbyModal = function() {
  const overlay = document.getElementById("uno-modal-overlay");
  if (overlay) overlay.style.display = "none";
};

window.renderUnoLobbyModalContent = function(users) {
  const overlay = document.getElementById("uno-modal-overlay");
  if (!overlay) return;

  const existing = window.APP_STATE.activeGames && window.APP_STATE.activeGames["uno"];
  const hasActiveGame = existing && existing.status !== "finished";

  let continueBtnHtml = "";
  if (hasActiveGame) {
    const pNames = (existing.players || []).map(p => p.name).join(", ");
    continueBtnHtml = `
      <div onclick="resumeExistingUnoGame()" style="display:flex;align-items:center;justify-content:space-between;padding:12px 14px;background:rgba(16,185,129,0.15);border:1px solid rgba(16,185,129,0.5);border-radius:14px;cursor:pointer;margin-bottom:12px;text-align:left;transition:all 0.2s;">
        <div style="display:flex;align-items:center;gap:10px;">
          <div style="font-size:1.4rem;">↩️</div>
          <div>
            <div style="font-weight:800;font-size:0.88rem;color:#34d399;">Continuar Partida em Andamento</div>
            <div style="font-size:0.74rem;color:#94a3b8;">Jogadores: ${pNames || "Você e Robô"}</div>
          </div>
        </div>
        <span class="badge" style="background:rgba(16,185,129,0.25);color:#34d399;border:1px solid rgba(16,185,129,0.5);font-size:0.7rem;padding:4px 8px;">Voltar</span>
      </div>
    `;
  }

  let optionsHtml = `
    <!-- Opção 1: Duelo 1 vs 1 -->
    <div onclick="startUno1v1Game()" style="display:flex;align-items:center;justify-content:space-between;padding:13px 14px;background:rgba(15,23,42,0.85);border:1px solid rgba(51,65,85,0.7);border-radius:14px;cursor:pointer;margin-bottom:12px;text-align:left;transition:all 0.2s;">
      <div style="display:flex;align-items:center;gap:12px;">
        <div style="font-size:1.5rem;background:rgba(34,211,238,0.15);width:42px;height:42px;border-radius:12px;display:flex;align-items:center;justify-content:center;">🤖</div>
        <div>
          <div style="font-weight:800;font-size:0.9rem;color:#f8fafc;">Duelo 1 vs 1</div>
          <div style="font-size:0.75rem;color:#94a3b8;">Você contra o Luquinhas</div>
        </div>
      </div>
      <button class="btn btn-cyan btn-sm" style="font-size:0.72rem;padding:6px 12px;font-weight:800;">Jogar ⚡</button>
    </div>
  `;

  let usersListHtml = "";
  if (users && users.length > 0) {
    users.forEach(u => {
      const isOnline = Boolean(u.online);
      const uName = u.name || u.speaker_name || u.username;
      usersListHtml += `
        <div id="uno-user-row-${u.id}" style="display:flex;align-items:center;justify-content:space-between;padding:12px 14px;background:rgba(15,23,42,0.75);border:1px solid ${isOnline ? 'rgba(16,185,129,0.5)' : 'rgba(51,65,85,0.5)'};border-radius:14px;margin-bottom:8px;text-align:left;">
          <div style="display:flex;align-items:center;gap:10px;">
            <div style="font-size:1.4rem;background:${isOnline ? 'rgba(16,185,129,0.15)' : 'rgba(51,65,85,0.2)'};width:40px;height:40px;border-radius:10px;display:flex;align-items:center;justify-content:center;">
              ${isOnline ? '👤' : '💤'}
            </div>
            <div>
              <div style="display:flex;align-items:center;gap:6px;">
                <span style="font-weight:800;font-size:0.88rem;color:#f8fafc;">${uName}</span>
                <span class="badge uno-user-online-badge ${isOnline ? 'badge-online' : 'badge-offline'}">
                  ${isOnline ? '🟢 Online' : '⚪ Offline'}
                </span>
              </div>
              <div style="font-size:0.73rem;color:#94a3b8;">
                ${isOnline ? 'Pronto para receber convite no app' : 'Offline no momento'}
              </div>
            </div>
          </div>
          <div>
            <button class="btn btn-sm ${isOnline ? 'btn-green uno-user-invite-btn' : 'btn-ghost uno-user-invite-btn'}"
                    style="font-size:0.75rem;padding:6px 12px;font-weight:800;"
                    ${isOnline ? `onclick="sendUnoInvite('${u.id}', '${uName}')"` : 'disabled'}>
              ${isOnline ? 'Convidar 📨' : 'Offline'}
            </button>
          </div>
        </div>
      `;
    });
  } else {
    usersListHtml = `
      <div style="color:#94a3b8;font-size:0.8rem;padding:12px 0;">
        Nenhum outro usuário cadastrado no momento.
      </div>
    `;
  }

  overlay.innerHTML = `
    <div class="uno-modal-card">
      <button class="uno-modal-close-btn" onclick="closeUnoLobbyModal()">✕</button>
      <div style="font-size:2.4rem;margin-bottom:4px;">🃏</div>
      <h3 style="font-weight:900;font-size:1.2rem;margin-bottom:4px;color:#f8fafc;">Escolha o Modo do UNO</h3>
      <p style="color:#94a3b8;font-size:0.8rem;margin-bottom:16px;">Jogue 1 vs 1 ou convide alguém conectado para jogar de 3 com o robô:</p>

      ${continueBtnHtml}
      ${optionsHtml}

      <div style="margin:16px 0 8px 0;display:flex;justify-content:space-between;align-items:center;">
        <div style="font-size:0.74rem;font-weight:800;color:#94a3b8;letter-spacing:0.04em;">JOGADORES PARA PARTIDA DE 3 COM O ROBÔ</div>
        <button class="btn btn-ghost btn-sm" style="font-size:0.7rem;padding:2px 6px;" onclick="showUnoLobbyModal()">🔄 Atualizar</button>
      </div>

      <div class="uno-mode-list">
        ${usersListHtml}
      </div>
    </div>
  `;
};

window.resumeExistingUnoGame = function() {
  closeUnoLobbyModal();
  openGame("uno", true);
};

window.startUno1v1Game = async function() {
  closeUnoLobbyModal();
  CURRENT_GAME = "uno";
  window.notifyGameFocus("uno");
  document.getElementById("games-hub-view").style.display = "none";
  document.getElementById("game-arena-view").style.display = "block";
  document.getElementById("arena-title").textContent = GAME_TITLES["uno"] || "UNO";
  await startFreshGame("uno");
};

window.sendUnoInvite = async function(guestId, guestName) {
  if (BUSY_ACTION) return;
  haptic(25);

  const overlay = document.getElementById("uno-modal-overlay");
  if (overlay) {
    overlay.innerHTML = `
      <div class="uno-modal-card" style="border-color:var(--cyan);box-shadow:0 0 35px rgba(34,211,238,0.3);">
        <button class="uno-modal-close-btn" onclick="cancelUnoInvite()">✕</button>
        <div class="spinner" style="width:38px;height:38px;border:3px solid rgba(255,255,255,0.15);border-top-color:var(--cyan);border-radius:50%;margin:0 auto 16px auto;animation:spin 0.8s linear infinite;"></div>
        <h3 style="font-weight:900;margin-bottom:6px;color:#f8fafc;">Convite Enviado!</h3>
        <p style="color:#cbd5e1;font-size:0.88rem;margin-bottom:12px;line-height:1.4;">
          Aguardando <strong>${guestName}</strong> aceitar no aparelho dele...
        </p>
        <div id="uno-invite-timer" style="font-size:0.84rem;color:var(--cyan);font-weight:800;margin-bottom:20px;">
          ⏱️ Aguardando resposta (30s)
        </div>
        <button class="btn btn-ghost btn-sm" onclick="cancelUnoInvite()">Cancelar Convite ✕</button>
      </div>
    `;
    overlay.style.display = "flex";
  }

  try {
    const res = await apiPost("/api/app/game/invite/send", {
      game_type: "uno",
      invited_user_id: guestId
    });

    if (!res.success) {
      showToast("❌ " + (res.error || "Erro ao enviar convite."));
      showUnoLobbyModal();
      return;
    }

    window.ACTIVE_SENT_INVITE = res.invite.invite_id;
    let remaining = 30;
    clearInterval(window.INVITE_COUNTDOWN_TIMER);
    window.INVITE_COUNTDOWN_TIMER = setInterval(() => {
      remaining--;
      const el = document.getElementById("uno-invite-timer");
      if (el) el.textContent = `⏱️ Aguardando resposta (${remaining}s)`;
      if (remaining <= 0) {
        clearInterval(window.INVITE_COUNTDOWN_TIMER);
        window.cancelUnoInvite(true);
      }
    }, 1000);

  } catch (err) {
    showToast("Erro ao conectar com o servidor.");
    showUnoLobbyModal();
  }
};

window.cancelUnoInvite = async function(isTimeout = false) {
  clearInterval(window.INVITE_COUNTDOWN_TIMER);
  const inviteId = window.ACTIVE_SENT_INVITE;
  window.ACTIVE_SENT_INVITE = null;

  if (inviteId) {
    try {
      await apiPost("/api/app/game/invite/cancel", { invite_id: inviteId });
    } catch (_) {}
  }

  if (isTimeout) {
    showToast("⏰ O tempo limite expirou. O convidado não respondeu.");
  } else {
    showToast("Convite cancelado.");
  }
  showUnoLobbyModal();
};

window.onGameInviteReceived = function(invite) {
  const myId = getMyUserId();
  if (invite.guest_id !== myId) return;

  window.PENDING_INCOMING_INVITE = invite.invite_id;
  haptic(60);
  if (typeof GameSFX !== "undefined" && GameSFX.unoAlert) GameSFX.unoAlert();

  let overlay = document.getElementById("game-invite-overlay");
  if (!overlay) {
    overlay = document.createElement("div");
    overlay.id = "game-invite-overlay";
    overlay.className = "game-invite-overlay";
    document.body.appendChild(overlay);
  }

  overlay.innerHTML = `
    <div class="game-invite-modal">
      <div class="game-invite-top-icon">🃏</div>
      <div class="game-invite-badge">CONVITE DE UNO!</div>
      <h3 style="margin-bottom:6px;font-size:1.2rem;font-weight:900;">Bora jogar UNO?</h3>
      <p style="color:#cbd5e1;font-size:0.88rem;margin-bottom:18px;line-height:1.45;">
        <strong>${invite.host_name}</strong> convidou você para uma partida com o <strong>Luquinhas</strong>!
      </p>
      <div style="display:flex;flex-direction:column;gap:8px;">
        <button class="btn btn-cyan" style="font-weight:800;padding:12px;font-size:0.95rem;" onclick="respondGameInvite('${invite.invite_id}', 'accept')">
          Aceitar e Entrar no Jogo 🎮
        </button>
        <button class="btn btn-ghost btn-sm" onclick="respondGameInvite('${invite.invite_id}', 'decline')">
          Agora não, valeu ✕
        </button>
      </div>
    </div>
  `;
  overlay.style.display = "flex";
};

window.respondGameInvite = async function(inviteId, action) {
  const overlay = document.getElementById("game-invite-overlay");
  if (overlay) overlay.style.display = "none";
  window.PENDING_INCOMING_INVITE = null;

  haptic(25);
  try {
    const res = await apiPost("/api/app/game/invite/respond", {
      invite_id: inviteId,
      action: action
    });
    if (action === "accept" && res.success) {
      showToast("🎮 Entrando na partida de UNO...");
      if (res.game) {
        window.APP_STATE.activeGames["uno"] = res.game;
      }
      if (typeof switchTab === "function") switchTab("games");
      openGame("uno", true);
    }
  } catch (err) {
    console.warn("Erro ao responder convite:", err);
  }
};

window.onGameInviteAccepted = function(invite, gameType) {
  if (window.ACTIVE_SENT_INVITE === invite.invite_id) {
    clearInterval(window.INVITE_COUNTDOWN_TIMER);
    window.ACTIVE_SENT_INVITE = null;
    closeUnoLobbyModal();
    showToast(`🎉 ${invite.guest_name} aceitou o convite! Iniciando partida...`);
    openGame(gameType, true);
  }
};

window.onGameInviteDeclined = function(invite) {
  if (window.ACTIVE_SENT_INVITE === invite.invite_id) {
    clearInterval(window.INVITE_COUNTDOWN_TIMER);
    window.ACTIVE_SENT_INVITE = null;
    const overlay = document.getElementById("uno-modal-overlay");
    if (overlay) {
      overlay.innerHTML = `
        <div class="uno-modal-card">
          <button class="uno-modal-close-btn" onclick="closeUnoLobbyModal()">✕</button>
          <div style="font-size:2.4rem;margin-bottom:8px;">❌</div>
          <h4 style="font-weight:900;margin-bottom:6px;color:#f8fafc;">Convite Recusado</h4>
          <p style="color:#cbd5e1;font-size:0.88rem;margin-bottom:16px;">
            <strong>${invite.guest_name}</strong> não pôde jogar neste momento.
          </p>
          <button class="btn btn-cyan btn-sm" onclick="showUnoLobbyModal()">Escolher Outro Modo</button>
        </div>
      `;
    }
  }
};

window.onGameInviteCanceled = function(invite) {
  if (window.PENDING_INCOMING_INVITE === invite.invite_id) {
    const overlay = document.getElementById("game-invite-overlay");
    if (overlay) overlay.style.display = "none";
    window.PENDING_INCOMING_INVITE = null;
    showToast("ℹ️ O convite de jogo foi cancelado pelo anfitrião.");
  }
};

window.onUserPresenceChanged = function(userId, isOnline) {
  const row = document.getElementById(`uno-user-row-${userId}`);
  if (row) {
    const badge = row.querySelector(".uno-user-online-badge");
    const btn = row.querySelector(".uno-user-invite-btn");
    if (badge) {
      badge.className = `badge uno-user-online-badge ${isOnline ? 'badge-online' : 'badge-offline'}`;
      badge.innerHTML = isOnline ? "🟢 Online" : "⚪ Offline";
    }
    if (btn) {
      btn.disabled = !isOnline;
      btn.className = `btn btn-sm ${isOnline ? 'btn-green uno-user-invite-btn' : 'btn-ghost uno-user-invite-btn'}`;
      btn.textContent = isOnline ? "Convidar 📨" : "Offline";
    }
  }
};

async function restartCurrentGame() {
  if (!CURRENT_GAME || BUSY_ACTION) return;
  if (CURRENT_GAME === "pixel_house") {
    await refreshPixelHouseThought();
    return;
  }
  if (CURRENT_GAME === "ai_rpg") {
    openRpgHubCreator();
    return;
  }
  if (CURRENT_GAME === "uno") {
    const existing = window.APP_STATE.activeGames["uno"];
    const myId = getMyUserId();
    const guestPlayer = existing && existing.players && existing.players.find(p => p.id !== "robot" && p.id !== myId);
    if (guestPlayer) {
      await startFreshGame("uno", guestPlayer.id);
      return;
    }
  }
  await startFreshGame(CURRENT_GAME);
}

async function startFreshGame(gameType, invitedUserId = null) {
  if (ROBOT_TURN_TIMER) {
    clearTimeout(ROBOT_TURN_TIMER);
    ROBOT_TURN_TIMER = null;
  }
  const body = document.getElementById("arena-body");
  body.innerHTML = `<div class="card" style="text-align:center;padding:28px;">🎲 Preparando tabuleiro ilustrado com o robô...</div>`;
  const payload = { game_type: gameType };
  if (invitedUserId) {
    payload.invited_user_id = invitedUserId;
  }
  const res = await apiPost("/api/app/game/start", payload);
  if (res.success && res.game) {
    window.APP_STATE.activeGames[gameType] = res.game;
    const initSeq = res.game.action_seq || 0;
    LAST_ANIMATED_SEQ[gameType] = initSeq;
    QUEUED_MAX_SEQ[gameType] = initSeq;
    GAME_ANIM_QUEUE.length = 0;
    if (res.speech) {
      setRobotSpeaking(true, Math.min(4800, Math.max(2200, res.speech.length * 65 + 1000)));
    }
    renderGameArena(gameType, res.game);
    scheduleRobotTurnIfNeeded(gameType, res.game);
  }
}

const GAME_ANIM_QUEUE = [];
let ANIM_QUEUE_PROMISE = null;

function enqueueGameTransition(gameType, prevState, nextState) {
  if (!nextState) return Promise.resolve();
  const newSeq = nextState.action_seq || 0;

  if (CURRENT_GAME !== gameType) {
    LAST_ANIMATED_SEQ[gameType] = Math.max(LAST_ANIMATED_SEQ[gameType] || 0, newSeq);
    QUEUED_MAX_SEQ[gameType] = Math.max(QUEUED_MAX_SEQ[gameType] || 0, newSeq);
    return Promise.resolve();
  }

  // Evita duplicar ou cortar animações quando o pacote WS e a resposta HTTP da mesma jogada chegam juntos
  if (newSeq <= (QUEUED_MAX_SEQ[gameType] || 0)) {
    return ANIM_QUEUE_PROMISE || Promise.resolve();
  }

  QUEUED_MAX_SEQ[gameType] = newSeq;

  GAME_ANIM_QUEUE.push(async () => {
    if (CURRENT_GAME !== gameType) return;
    IS_ANIMATING = true;
    try {
      LAST_ANIMATED_SEQ[gameType] = newSeq;
      await playTurnAnimation(gameType, prevState, nextState);
      if (CURRENT_GAME === gameType) {
        renderGameArena(gameType, nextState);
      }
    } catch (err) {
      console.error("[GameEngine] Erro ao executar animação do turno:", err);
      if (CURRENT_GAME === gameType) {
        renderGameArena(gameType, nextState);
      }
    } finally {
      IS_ANIMATING = false;
    }
  });

  if (!ANIM_QUEUE_PROMISE) {
    ANIM_QUEUE_PROMISE = (async () => {
      try {
        while (GAME_ANIM_QUEUE.length > 0) {
          const task = GAME_ANIM_QUEUE.shift();
          await task();
          // Pausa visual entre duas jogadas encadeadas (ex: Bloqueio seguido da 2ª carta do robô)
          if (GAME_ANIM_QUEUE.length > 0) {
            await sleep(340);
          }
        }
      } finally {
        ANIM_QUEUE_PROMISE = null;
        if (CURRENT_GAME && window.APP_STATE.activeGames[CURRENT_GAME]) {
          scheduleRobotTurnIfNeeded(CURRENT_GAME, window.APP_STATE.activeGames[CURRENT_GAME]);
        }
      }
    })();
  }

  return ANIM_QUEUE_PROMISE;
}

async function sendGameAction(gameType, action, payload = {}) {
  if (action !== "call_uno") {
    if (BUSY_ACTION || IS_ANIMATING) return;
    if (window.IS_ROBOT_SPEAKING && action !== "robot_turn") {
      showToast("🗣️ Aguarde o robô terminar de falar...");
      return;
    }
  }
  const isParallelCallUno = (action === "call_uno" && (BUSY_ACTION || IS_ANIMATING));
  if (!isParallelCallUno) {
    BUSY_ACTION = true;
  }
  if (ROBOT_TURN_TIMER && !isParallelCallUno) {
    clearTimeout(ROBOT_TURN_TIMER);
    ROBOT_TURN_TIMER = null;
  }
  haptic(25);

  const prevState = window.APP_STATE.activeGames[gameType]
    ? JSON.parse(JSON.stringify(window.APP_STATE.activeGames[gameType]))
    : null;

  try {
    const res = await apiPost("/api/app/game/action", {
      game_type: gameType,
      action,
      payload,
    });
    if (res && res.success && res.game) {
      const curActive = window.APP_STATE.activeGames[gameType];
      if (!curActive || (res.game.action_seq || 0) >= (curActive.action_seq || 0)) {
        window.APP_STATE.activeGames[gameType] = res.game;
      }
      if (res.speech) {
        setRobotSpeaking(true, Math.min(5500, Math.max(2200, res.speech.length * 65 + 1200)));
      }
      await enqueueGameTransition(gameType, prevState, res.game);
    }
    return res;
  } finally {
    if (!isParallelCallUno) {
      BUSY_ACTION = false;
    }
    if (CURRENT_GAME && !IS_ANIMATING && !ANIM_QUEUE_PROMISE && window.APP_STATE.activeGames[CURRENT_GAME]) {
      scheduleRobotTurnIfNeeded(CURRENT_GAME, window.APP_STATE.activeGames[CURRENT_GAME]);
    }
  }
}

window.onServerGameUpdate = async (gameType, gameState, prevState = null) => {
  if (!gameState) return;
  if (CURRENT_GAME !== gameType) {
    const s = gameState.action_seq || 0;
    LAST_ANIMATED_SEQ[gameType] = Math.max(LAST_ANIMATED_SEQ[gameType] || 0, s);
    QUEUED_MAX_SEQ[gameType] = Math.max(QUEUED_MAX_SEQ[gameType] || 0, s);
    return;
  }
  const newSeq = gameState.action_seq || 0;
  if (newSeq <= (QUEUED_MAX_SEQ[gameType] || 0)) {
    if (!IS_ANIMATING && !BUSY_ACTION && !ANIM_QUEUE_PROMISE) {
      renderGameArena(gameType, gameState);
    }
    return;
  }
  if (gameType === "uno") {
    const evt = gameState.last_event || gameState.last_action;
    const myId = getMyUserId();
    if (evt && evt.action === "call_uno" && (evt.player === "user" || evt.player === myId)) {
      LAST_ANIMATED_SEQ["uno"] = Math.max(LAST_ANIMATED_SEQ["uno"] || 0, newSeq);
      QUEUED_MAX_SEQ["uno"] = Math.max(QUEUED_MAX_SEQ["uno"] || 0, newSeq);
      const pulseBtn = document.querySelector(".btn-uno-pulse");
      if (pulseBtn) {
        pulseBtn.outerHTML = `<button class="btn btn-uno-called" disabled>✅ UNO GRITADO!</button>`;
      }
      return;
    }
  }
  await enqueueGameTransition(gameType, prevState, gameState);
};

window.onPhoneShake = () => {
  if (window.APP_STATE.currentTab !== "games" || !CURRENT_GAME || BUSY_ACTION || IS_ANIMATING) return;
  const g = window.APP_STATE.activeGames[CURRENT_GAME];
  if (!g || g.status === "finished") return;

  if (CURRENT_GAME === "snakes_ladders" && g.turn === "user") {
    showToast("📱 Celular agitado! Rolando dado...");
    sendGameAction("snakes_ladders", "roll");
  } else if (CURRENT_GAME === "monopoly" && g.turn === "user" && g.phase === "await_roll") {
    showToast("📱 Celular agitado! Rolando os 2 dados...");
    sendGameAction("monopoly", "roll");
  } else if (CURRENT_GAME === "life" && g.turn === "user" && g.phase === "spin") {
    showToast("📱 Celular agitado! Girando a roleta...");
    sendGameAction("life", "spin");
  }
};

function scheduleRobotTurnIfNeeded(gameType, state) {
  if (ROBOT_TURN_TIMER) {
    clearTimeout(ROBOT_TURN_TIMER);
    ROBOT_TURN_TIMER = null;
  }
  if (!state || state.status === "finished") return;

  const isRobotTurn =
    (gameType === "snakes_ladders" && state.turn === "robot") ||
    (gameType === "monopoly" && state.turn === "robot" && state.phase === "robot_turn") ||
    (gameType === "life" && state.turn === "robot" && state.phase === "robot_turn") ||
    (gameType === "uno" && state.turn === "robot");

  if (!isRobotTurn) return;

  // Se for UNO de 3 jogadores, apenas o primeiro jogador humano ATIVO (não finalizado) agenda a jogada do robô
  if (gameType === "uno" && state.players && state.players.length === 3) {
    const finished = state.finished_players || [];
    const activeHuman = state.players.find(p => p.type === "human" && !finished.includes(p.id));
    const driverId = activeHuman ? activeHuman.id : state.players[0].id;
    const myId = getMyUserId();
    if (driverId !== myId) return;
  }

  // Se o robô ainda estiver falando ou ocupado com animação, NÃO descarta: tenta novamente em 400ms!
  if (window.IS_ROBOT_SPEAKING || IS_ANIMATING || BUSY_ACTION) {
    ROBOT_TURN_TIMER = setTimeout(() => {
      if (CURRENT_GAME === gameType) {
        scheduleRobotTurnIfNeeded(gameType, window.APP_STATE.activeGames[gameType] || state);
      }
    }, 400);
    return;
  }

  // Liberado: aguarda 650ms de pausa natural e joga enviando o expected_seq atual
  ROBOT_TURN_TIMER = setTimeout(() => {
    const curSt = window.APP_STATE.activeGames[gameType] || state;
    if (CURRENT_GAME === gameType && !BUSY_ACTION && !IS_ANIMATING && !ANIM_QUEUE_PROMISE && !window.IS_ROBOT_SPEAKING) {
      sendGameAction(gameType, "robot_turn", { expected_seq: (curSt && curSt.action_seq) || 0 });
    } else if (CURRENT_GAME === gameType) {
      scheduleRobotTurnIfNeeded(gameType, curSt);
    }
  }, 650);
}

// ============================================================================
// UTILITÁRIOS DE COORDENADAS E EFEITOS FLUTUANTES NO TABULEIRO
// ============================================================================
function getCellCenter(stageEl, cellEl) {
  if (!stageEl || !cellEl) return { x: 0, y: 0 };

  // Método primário: offset traversal direto no DOM (robusto contra scroll, zoom e reflow)
  let offX = cellEl.offsetLeft + (cellEl.offsetWidth / 2);
  let offY = cellEl.offsetTop + (cellEl.offsetHeight / 2);
  let parent = cellEl.offsetParent;
  let foundStage = false;

  while (parent) {
    if (parent === stageEl) {
      foundStage = true;
      break;
    }
    offX += parent.offsetLeft;
    offY += parent.offsetTop;
    parent = parent.offsetParent;
  }

  if (foundStage && offX > 0 && offY > 0) {
    return { x: offX, y: offY };
  }

  // Fallback: getBoundingClientRect caso offsetParent não alcance stageEl
  const sr = stageEl.getBoundingClientRect();
  const cr = cellEl.getBoundingClientRect();
  const bLeft = stageEl.clientLeft || 0;
  const bTop = stageEl.clientTop || 0;
  return {
    x: cr.left - sr.left - bLeft + cr.width / 2,
    y: cr.top - sr.top - bTop + cr.height / 2,
  };
}

function spawnBoardPop(stageEl, cellEl, text, cls = "gold") {
  if (!stageEl || !cellEl || !text) return;
  const pt = getCellCenter(stageEl, cellEl);
  const pop = document.createElement("div");
  pop.className = `board-float-pop ${cls}`;
  pop.textContent = text;
  pop.style.left = `${pt.x}px`;
  pop.style.top = `${pt.y}px`;
  stageEl.appendChild(pop);
  setTimeout(() => pop.remove(), 1300);
}

function positionBoardPawns(stageId, cellAttr, uPos, rPos, uId, rId, instant = false) {
  const stage = document.getElementById(stageId);
  const uEl = document.getElementById(uId);
  const rEl = document.getElementById(rId);
  if (!stage) return;

  const sr = stage.getBoundingClientRect();
  if (!sr.width || !sr.height) return;

  uPos = (uPos !== undefined && uPos !== null) ? Number(uPos) : 0;
  rPos = (rPos !== undefined && rPos !== null) ? Number(rPos) : 0;

  const same = uPos === rPos;
  const uCell = stage.querySelector(`[${cellAttr}="${uPos}"]`);
  const rCell = stage.querySelector(`[${cellAttr}="${rPos}"]`);

  if (uEl && uCell) {
    const p = getCellCenter(stage, uCell);
    const targetX = Math.round(p.x + (same ? -8 : 0));
    const targetY = Math.round(p.y + (same ? -3 : 0));
    const isFirstTime = instant || !uEl.dataset.initialized;
    if (isFirstTime) {
      uEl.classList.add("pawn-instant");
    }
    uEl.style.left = "0px";
    uEl.style.top = "0px";
    uEl.style.setProperty("--px", `${targetX}px`);
    uEl.style.setProperty("--py", `${targetY}px`);
    uEl.style.transform = `translate3d(${targetX}px, ${targetY}px, 0) translate(-50%, -62%)`;
    if (isFirstTime) {
      void uEl.offsetWidth;
      uEl.classList.remove("pawn-instant");
      uEl.dataset.initialized = "1";
    }
  }
  if (rEl && rCell) {
    const p = getCellCenter(stage, rCell);
    const targetX = Math.round(p.x + (same ? 8 : 0));
    const targetY = Math.round(p.y + (same ? 4 : 0));
    const isFirstTime = instant || !rEl.dataset.initialized;
    if (isFirstTime) {
      rEl.classList.add("pawn-instant");
    }
    rEl.style.left = "0px";
    rEl.style.top = "0px";
    rEl.style.setProperty("--px", `${targetX}px`);
    rEl.style.setProperty("--py", `${targetY}px`);
    rEl.style.transform = `translate3d(${targetX}px, ${targetY}px, 0) translate(-50%, -62%)`;
    if (isFirstTime) {
      void rEl.offsetWidth;
      rEl.classList.remove("pawn-instant");
      rEl.dataset.initialized = "1";
    }
  }
}

window.addEventListener("resize", () => {
  if (!CURRENT_GAME || IS_ANIMATING) return;
  const st = window.APP_STATE.activeGames[CURRENT_GAME];
  if (!st) return;
  renderGameArena(CURRENT_GAME, st);
  if (CURRENT_GAME === "snakes_ladders") {
    const ladders = (st.board_meta && st.board_meta.ladders) || {};
    const slides = (st.board_meta && st.board_meta.slides) || {};
    drawSnakesAndLaddersLines(ladders, slides);
    positionBoardPawns("sl-stage", "data-sl-cell", st.user_pos, st.robot_pos, "sl-pawn-user", "sl-pawn-robot", true);
  } else if (CURRENT_GAME === "monopoly") {
    positionBoardPawns("mono-stage", "data-mono-cell", st.user_pos, st.robot_pos, "mono-pawn-user", "mono-pawn-robot", true);
  } else if (CURRENT_GAME === "life" && st.user && st.robot) {
    drawLifeRoadHighwaySVG();
    positionLifeCars(st.user.pos, st.robot.pos, st.user, st.robot, true);
  }
});

// ============================================================================
// ROTEADOR DE RENDERIZAÇÃO E COREOGRAFIA DE TURNO
// ============================================================================
function renderGameArena(gameType, state) {
  const container = document.getElementById("arena-body");
  if (!container || !state) return;

  if (gameType === "snakes_ladders") renderSnakesLadders(container, state);
  else if (gameType === "monopoly") renderMonopoly(container, state);
  else if (gameType === "life") renderLife(container, state);
  else if (gameType === "jokenpo") renderJokenpo(container, state);
  else if (gameType === "treasure") renderTreasure(container, state);
  else if (gameType === "oracle") renderOracle(container, state);
  else if (gameType === "uno") renderUno(container, state);
  else if (gameType === "millionaire") renderMillionaire(container, state);
}

async function playTurnAnimation(gameType, prevState, nextState) {
  if (gameType === "millionaire") {
    // Show do Milhão atualiza com resposta imediata e fala do robô
    return;
  }
  if (gameType === "uno") {
    const container = document.getElementById("arena-body");
    if (container) await animateUnoTurn(container, prevState, nextState);
    return;
  }
  const evt = nextState && nextState.last_event;
  if (!evt) return;
  const container = document.getElementById("arena-body");
  if (!container) return;

  if (gameType === "snakes_ladders") {
    await animateSnakesLaddersTurn(container, prevState, nextState, evt);
  } else if (gameType === "monopoly") {
    await animateMonopolyTurn(container, prevState, nextState, evt);
  } else if (gameType === "life") {
    await animateLifeTurn(container, prevState, nextState, evt);
  } else if (gameType === "jokenpo") {
    await animateJokenpoTurn(container, prevState, nextState, evt);
  } else if (gameType === "treasure") {
    await animateTreasureTurn(container, prevState, nextState, evt);
  } else if (gameType === "oracle") {
    await animateOracleTurn(container, prevState, nextState, evt);
  }
}

// ============================================================================
// 1. ESCADAS E ESCORREGADORES (ESCADAS E TOBOGÃS REAIS EM SVG + CAMINHADA)
// ============================================================================
function renderSnakesLadders(container, st, overridePos = null) {
  const ladders = (st.board_meta && st.board_meta.ladders) || {};
  const slides = (st.board_meta && st.board_meta.slides) || {};
  const coins = (st.board_meta && st.board_meta.coins) || {};

  const uPos = overridePos ? overridePos.uPos : st.user_pos;
  const rPos = overridePos ? overridePos.rPos : st.robot_pos;

  const cellsOrder = [];
  for (let r = 5; r >= 0; r--) {
    const rowNums = [];
    for (let c = 1; c <= 6; c++) rowNums.push(r * 6 + c);
    if (r % 2 === 1) rowNums.reverse();
    cellsOrder.push(...rowNums);
  }

  const cellsHtml = cellsOrder
    .map((num, idx) => {
      const rIdx = Math.floor((num - 1) / 6);
      const goingRight = rIdx % 2 === 0;
      const arrow = num === 36 ? "👑" : num % 6 === 0 ? "▲" : goingRight ? "›" : "‹";

      const lTo = ladders[num];
      const sTo = slides[num];
      const cVal = coins[num];
      let cls = "sl-cell" + (idx % 2 === 1 ? " alt" : "");
      let tag = "";
      if (num === 36) {
        cls += " goal";
        tag = "🏁 FIM";
      } else if (lTo) {
        cls += " ladder";
        tag = `🪜↑${lTo}`;
      } else if (sTo) {
        cls += " slide";
        tag = `🎢↓${sTo}`;
      } else if (cVal) {
        cls += " coin";
        tag = `🪙+${cVal}`;
      }

      return `
        <div class="${cls}" data-sl-cell="${num}">
          <div class="sl-num-row"><span>${num}</span><span class="sl-dir-arrow">${arrow}</span></div>
          <span class="sl-tag">${tag}</span>
        </div>`;
    })
    .join("");

  const lr = st.last_roll;
  const dieVal = overridePos && overridePos.dieVal ? overridePos.dieVal : (lr ? lr.die : 6);
  const isRobotDie = overridePos ? overridePos.who === "robot" : (lr && lr.who === "robot");
  const isRolling = Boolean(overridePos && overridePos.rolling);

  const canRoll = (st.turn === "user" && !window.IS_ROBOT_SPEAKING && !overridePos && st.status !== "finished");

  const turnBanner =
    st.status === "finished"
      ? `<div class="turn-banner user-turn"><span>🏆 Partida Finalizada!</span><span>Casa 36</span></div>`
      : window.IS_ROBOT_SPEAKING
      ? `<div class="turn-banner speaking-turn" style="background:rgba(245,158,11,0.18);border-color:#f59e0b;color:#fde047;"><span>🗣️ ROBÔ FALANDO...</span><span>Aguarde a narração</span></div>`
      : st.turn === "user"
      ? `<div class="turn-banner user-turn"><span>🧑 SUA VEZ! Toque no dado no centro</span><span>Meta: Casa 36</span></div>`
      : `<div class="turn-banner robot-turn"><span>🤖 VEZ DO ROBÔ JOGAR...</span><span>Acompanhe no tabuleiro</span></div>`;

  let actionHtml = "";
  if (st.status === "finished" && !overridePos) {
    actionHtml = `
      <div style="text-align:center;padding:8px 0;">
        <h3 style="margin-bottom:8px;">${st.winner === "user" ? "🏆 Você Venceu (+35 🪙)!" : "🤖 Vitória do Robô!"}</h3>
        <button class="btn btn-cyan btn-block" onclick="restartCurrentGame()">🔄 Jogar Revanche</button>
      </div>`;
  } else if (overridePos) {
    actionHtml = `<div style="text-align:center;padding:6px;font-size:0.75rem;color:#67e8f9;font-weight:700;">✨ Movendo peão pelo tabuleiro...</div>`;
  }

  const existingStage = container.querySelector("#sl-stage");
  if (existingStage) {
    const tbEl = container.querySelector(".turn-banner");
    if (tbEl) tbEl.outerHTML = turnBanner;

    const topBar = container.querySelector(".sl-top-bar");
    if (topBar) {
      const chips = topBar.querySelectorAll(".sl-player-chip");
      if (chips[0]) chips[0].innerHTML = `<strong style="color:#67e8f9;">🧑 Você</strong><span>Casa <strong>${uPos}</strong> / 36</span>`;
      if (chips[1]) chips[1].innerHTML = `<strong style="color:#d8b4fe;">🤖 Robô</strong><span>Casa <strong>${rPos}</strong> / 36</span>`;
      const dieSlot = topBar.querySelector("#sl-die-slot");
      if (dieSlot) {
        dieSlot.className = `die-slot-interactive ${canRoll ? 'die-clickable pulse-glow' : ''}`;
        dieSlot.onclick = canRoll ? () => sendGameAction('snakes_ladders','roll') : () => onGameItemClicked('snakes_ladders');
        dieSlot.style.cursor = canRoll ? 'pointer' : 'default';
        dieSlot.innerHTML = `
          ${svgDie3D(dieVal, isRobotDie, isRolling)}
          <div class="die-action-hint">
            ${st.status === "finished" ? "" :
              (window.IS_ROBOT_SPEAKING ? '<span class="badge-speaking">🗣️ Robô falando...</span>' :
              (canRoll ? '<span class="badge-tap-roll">👆 Toque no dado</span>' :
              '<span class="badge-robot-turn">🤖 Minha vez de jogar! (Luquinhas)</span>'))}
          </div>
        `;
      }
    }

    const slGrid = existingStage.querySelector("#sl-grid");
    if (slGrid) slGrid.innerHTML = cellsHtml;

    let actBox = container.querySelector("#sl-action-ctrls");
    if (actBox) actBox.innerHTML = actionHtml;

    const logBox = container.querySelector(".game-log");
    if (logBox) logBox.innerHTML = (st.log || []).map((l) => `<div>${l}</div>`).join("");

    positionBoardPawns("sl-stage", "data-sl-cell", uPos, rPos, "sl-pawn-user", "sl-pawn-robot");
    return;
  }

  container.innerHTML = `
    <div class="card" style="margin-top:0;padding:11px;">
      ${turnBanner}
      <div class="sl-top-bar">
        <div class="sl-player-chip">
          <strong style="color:#67e8f9;">🧑 Você</strong>
          <span>Casa <strong>${uPos}</strong> / 36</span>
        </div>
        <div id="sl-die-slot" class="die-slot-interactive ${canRoll ? 'die-clickable pulse-glow' : ''}" 
             onclick="${canRoll ? "sendGameAction('snakes_ladders','roll')" : "onGameItemClicked('snakes_ladders')"}"
             style="cursor:${canRoll ? 'pointer' : 'default'};">
          ${svgDie3D(dieVal, isRobotDie, isRolling)}
          <div class="die-action-hint">
            ${st.status === "finished" ? "" :
              (window.IS_ROBOT_SPEAKING ? '<span class="badge-speaking">🗣️ Robô falando...</span>' :
              (canRoll ? '<span class="badge-tap-roll">👆 Toque no dado</span>' :
              '<span class="badge-robot-turn">🤖 Minha vez de jogar! (Luquinhas)</span>'))}
          </div>
        </div>
        <div class="sl-player-chip" style="text-align:right;">
          <strong style="color:#d8b4fe;">🤖 Robô</strong>
          <span>Casa <strong>${rPos}</strong> / 36</span>
        </div>
      </div>

      <div class="sl-board-container board-stage-wrap" id="sl-stage">
        <div class="sl-board" id="sl-grid">${cellsHtml}</div>
        <svg class="sl-svg-overlay" id="sl-svg-lines"></svg>
        <div class="pawns-overlay">
          <div class="game-pawn pawn-user" id="sl-pawn-user">${svgPawn("user")}</div>
          <div class="game-pawn pawn-robot" id="sl-pawn-robot">${svgPawn("robot")}</div>
        </div>
      </div>

      <div id="sl-action-ctrls">${actionHtml}</div>
      <div class="game-log">${(st.log || []).map((l) => `<div>${l}</div>`).join("")}</div>
    </div>
  `;

  requestAnimationFrame(() => {
    drawSnakesAndLaddersLines(ladders, slides);
    positionBoardPawns("sl-stage", "data-sl-cell", uPos, rPos, "sl-pawn-user", "sl-pawn-robot", true);
  });
}

function drawSnakesAndLaddersLines(ladders, slides) {
  const svg = document.getElementById("sl-svg-lines");
  const grid = document.getElementById("sl-grid");
  if (!svg || !grid) return;

  const rect = grid.getBoundingClientRect();
  if (!rect.width) return;
  svg.setAttribute("viewBox", `0 0 ${rect.width} ${rect.height}`);

  let content = "";

  // Desenha Escadas de Madeira/Esmeralda com Degraus
  Object.entries(ladders).forEach(([fromStr, toNum]) => {
    const c1 = grid.querySelector(`[data-sl-cell="${fromStr}"]`);
    const c2 = grid.querySelector(`[data-sl-cell="${toNum}"]`);
    if (!c1 || !c2) return;
    const p1 = getCellCenter(grid, c1);
    const p2 = getCellCenter(grid, c2);
    const dx = p2.x - p1.x;
    const dy = p2.y - p1.y;
    const len = Math.hypot(dx, dy) || 1;
    const nx = (-dy / len) * 5.2;
    const ny = (dx / len) * 5.2;

    let rungs = "";
    const steps = Math.max(3, Math.floor(len / 13));
    for (let i = 1; i < steps; i++) {
      const t = i / steps;
      const rx = p1.x + dx * t;
      const ry = p1.y + dy * t;
      rungs += `<line x1="${(rx - nx).toFixed(1)}" y1="${(ry - ny).toFixed(1)}" x2="${(rx + nx).toFixed(1)}" y2="${(ry + ny).toFixed(1)}" stroke="#fde047" stroke-width="2.2" stroke-linecap="round"/>`;
    }

    content += `
      <g opacity="0.88">
        <line x1="${(p1.x - nx).toFixed(1)}" y1="${(p1.y - ny).toFixed(1)}" x2="${(p2.x - nx).toFixed(1)}" y2="${(p2.y - ny).toFixed(1)}" stroke="#064e3b" stroke-width="4.5" stroke-linecap="round"/>
        <line x1="${(p1.x + nx).toFixed(1)}" y1="${(p1.y + ny).toFixed(1)}" x2="${(p2.x + nx).toFixed(1)}" y2="${(p2.y + ny).toFixed(1)}" stroke="#064e3b" stroke-width="4.5" stroke-linecap="round"/>
        ${rungs}
        <line x1="${(p1.x - nx).toFixed(1)}" y1="${(p1.y - ny).toFixed(1)}" x2="${(p2.x - nx).toFixed(1)}" y2="${(p2.y - ny).toFixed(1)}" stroke="#34d399" stroke-width="2.5" stroke-linecap="round"/>
        <line x1="${(p1.x + nx).toFixed(1)}" y1="${(p1.y + ny).toFixed(1)}" x2="${(p2.x + nx).toFixed(1)}" y2="${(p2.y + ny).toFixed(1)}" stroke="#34d399" stroke-width="2.5" stroke-linecap="round"/>
      </g>`;
  });

  // Desenha Escorregadores/Tobogãs Curvos Coloridos
  Object.entries(slides).forEach(([fromStr, toNum]) => {
    const c1 = grid.querySelector(`[data-sl-cell="${fromStr}"]`);
    const c2 = grid.querySelector(`[data-sl-cell="${toNum}"]`);
    if (!c1 || !c2) return;
    const p1 = getCellCenter(grid, c1);
    const p2 = getCellCenter(grid, c2);
    const midY = (p1.y + p2.y) / 2;
    const curveOffset = (parseInt(fromStr, 10) % 2 === 0 ? 1 : -1) * 26;
    const d = `M ${p1.x.toFixed(1)} ${p1.y.toFixed(1)} C ${(p1.x + curveOffset).toFixed(1)} ${midY.toFixed(1)}, ${(p2.x - curveOffset).toFixed(1)} ${midY.toFixed(1)}, ${p2.x.toFixed(1)} ${p2.y.toFixed(1)}`;

    content += `
      <g opacity="0.86">
        <path d="${d}" fill="none" stroke="#881337" stroke-width="8" stroke-linecap="round"/>
        <path d="${d}" fill="none" stroke="#fb7185" stroke-width="4.6" stroke-linecap="round"/>
        <path d="${d}" fill="none" stroke="#ffe4e6" stroke-width="1.4" stroke-dasharray="4 5" stroke-linecap="round"/>
      </g>`;
  });

  svg.innerHTML = content;
}

async function animateSnakesLaddersTurn(container, prevState, nextState, evt) {
  const isRobot = evt.who === "robot";
  let curU = isRobot ? nextState.user_pos : evt.from;
  let curR = isRobot ? evt.from : nextState.robot_pos;

  renderSnakesLadders(container, nextState, { uPos: curU, rPos: curR, dieVal: 1, who: evt.who, rolling: true });
  await sleep(40);

  // 1. Rolagem animada do dado 3D
  const dieSlot = document.getElementById("sl-die-slot");
  for (let i = 0; i < 7; i++) {
    if (dieSlot) dieSlot.innerHTML = svgDie3D(((i * 2) % 6) + 1, isRobot, true);
    GameSFX.diceTick();
    await sleep(95);
  }
  if (dieSlot) dieSlot.innerHTML = svgDie3D(evt.die, isRobot, false);
  await sleep(260);

  const stage = document.getElementById("sl-stage");
  const pawnEl = document.getElementById(isRobot ? "sl-pawn-robot" : "sl-pawn-user");

  // 2. Caminhada passo a passo casa por casa
  for (const stepNum of evt.steps_path || []) {
    if (isRobot) curR = stepNum;
    else curU = stepNum;

    stage?.querySelectorAll(".sl-cell.step-active").forEach((el) => el.classList.remove("step-active"));
    const cellEl = stage?.querySelector(`[data-sl-cell="${stepNum}"]`);
    if (cellEl) cellEl.classList.add("step-active");

    if (pawnEl) {
      pawnEl.classList.remove("hopping");
      void pawnEl.offsetWidth;
      pawnEl.classList.add("hopping");
    }
    positionBoardPawns("sl-stage", "data-sl-cell", curU, curR, "sl-pawn-user", "sl-pawn-robot");
    GameSFX.step(isRobot);
    await sleep(205);
  }

  // 3. Subida na Escada ou Descida no Escorregador!
  if (evt.event === "ladder" && evt.to !== evt.mid) {
    const midCell = stage?.querySelector(`[data-sl-cell="${evt.mid}"]`);
    spawnBoardPop(stage, midCell, `🪜 Subiu p/ ${evt.to}!`, "pos");
    GameSFX.ladder();
    if (pawnEl) pawnEl.classList.add("climbing");
    if (isRobot) curR = evt.to;
    else curU = evt.to;
    positionBoardPawns("sl-stage", "data-sl-cell", curU, curR, "sl-pawn-user", "sl-pawn-robot");
    await sleep(760);
    if (pawnEl) pawnEl.classList.remove("climbing");
  } else if (evt.event === "slide" && evt.to !== evt.mid) {
    const midCell = stage?.querySelector(`[data-sl-cell="${evt.mid}"]`);
    spawnBoardPop(stage, midCell, `🎢 Escorregou p/ ${evt.to}!`, "neg");
    GameSFX.slide();
    if (pawnEl) pawnEl.classList.add("sliding");
    if (isRobot) curR = evt.to;
    else curU = evt.to;
    positionBoardPawns("sl-stage", "data-sl-cell", curU, curR, "sl-pawn-user", "sl-pawn-robot");
    await sleep(800);
    if (pawnEl) pawnEl.classList.remove("sliding");
  } else if (evt.coin_bonus > 0) {
    const midCell = stage?.querySelector(`[data-sl-cell="${evt.mid}"]`);
    spawnBoardPop(stage, midCell, `+${evt.coin_bonus} 🪙`, "gold");
    GameSFX.coin(true);
    await sleep(450);
  } else {
    await sleep(260);
  }
}

// ============================================================================
// 2. BANCO IMOBILIÁRIO (TABULEIRO PERIMETRAL ILUSTRADO + PEÕES PASSO A PASSO)
// ============================================================================
function getMonopolyGridPos(idx) {
  if (idx >= 0 && idx <= 5) return { row: 1, col: idx + 1 };
  if (idx >= 6 && idx <= 9) return { row: idx - 4, col: 6 };
  if (idx >= 10 && idx <= 15) return { row: 6, col: 16 - idx };
  return { row: 21 - idx, col: 1 };
}

function renderMonopoly(container, st, animState = null) {
  const board = st.board || [];
  const props = animState && animState.props ? animState.props : (st.properties || {});
  const uPos = animState ? animState.uPos : st.user_pos;
  const rPos = animState ? animState.rPos : st.robot_pos;
  const uCash = animState ? animState.uCash : st.user_cash;
  const rCash = animState ? animState.rCash : st.robot_cash;

  const userDeeds = Object.entries(props)
    .filter(([, v]) => v.owner === "user")
    .map(([k]) => board[parseInt(k, 10)]);
  const robotDeeds = Object.entries(props)
    .filter(([, v]) => v.owner === "robot")
    .map(([k]) => board[parseInt(k, 10)]);

  const lastEvt = st.last_event;
  const focusIdx = !animState && lastEvt && lastEvt.final_pos !== undefined ? lastEvt.final_pos : -1;

  const perimeterHtml = board
    .map((c) => {
      const pos = getMonopolyGridPos(c.idx);
      const pr = props[String(c.idx)];
      const isCorner = c.idx === 0 || c.idx === 5 || c.idx === 10 || c.idx === 15;
      const isJailCell = c.idx === 5;
      const someoneInJail = isJailCell && (st.robot_jail > 0 || st.user_jail > 0);
      let cls = "mono-cell" + (isCorner ? " corner-cell" : "");
      if (pr && pr.owner === "user") cls += " owned-user";
      if (pr && pr.owner === "robot") cls += " owned-robot";
      if (c.idx === focusIdx) cls += " landed-focus";
      if (someoneInJail) cls += " cell-jail-active";

      const jailOverlayHtml = someoneInJail
        ? `<div class="mono-jail-bars-overlay">
             <svg viewBox="0 0 40 40" width="100%" height="100%">
               <line x1="8" y1="0" x2="8" y2="40" stroke="#f1f5f9" stroke-width="2.6"/>
               <line x1="16" y1="0" x2="16" y2="40" stroke="#f1f5f9" stroke-width="2.6"/>
               <line x1="24" y1="0" x2="24" y2="40" stroke="#f1f5f9" stroke-width="2.6"/>
               <line x1="32" y1="0" x2="32" y2="40" stroke="#f1f5f9" stroke-width="2.6"/>
               <line x1="0" y1="12" x2="40" y2="12" stroke="#94a3b8" stroke-width="2.2"/>
               <line x1="0" y1="28" x2="40" y2="28" stroke="#94a3b8" stroke-width="2.2"/>
             </svg>
             <span class="jail-badge-tag">${st.robot_jail > 0 && st.user_jail > 0 ? "AMBOS" : (st.robot_jail > 0 ? "ROBÔ" : "VOCÊ")}</span>
           </div>`
        : "";

      const cornerFlow = c.idx === 0 ? "➔" : c.idx === 5 ? "↓" : c.idx === 10 ? "←" : c.idx === 15 ? "↑" : "";
      const buildingsSvg = pr && pr.level > 0 ? svgPropertyBuildings(pr.level) : "";

      let footHtml = "";
      if (c.type === "prop") {
        if (!pr) footHtml = `<div class="mono-foot">R$${c.price}</div>`;
        else if (pr.owner === "user") footHtml = `<div class="mono-foot tag-user">SEU</div>`;
        else footHtml = `<div class="mono-foot tag-robot">ROBÔ</div>`;
      } else if (c.type === "tax") {
        footHtml = `<div class="mono-foot" style="color:#fca5a5;">-R$${c.amount}</div>`;
      } else if (isCorner) {
        footHtml = `<div class="mono-foot" style="color:#94a3b8;">${cornerFlow}</div>`;
      }

      return `
        <div class="${cls}" data-mono-cell="${c.idx}" style="grid-row:${pos.row};grid-column:${pos.col};" onclick="inspectMonopolyCell(${c.idx})">
          ${jailOverlayHtml}
          ${c.type === "prop" ? `<div class="mono-color-bar" style="background:${c.color};">${buildingsSvg}</div>` : ""}
          <div class="mono-art">${c.emoji}</div>
          <div class="mono-name">${MONO_ULTRA_SHORT[c.idx] || c.short}</div>
          ${footHtml}
        </div>`;
    })
    .join("");

  const ld = st.last_dice;
  const d1 = animState ? animState.d1 : (ld ? ld.d1 : 6);
  const d2 = animState ? animState.d2 : (ld ? ld.d2 : 6);
  const diceRobot = animState ? animState.who === "robot" : (ld && ld.who === "robot");
  const diceRolling = Boolean(animState && animState.rolling);

  // Carta de Destaque no Centro do Tabuleiro
  let spotlightHtml = "";
  if (animState && animState.rolling) {
    spotlightHtml = `
      <div style="font-size:0.74rem;font-weight:800;color:#fde047;margin-top:4px;">
        🎲 ${animState.who === "robot" ? "Robô rolando os dados..." : "Rolando seus dados..."}
      </div>`;
  } else if (animState && animState.walkingMsg) {
    spotlightHtml = `
      <div style="font-size:0.76rem;font-weight:900;color:#67e8f9;margin-top:4px;">
        ${animState.walkingMsg}
      </div>`;
  } else if (lastEvt && lastEvt.banner) {
    const stripeColor = lastEvt.color || (lastEvt.who === "robot" ? "#a855f7" : "#22d3ee");
    spotlightHtml = `
      <div class="mono-spotlight-card">
        <div class="mono-spotlight-stripe" style="background:${stripeColor};"></div>
        <div class="mono-spotlight-title">${lastEvt.banner}</div>
        <div class="mono-spotlight-sub">${lastEvt.sub || ""}</div>
      </div>`;
  } else {
    spotlightHtml = `
      <div style="font-size:0.7rem;color:#94a3b8;padding:4px;">
        Role os dados para percorrer o Tocantins e construir seu império!<br>
        <span style="color:#67e8f9;font-size:0.63rem;">Toque em qualquer terreno p/ ver aluguéis.</span>
      </div>`;
  }

  const canRollMono = (st.turn === "user" && st.phase === "await_roll" && !window.IS_ROBOT_SPEAKING && !animState && st.status !== "finished");

  const centerHtml = `
    <div class="mono-center">
      <div style="width:100%;display:flex;justify-content:space-between;font-size:0.64rem;font-weight:800;color:#cbd5e1;">
        <span>🗓️ Rodada ${st.round}/${st.max_rounds}</span>
        <span style="color:#fde68a;">🅿️ Cofre: R$ ${st.jackpot}</span>
      </div>

      <div id="mono-dice-stage" class="dice-3d-row ${canRollMono ? 'die-clickable pulse-glow' : ''}" 
           onclick="${canRollMono ? "sendGameAction('monopoly','roll')" : "onGameItemClicked('monopoly')"}"
           style="margin:3px 0; cursor:${canRollMono ? 'pointer' : 'default'};">
        ${svgDie3D(d1, diceRobot, diceRolling)}
        ${svgDie3D(d2, diceRobot, diceRolling)}
      </div>
      <div class="die-action-hint">
        ${st.status === "finished" ? "" :
          (window.IS_ROBOT_SPEAKING ? '<span class="badge-speaking">🗣️ Robô falando...</span>' :
          (canRollMono ? '<span class="badge-tap-roll">👆 Toque nos dados para rolar</span>' :
          (st.turn === "robot" ? '<span class="badge-robot-turn">🤖 Minha vez de jogar! (Luquinhas)</span>' : '')))}
      </div>

      ${spotlightHtml}
    </div>
  `;

  const turnBanner =
    st.status === "finished"
      ? `<div class="turn-banner user-turn"><span>🎩 Fim do Campeonato Imobiliário!</span></div>`
      : window.IS_ROBOT_SPEAKING
      ? `<div class="turn-banner speaking-turn" style="background:rgba(245,158,11,0.18);border-color:#f59e0b;color:#fde047;"><span>🗣️ ROBÔ FALANDO...</span><span>Aguarde a narração</span></div>`
      : st.turn === "user"
      ? `<div class="turn-banner user-turn"><span>🧑 SUA VEZ! ${st.phase === "decision" ? "Decida sobre o imóvel abaixo" : "Toque nos dados no centro para rolar"}</span><span>R$ ${uCash}</span></div>`
      : `<div class="turn-banner robot-turn" onclick="triggerRobotTurnNow('monopoly')" style="cursor:pointer;" title="Toque para jogar pelo robô se desejar"><span>🤖 VEZ DO ROBÔ JOGAR...</span><span style="font-size:0.72rem;opacity:0.85;">Aguarde ou toque ⚡</span></div>`;

  let controls = "";
  if (animState) {
    controls = `<div style="text-align:center;padding:6px;font-size:0.75rem;color:#67e8f9;font-weight:700;">🚶 Movendo peão pelo tabuleiro...</div>`;
  } else if (st.status === "finished") {
    const fs = st.final_summary || {};
    controls = `
      <div style="text-align:center;padding:8px 0;">
        <h3>${st.winner === "user" ? "🎩 Magnata Campeão (+60 🪙)!" : "🤖 O Robô Dominou o Mercado!"}</h3>
        <p style="font-size:0.76rem;color:var(--text-muted);margin:5px 0 10px;">
          Patrimônio Total — Você: <strong>R$ ${fs.user_net_worth ?? st.user_cash}</strong> | Robô: <strong>R$ ${fs.robot_net_worth ?? st.robot_cash}</strong>
        </p>
        <button class="btn btn-cyan btn-block" onclick="restartCurrentGame()">🔄 Nova Partida</button>
      </div>`;
  } else if (st.turn === "user" && st.phase === "await_roll") {
    const robotHasProps = robotDeeds.length > 0;
    const hasAux = (st.user_jail > 0 && st.user_cash >= 80) || robotHasProps || (st.round >= 4);
    if (hasAux) {
      controls = `
        <div style="display:flex;gap:7px;flex-wrap:wrap;margin-top:6px;">
          ${st.user_jail > 0 && st.user_cash >= 80 ? `<button class="btn btn-amber" style="flex:1;" onclick="sendGameAction('monopoly','pay_bail')">🔓 Pagar Fiança (R$ 80)</button>` : ""}
          ${robotHasProps ? `<button class="btn btn-ghost" style="flex:1;" onclick="openTradePickerModal()">🤝 Negociar Terreno</button>` : ""}
          ${st.round >= 4 ? `<button class="btn btn-ghost" onclick="sendGameAction('monopoly','finish_now')">🏁 Apurar</button>` : ""}
        </div>`;
    }
  } else if (st.turn === "user" && st.phase === "decision") {
    if (st.pending_buy !== null && st.pending_buy !== undefined) {
      const cell = board[st.pending_buy];
      controls = `
        <div style="display:grid;grid-template-columns:1.5fr 1fr;gap:8px;margin-top:6px;">
          <button class="btn btn-green" onclick="sendGameAction('monopoly','buy')">🏠 Comprar ${cell.short} (R$ ${cell.price})</button>
          <button class="btn btn-ghost" onclick="sendGameAction('monopoly','skip_decision')">Passar Vez</button>
        </div>`;
    } else if (st.pending_upgrade !== null && st.pending_upgrade !== undefined) {
      const cell = board[st.pending_upgrade];
      controls = `
        <div style="display:grid;grid-template-columns:1.5fr 1fr;gap:8px;margin-top:6px;">
          <button class="btn btn-amber" onclick="sendGameAction('monopoly','upgrade',{cell_index:${st.pending_upgrade}})">🏗️ Construir Casa (R$ ${cell.house_cost})</button>
          <button class="btn btn-ghost" onclick="sendGameAction('monopoly','skip_decision')">Passar Vez</button>
        </div>`;
    }
  }

  const existingStage = container.querySelector("#mono-stage");
  if (existingStage) {
    const tbEl = container.querySelector(".turn-banner");
    if (tbEl) tbEl.outerHTML = turnBanner;

    const wallets = container.querySelector(".mono-wallets");
    if (wallets) {
      wallets.innerHTML = `
        <div class="mono-wallet-card user-w">
          <div class="mono-wallet-top">
            <span style="color:#67e8f9;">🧑 Você</span>${st.user_jail > 0 && !animState ? `<span class="mono-jail-badge">⛓️ PRESO (${st.user_jail} rod.)</span>` : ""}
            <span style="font-size:0.64rem;color:#94a3b8;">${userDeeds.length} imóveis</span>
          </div>
          <div class="mono-cash-val">R$ ${uCash}</div>
          <div class="mono-deeds-strip">
            ${userDeeds.map((d) => `<span class="mono-deed-dot" style="background:${d.color};" title="${d.name}"></span>`).join("") || `<span style="font-size:0.58rem;color:#64748b;">Sem escrituras</span>`}
          </div>
        </div>

        <div class="mono-wallet-card robot-w">
          <div class="mono-wallet-top">
            <span style="color:#d8b4fe;">🤖 Robô</span>${st.robot_jail > 0 && !animState ? `<span class="mono-jail-badge">⛓️ PRESO (${st.robot_jail} rod.)</span>` : ""}
            <span style="font-size:0.64rem;color:#94a3b8;">${robotDeeds.length} imóveis</span>
          </div>
          <div class="mono-cash-val">R$ ${rCash}</div>
          <div class="mono-deeds-strip">
            ${robotDeeds.map((d) => `<span class="mono-deed-dot" style="background:${d.color};" title="${d.name}"></span>`).join("") || `<span style="font-size:0.58rem;color:#64748b;">Sem escrituras</span>`}
          </div>
        </div>
      `;
    }

    const monoBoard = existingStage.querySelector(".mono-board");
    if (monoBoard) {
      monoBoard.innerHTML = `${perimeterHtml}${centerHtml}`;
    }

    const uPawn = existingStage.querySelector("#mono-pawn-user");
    const rPawn = existingStage.querySelector("#mono-pawn-robot");
    if (uPawn) uPawn.innerHTML = svgPawn("user", !animState && st.user_jail > 0);
    if (rPawn) rPawn.innerHTML = svgPawn("robot", !animState && st.robot_jail > 0);

    let actBox = container.querySelector("#mono-action-ctrls");
    if (actBox) actBox.innerHTML = controls;

    const logBox = container.querySelector(".game-log");
    if (logBox) logBox.innerHTML = (st.log || []).map((l) => `<div>${l}</div>`).join("");

    requestAnimationFrame(() => {
      positionBoardPawns("mono-stage", "data-mono-cell", uPos, rPos, "mono-pawn-user", "mono-pawn-robot");
    });
    return;
  }

  container.innerHTML = `
    <div class="card" style="margin-top:0;padding:10px;">
      ${turnBanner}

      <div class="mono-wallets">
        <div class="mono-wallet-card user-w">
          <div class="mono-wallet-top">
            <span style="color:#67e8f9;">🧑 Você</span>${st.user_jail > 0 && !animState ? `<span class="mono-jail-badge">⛓️ PRESO (${st.user_jail} rod.)</span>` : ""}
            <span style="font-size:0.64rem;color:#94a3b8;">${userDeeds.length} imóveis</span>
          </div>
          <div class="mono-cash-val">R$ ${uCash}</div>
          <div class="mono-deeds-strip">
            ${userDeeds.map((d) => `<span class="mono-deed-dot" style="background:${d.color};" title="${d.name}"></span>`).join("") || `<span style="font-size:0.58rem;color:#64748b;">Sem escrituras</span>`}
          </div>
        </div>

        <div class="mono-wallet-card robot-w">
          <div class="mono-wallet-top">
            <span style="color:#d8b4fe;">🤖 Robô</span>${st.robot_jail > 0 && !animState ? `<span class="mono-jail-badge">⛓️ PRESO (${st.robot_jail} rod.)</span>` : ""}
            <span style="font-size:0.64rem;color:#94a3b8;">${robotDeeds.length} imóveis</span>
          </div>
          <div class="mono-cash-val">R$ ${rCash}</div>
          <div class="mono-deeds-strip">
            ${robotDeeds.map((d) => `<span class="mono-deed-dot" style="background:${d.color};" title="${d.name}"></span>`).join("") || `<span style="font-size:0.58rem;color:#64748b;">Sem escrituras</span>`}
          </div>
        </div>
      </div>

      <div class="mono-board-wrap board-stage-wrap" id="mono-stage">
        <div class="mono-board">
          ${perimeterHtml}
          ${centerHtml}
        </div>
        <div class="pawns-overlay">
          <div class="game-pawn pawn-user" id="mono-pawn-user">${svgPawn("user", !animState && st.user_jail > 0)}</div>
          <div class="game-pawn pawn-robot" id="mono-pawn-robot">${svgPawn("robot", !animState && st.robot_jail > 0)}</div>
        </div>
      </div>

      <div id="mono-action-ctrls">${controls}</div>
      <div class="game-log">${(st.log || []).map((l) => `<div>${l}</div>`).join("")}</div>
    </div>
  `;

  requestAnimationFrame(() => {
    positionBoardPawns("mono-stage", "data-mono-cell", uPos, rPos, "mono-pawn-user", "mono-pawn-robot", true);
  });
}

async function animateMonopolyTurn(container, prevState, nextState, evt) {
  if (evt.type === "buy" || evt.type === "upgrade" || evt.type === "trade" || evt.type === "bail") {
    renderMonopoly(container, nextState);
    await sleep(40);
    const stage = document.getElementById("mono-stage");
    const targetIdx = evt.cell_idx !== undefined ? evt.cell_idx : 5;
    const cellEl = stage?.querySelector(`[data-mono-cell="${targetIdx}"]`);
    if (evt.type === "buy") {
      GameSFX.coin(true);
      spawnBoardPop(stage, cellEl, "🏠 Comprado!", "pos");
    } else if (evt.type === "upgrade") {
      GameSFX.ladder();
      spawnBoardPop(stage, cellEl, "🏗️ Construiu!", "gold");
    } else if (evt.type === "bail") {
      GameSFX.coin(true);
      spawnBoardPop(stage, cellEl, "🔓 Livre!", "pos");
    } else if (evt.accepted) {
      GameSFX.coin(true);
      spawnBoardPop(stage, cellEl, "🤝 Seu!", "pos");
    } else {
      GameSFX.coin(false);
    }
    await sleep(420);
    return;
  }

  if (evt.type !== "roll" && evt.type !== "jail_stay") return;

  const isRobot = evt.who === "robot";
  let curU = isRobot ? nextState.user_pos : evt.from_pos;
  let curR = isRobot ? evt.from_pos : nextState.robot_pos;
  const oldProps = prevState ? prevState.properties : nextState.properties;
  const oldUCash = prevState ? prevState.user_cash : nextState.user_cash;
  const oldRCash = prevState ? prevState.robot_cash : nextState.robot_cash;

  renderMonopoly(container, nextState, {
    uPos: curU,
    rPos: curR,
    uCash: oldUCash,
    rCash: oldRCash,
    props: oldProps,
    d1: 1,
    d2: 6,
    who: evt.who,
    rolling: true,
  });
  await sleep(40);

  // 1. Dados 3D quicando no centro
  const diceStage = document.getElementById("mono-dice-stage");
  for (let i = 0; i < 8; i++) {
    const r1 = ((i * 2) % 6) + 1;
    const r2 = ((i * 3 + 1) % 6) + 1;
    if (diceStage) diceStage.innerHTML = svgDie3D(r1, isRobot, true) + svgDie3D(r2, isRobot, true);
    GameSFX.diceTick();
    await sleep(90);
  }
  if (diceStage) diceStage.innerHTML = svgDie3D(evt.d1, isRobot, false) + svgDie3D(evt.d2, isRobot, false);
  await sleep(300);

  const stage = document.getElementById("mono-stage");
  const pawnEl = document.getElementById(isRobot ? "mono-pawn-robot" : "mono-pawn-user");

  if (evt.type === "jail_stay") {
    const jailCell = stage?.querySelector(`[data-mono-cell="${isRobot ? curR : curU}"]`);
    GameSFX.coin(false);
    spawnBoardPop(stage, jailCell, "⛓️ Sem Dupla!", "neg");
    await sleep(600);
    return;
  }

  // 2. Caminhada passo a passo pelas casas do tabuleiro
  for (const stepIdx of evt.steps_path || []) {
    if (isRobot) curR = stepIdx;
    else curU = stepIdx;

    stage?.querySelectorAll(".mono-cell.step-active").forEach((el) => el.classList.remove("step-active"));
    const cellEl = stage?.querySelector(`[data-mono-cell="${stepIdx}"]`);
    if (cellEl) cellEl.classList.add("step-active");

    if (pawnEl) {
      pawnEl.classList.remove("hopping");
      void pawnEl.offsetWidth;
      pawnEl.classList.add("hopping");
    }
    positionBoardPawns("mono-stage", "data-mono-cell", curU, curR, "mono-pawn-user", "mono-pawn-robot");
    GameSFX.step(isRobot);

    // Se pisou no Início (0) recebendo salário!
    if (stepIdx === 0 && evt.passed_start) {
      GameSFX.coin(true);
      spawnBoardPop(stage, cellEl, "+R$ 200 Salário! 💵", "pos");
    }
    await sleep(195);
  }

  // 3. Se caiu em "Vá para a Prisão!" (casa 15 -> voa até casa 5)
  if (evt.outcome === "go_to_jail") {
    const policeCell = stage?.querySelector(`[data-mono-cell="15"]`);
    spawnBoardPop(stage, policeCell, "🚓 POLÍCIA!", "neg");
    stage?.classList.add("siren-flash");
    GameSFX.siren();
    await sleep(360);

    if (pawnEl) pawnEl.classList.add("police-fly");
    if (isRobot) curR = 5;
    else curU = 5;
    positionBoardPawns("mono-stage", "data-mono-cell", curU, curR, "mono-pawn-user", "mono-pawn-robot");
    await sleep(740);
    if (pawnEl) pawnEl.classList.remove("police-fly");
    return;
  }

  // 4. Pop-up de dinheiro ganho ou pago na casa de destino
  const landedCell = stage?.querySelector(`[data-mono-cell="${evt.landed_pos}"]`);
  const delta = isRobot ? evt.cash_delta_robot : evt.cash_delta_user;
  const adjustedDelta = evt.passed_start ? delta - 200 : delta;
  if (adjustedDelta > 0) {
    GameSFX.coin(true);
    spawnBoardPop(stage, landedCell, `+R$ ${adjustedDelta}`, "pos");
    await sleep(520);
  } else if (adjustedDelta < 0) {
    GameSFX.coin(false);
    spawnBoardPop(stage, landedCell, `-R$ ${Math.abs(adjustedDelta)}`, "neg");
    await sleep(520);
  } else {
    await sleep(320);
  }
}

function inspectMonopolyCell(idx) {
  if (IS_ANIMATING) return;
  const st = window.APP_STATE.activeGames.monopoly;
  if (!st) return;
  const c = st.board[idx];
  const pr = st.properties[String(idx)];

  if (c.type !== "prop") {
    openModal(`
      <h3 style="margin-bottom:6px;">${c.emoji} ${c.name}</h3>
      <p style="font-size:0.82rem;color:var(--text-muted);margin-bottom:14px;">Espaço especial do tabuleiro.</p>
      <button class="btn btn-ghost btn-block" onclick="closeModal()">Fechar</button>
    `);
    return;
  }

  const ownerTxt = !pr ? "Disponível no Banco" : pr.owner === "user" ? "🧑 Sua Propriedade" : "🤖 Propriedade do Robô";
  const canUpgrade = pr && pr.owner === "user" && pr.level < 4 && st.turn === "user" && st.user_cash >= c.house_cost;
  const canOffer = pr && pr.owner === "robot" && st.turn === "user";

  openModal(`
    <div style="height:10px;border-radius:6px;background:${c.color};margin-bottom:10px;"></div>
    <h3 style="margin-bottom:4px;">${c.emoji} ${c.name}</h3>
    <p style="font-size:0.78rem;color:var(--cyan);margin-bottom:10px;">${ownerTxt} ${pr ? `• Construções: ${pr.level}/4` : ""}</p>
    <div style="background:#020617;padding:10px;border-radius:12px;font-size:0.76rem;line-height:1.55;margin-bottom:12px;">
      <div>Preço do Terreno: <strong>R$ ${c.price}</strong> | Construir Casa: <strong>R$ ${c.house_cost}</strong></div>
      <div>Aluguel Terreno: R$ ${c.rent[0]} • 1 Casa: R$ ${c.rent[1]} • 2 Casas: R$ ${c.rent[2]}</div>
      <div>3 Casas: R$ ${c.rent[3]} • 🏨 Hotel Completo: <strong style="color:#fde047;">R$ ${c.rent[4]}</strong></div>
    </div>
    <div style="display:flex;flex-direction:column;gap:8px;">
      ${canUpgrade ? `<button class="btn btn-amber btn-block" onclick="closeModal();sendGameAction('monopoly','upgrade',{cell_index:${idx}})">🏗️ Construir Casa/Hotel (R$ ${c.house_cost})</button>` : ""}
      ${canOffer ? `
        <div style="display:flex;gap:6px;">
          <input type="number" id="trade-offer-inp" class="input-dark" value="${Math.round((c.price + pr.level * c.house_cost) * 1.45)}" min="50" step="10">
          <button class="btn btn-purple" onclick="submitTradeOffer(${idx})">🤝 Ofertar</button>
        </div>` : ""}
      <button class="btn btn-ghost btn-block" onclick="closeModal()">Fechar</button>
    </div>
  `);
}

function openTradePickerModal() {
  const st = window.APP_STATE.activeGames.monopoly;
  if (!st) return;
  const robotProps = Object.entries(st.properties)
    .filter(([, v]) => v.owner === "robot")
    .map(([k]) => st.board[parseInt(k, 10)]);

  if (!robotProps.length) return;
  openModal(`
    <h3 style="margin-bottom:8px;">🤝 Comprar Imóvel do Robô</h3>
    <p style="font-size:0.76rem;color:var(--text-muted);margin-bottom:10px;">Toque em uma propriedade do Robô para fazer uma proposta em dinheiro:</p>
    <div style="display:flex;flex-direction:column;gap:7px;margin-bottom:12px;">
      ${robotProps
        .map(
          (c) => `<button class="btn btn-ghost" style="justify-content:space-between;" onclick="inspectMonopolyCell(${c.idx})">
            <span><span style="display:inline-block;width:10px;height:10px;border-radius:3px;background:${c.color};margin-right:6px;"></span>${c.emoji} ${c.name}</span>
            <span style="color:#fde68a;">Negociar →</span>
          </button>`
        )
        .join("")}
    </div>
    <button class="btn btn-ghost btn-block" onclick="closeModal()">Cancelar</button>
  `);
}

function submitTradeOffer(idx) {
  const val = parseInt(document.getElementById("trade-offer-inp").value || "0", 10);
  closeModal();
  sendGameAction("monopoly", "propose_trade", { cell_index: idx, offer: val });
}

// ============================================================================
// 3. JOGO DA VIDA (ROLETA REALISTA 1-10 + ESTRADA EM SERPENTINA COM CARROS)
// ============================================================================
function getLifeSerpentineGridPos(idx) {
  const row = Math.floor(idx / 5);
  const colInRow = idx % 5;
  const col = row % 2 === 0 ? colInRow + 1 : 5 - colInRow;
  return { row: row + 1, col, goingLeft: row % 2 === 1 };
}

function positionLifeCars(uPos, rPos, uInfo, rInfo, instant = false) {
  const stage = document.getElementById("life-road-stage");
  const uCar = document.getElementById("life-car-user");
  const rCar = document.getElementById("life-car-robot");
  if (!stage) return;

  const sr = stage.getBoundingClientRect();
  if (!sr.width || !sr.height) return;

  const same = uPos === rPos;
  const uCell = stage.querySelector(`[data-life-stop="${uPos}"]`);
  const rCell = stage.querySelector(`[data-life-stop="${rPos}"]`);

  if (uCar && uCell) {
    const gp = getLifeSerpentineGridPos(uPos);
    uCar.innerHTML = svgLifeCar("user", uInfo, gp.goingLeft);
    const pt = getCellCenter(stage, uCell);
    const targetX = Math.round(pt.x + (same ? -7 : 0));
    const targetY = Math.round(pt.y + (same ? -8 : -2));
    const isFirstTime = instant || !uCar.dataset.initialized;
    if (isFirstTime) {
      uCar.classList.add("pawn-instant");
    }
    uCar.style.left = "0px";
    uCar.style.top = "0px";
    uCar.style.setProperty("--px", `${targetX}px`);
    uCar.style.setProperty("--py", `${targetY}px`);
    uCar.style.transform = `translate3d(${targetX}px, ${targetY}px, 0) translate(-50%, -55%)`;
    if (isFirstTime) {
      void uCar.offsetWidth;
      uCar.classList.remove("pawn-instant");
      uCar.dataset.initialized = "1";
    }
  }
  if (rCar && rCell) {
    const gp = getLifeSerpentineGridPos(rPos);
    rCar.innerHTML = svgLifeCar("robot", rInfo, gp.goingLeft);
    const pt = getCellCenter(stage, rCell);
    const targetX = Math.round(pt.x + (same ? 7 : 0));
    const targetY = Math.round(pt.y + (same ? 8 : 2));
    const isFirstTime = instant || !rCar.dataset.initialized;
    if (isFirstTime) {
      rCar.classList.add("pawn-instant");
    }
    rCar.style.left = "0px";
    rCar.style.top = "0px";
    rCar.style.setProperty("--px", `${targetX}px`);
    rCar.style.setProperty("--py", `${targetY}px`);
    rCar.style.transform = `translate3d(${targetX}px, ${targetY}px, 0) translate(-50%, -55%)`;
    if (isFirstTime) {
      void rCar.offsetWidth;
      rCar.classList.remove("pawn-instant");
      rCar.dataset.initialized = "1";
    }
  }
}

function drawLifeRoadHighwaySVG() {
  const svg = document.getElementById("life-road-svg");
  const stage = document.getElementById("life-road-stage");
  if (!svg || !stage) return;
  const rect = stage.getBoundingClientRect();
  if (!rect.width) return;
  svg.setAttribute("viewBox", `0 0 ${rect.width} ${rect.height}`);

  const pts = [];
  for (let i = 0; i <= 24; i++) {
    const el = stage.querySelector(`[data-life-stop="${i}"]`);
    if (el) pts.push(getCellCenter(stage, el));
  }
  if (pts.length < 2) return;

  const d = pts.map((p, idx) => `${idx === 0 ? "M" : "L"} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join(" ");
  svg.innerHTML = `
    <path d="${d}" fill="none" stroke="#1e293b" stroke-width="18" stroke-linecap="round" stroke-linejoin="round"/>
    <path d="${d}" fill="none" stroke="#facc15" stroke-width="2" stroke-dasharray="5 6" stroke-linecap="round" stroke-linejoin="round" opacity="0.75"/>
  `;
}

function renderLife(container, st, animOverride = null) {
  if (st.phase === "choose_path") {
    container.innerHTML = `
      <div class="card" style="margin-top:0;text-align:center;">
        <h3 style="margin-bottom:6px;">🌅 Como Você Quer Começar Sua Vida?</h3>
        <p style="font-size:0.76rem;color:var(--text-muted);margin-bottom:14px;">
          Escolha seu caminho! Você receberá seu salário toda vez que passar por um <strong style="color:#34d399;">💰 Dia do Pagamento</strong> na estrada!
        </p>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;">
          <div class="item-card" style="cursor:pointer;border-color:var(--cyan);" onclick="sendGameAction('life','choose_path',{path:'college'})">
            <div style="font-size:2.4rem;">🎓</div>
            <div class="item-name">Faculdade</div>
            <div class="item-desc">Inicia com <strong>R$ 650</strong>, mas garante super salários (<strong>R$ 620 a R$ 700</strong>)!</div>
            <span class="btn btn-cyan btn-block" style="padding:8px;">Escolher</span>
          </div>
          <div class="item-card" style="cursor:pointer;border-color:var(--purple);" onclick="sendGameAction('life','choose_path',{path:'career'})">
            <div style="font-size:2.4rem;">🚀</div>
            <div class="item-name">Carreira Direta</div>
            <div class="item-desc">Sai na frente com <strong>R$ 1.150</strong> no bolso e salário imediato (<strong>R$ 440 a R$ 470</strong>)!</div>
            <span class="btn btn-purple btn-block" style="padding:8px;">Escolher</span>
          </div>
        </div>
      </div>`;
    return;
  }

  const u = st.user;
  const r = st.robot;
  const uPos = animOverride ? animOverride.uPos : u.pos;
  const rPos = animOverride ? animOverride.rPos : r.pos;
  const hubLabel = animOverride && animOverride.hubText ? animOverride.hubText : (st.last_spin ? st.last_spin.val : "1-10");
  const evt = st.last_event;

  const turnBanner =
    st.status === "finished"
      ? `<div class="turn-banner user-turn"><span>🏝️ Fim da Jornada da Vida!</span></div>`
      : window.IS_ROBOT_SPEAKING
      ? `<div class="turn-banner speaking-turn" style="background:rgba(245,158,11,0.18);border-color:#f59e0b;color:#fde047;"><span>🗣️ ROBÔ FALANDO...</span><span>Aguarde a narração</span></div>`
      : st.turn === "user"
      ? `<div class="turn-banner user-turn"><span>🧑 SUA VEZ! ${st.phase === "choose_house" ? "Escolha seu imóvel abaixo" : "Toque na roleta para girar"}</span><span>Casa ${uPos}/24</span></div>`
      : `<div class="turn-banner robot-turn"><span>🤖 VEZ DO ROBÔ GIRAR A ROLETA...</span><span>Casa ${rPos}/24</span></div>`;

  let actionBlock = "";
  if (animOverride) {
    actionBlock = `<div style="text-align:center;padding:6px;font-size:0.75rem;color:#c084fc;font-weight:700;">🎡 ${animOverride.statusMsg || "Girando a roleta..."}</div>`;
  } else if (st.status === "finished") {
    const sc = st.scores || {};
    actionBlock = `
      <div style="text-align:center;padding:8px 0;">
        <h3>${st.winner === "user" ? "🏝️ Vida Lendária! Você Venceu (+50 🪙)!" : "🤖 O Robô Teve a Aposentadoria Mais Rica!"}</h3>
        <p style="font-size:0.76rem;color:var(--text-muted);margin:6px 0 10px;">
          Pontuação Final — Você: <strong>${sc.user_score} pts</strong> | Robô: <strong>${sc.robot_score} pts</strong>
        </p>
        <button class="btn btn-cyan btn-block" onclick="restartCurrentGame()">🔄 Viver Nova Jornada</button>
      </div>`;
  } else if (st.phase === "choose_house") {
    actionBlock = `
      <div style="background:rgba(15,23,42,0.92);border:1.5px solid #60a5fa;padding:10px;border-radius:14px;margin-bottom:8px;">
        <div style="font-weight:900;font-size:0.84rem;color:#93c5fd;margin-bottom:8px;">🏡 Feirão de Imóveis! Escolha sua casa nova:</div>
        <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin-bottom:8px;">
          ${(st.houses_catalog || [])
            .map(
              (h) => `
              <div class="item-card" style="padding:7px;align-items:center;text-align:center;opacity:${u.cash < h.cost ? "0.45" : "1"};cursor:${u.cash < h.cost ? "not-allowed" : "pointer"};"
                   onclick="${u.cash >= h.cost ? `sendGameAction('life','buy_house',{house_id:'${h.id}'})` : ""}">
                ${svgLifeHouseArt(h.id)}
                <div style="font-size:0.66rem;font-weight:800;line-height:1.1;">${h.name}</div>
                <div style="font-size:0.62rem;color:#fde047;font-weight:900;">R$ ${h.cost}</div>
                <span style="font-size:0.58rem;color:#6ee7b7;">+${h.joy} 😊</span>
              </div>`
            )
            .join("")}
        </div>
        <button class="btn btn-ghost btn-block" style="padding:8px;font-size:0.76rem;" onclick="sendGameAction('life','buy_house',{house_id:'skip'})">Guardar dinheiro e seguir viagem →</button>
      </div>`;
  }

  const roadStopsHtml = (st.board || [])
    .map((c) => {
      const gp = getLifeSerpentineGridPos(c.idx);
      let cls = "life-stop";
      if (c.type === "payday") cls += " payday";
      else if (c.type === "house") cls += " house";
      else if (c.type === "retire") cls += " retire";
      else if (c.type === "marriage" || c.type === "pet" || c.type === "promotion" || c.type === "lottery") cls += " milestone";

      let dirArrow = "";
      if (c.idx < 24) {
        if ((c.idx + 1) % 5 === 0) dirArrow = "⤵";
        else dirArrow = gp.goingLeft ? "←" : "→";
      }

      return `
        <div class="${cls}" data-life-stop="${c.idx}" style="grid-row:${gp.row};grid-column:${gp.col};">
          <span class="life-stop-num">${c.idx}</span>
          <span class="life-stop-dir">${dirArrow}</span>
          <span class="life-stop-ico">${c.emoji}</span>
          <span class="life-stop-lbl">${c.name}</span>
        </div>`;
    })
    .join("");

  const eventTitle = animOverride && animOverride.banner ? animOverride.banner : (evt && evt.banner ? evt.banner : "🌅 Estrada Aberta!");
  const eventSub = animOverride && animOverride.sub ? animOverride.sub : (evt && evt.sub ? evt.sub : "Gire a roleta para avançar com seu conversível pela pista!");

  const canSpin = (st.turn === "user" && st.phase === "spin" && !window.IS_ROBOT_SPEAKING && !animOverride && st.status !== "finished");

  const existingStage = container.querySelector("#life-road-stage");
  if (existingStage && st.phase !== "choose_path") {
    const roadGrid = existingStage.querySelector(".life-road-grid");
    if (roadGrid) roadGrid.innerHTML = roadStopsHtml;
    const tbEl = container.querySelector(".turn-banner");
    if (tbEl) tbEl.outerHTML = turnBanner;

    const profiles = container.querySelector(".life-profiles");
    if (profiles) {
      profiles.innerHTML = `
        <div class="life-profile-card u-card">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <strong style="color:#67e8f9;font-size:0.76rem;">🚙 Você</strong>
            <span>${u.married ? "💍" : ""}${u.pet ? "🐶" : ""}${u.house ? u.house.emoji : ""}</span>
          </div>
          <div style="font-size:0.64rem;color:#cbd5e1;margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${u.career || "-"}</div>
          <div class="life-badges-row">
            <span class="life-pill" style="color:#fde68a;">💵 R$${u.cash}</span>
            <span class="life-pill" style="color:#6ee7b7;">💼 +R$${u.salary}</span>
            <span class="life-pill" style="color:#f9a8d4;">😊 ${u.joy}</span>
          </div>
        </div>

        <div class="life-profile-card r-card">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <strong style="color:#d8b4fe;font-size:0.76rem;">🛸 Robô</strong>
            <span>${r.married ? "💍" : ""}${r.house ? r.house.emoji : ""}</span>
          </div>
          <div style="font-size:0.64rem;color:#cbd5e1;margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${r.career_emoji || "🤖"} ${r.career}</div>
          <div class="life-badges-row">
            <span class="life-pill" style="color:#fde68a;">💵 R$${r.cash}</span>
            <span class="life-pill" style="color:#6ee7b7;">💼 +R$${r.salary}</span>
            <span class="life-pill" style="color:#f9a8d4;">😊 ${r.joy}</span>
          </div>
        </div>
      `;
    }

    const wheelBox = container.querySelector(".life-wheel-box");
    if (wheelBox) {
      wheelBox.className = `life-wheel-box ${canSpin ? 'wheel-clickable pulse-glow' : ''}`;
      wheelBox.onclick = canSpin ? () => sendGameAction('life','spin') : () => onGameItemClicked('life');
      wheelBox.style.cursor = canSpin ? 'pointer' : 'default';
    }

    const hubEl = container.querySelector("#life-wheel-hub");
    if (hubEl) hubEl.textContent = hubLabel;

    const hintEl = container.querySelector(".life-wheel-stage .die-action-hint");
    if (hintEl) {
      hintEl.innerHTML = st.status === "finished" ? "" :
        (window.IS_ROBOT_SPEAKING ? '<span class="badge-speaking">🗣️ Robô falando...</span>' :
        (canSpin ? '<span class="badge-tap-roll">👆 Toque na roleta para girar</span>' :
        '<span class="badge-robot-turn">🤖 Minha vez de jogar! (Luquinhas)</span>'));
    }

    const evtCard = container.querySelector(".life-event-card");
    if (evtCard) {
      evtCard.innerHTML = `
        <div style="font-size:0.62rem;text-transform:uppercase;letter-spacing:0.04em;color:#94a3b8;font-weight:800;">Último Acontecimento</div>
        <div style="font-size:0.84rem;font-weight:900;color:#fff;margin:3px 0;">${eventTitle}</div>
        <div style="font-size:0.7rem;color:#cbd5e1;line-height:1.32;">${eventSub}</div>
      `;
    }

    let actBox = container.querySelector("#life-action-ctrls");
    if (actBox) actBox.innerHTML = actionBlock;

    const logBox = container.querySelector(".game-log");
    if (logBox) logBox.innerHTML = (st.log || []).map((l) => `<div>${l}</div>`).join("");

    positionLifeCars(uPos, rPos, u, r);
    return;
  }

  container.innerHTML = `
    <div class="card" style="margin-top:0;padding:10px;">
      ${turnBanner}

      <div class="life-profiles">
        <div class="life-profile-card u-card">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <strong style="color:#67e8f9;font-size:0.76rem;">🚙 Você</strong>
            <span>${u.married ? "💍" : ""}${u.pet ? "🐶" : ""}${u.house ? u.house.emoji : ""}</span>
          </div>
          <div style="font-size:0.64rem;color:#cbd5e1;margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${u.career || "-"}</div>
          <div class="life-badges-row">
            <span class="life-pill" style="color:#fde68a;">💵 R$${u.cash}</span>
            <span class="life-pill" style="color:#6ee7b7;">💼 +R$${u.salary}</span>
            <span class="life-pill" style="color:#f9a8d4;">😊 ${u.joy}</span>
          </div>
        </div>

        <div class="life-profile-card r-card">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <strong style="color:#d8b4fe;font-size:0.76rem;">🛸 Robô</strong>
            <span>${r.married ? "💍" : ""}${r.house ? r.house.emoji : ""}</span>
          </div>
          <div style="font-size:0.64rem;color:#cbd5e1;margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${r.career_emoji || "🤖"} ${r.career}</div>
          <div class="life-badges-row">
            <span class="life-pill" style="color:#fde68a;">💵 R$${r.cash}</span>
            <span class="life-pill" style="color:#6ee7b7;">💼 +R$${r.salary}</span>
            <span class="life-pill" style="color:#f9a8d4;">😊 ${r.joy}</span>
          </div>
        </div>
      </div>

      <!-- Palco da Roleta Giratória + Evento Atual -->
      <div class="life-wheel-stage">
        <div class="life-wheel-box ${canSpin ? 'wheel-clickable pulse-glow' : ''}" 
             onclick="${canSpin ? "sendGameAction('life','spin')" : "onGameItemClicked('life')"}" 
             style="cursor:${canSpin ? 'pointer' : 'default'};">
          <div class="life-wheel-pointer" id="life-wheel-pointer">
            <svg viewBox="0 0 28 32" width="26" height="30">
              <polygon points="14,30 3,6 25,6" fill="#ef4444" stroke="#ffffff" stroke-width="2.2"/>
              <circle cx="14" cy="8" r="4" fill="#fde047"/>
            </svg>
          </div>
          <div class="life-wheel-rotor" id="life-wheel-rotor" style="transform:rotate(${WHEEL_ROTATION_DEG}deg);">
            ${svgLifeWheelRotor()}
          </div>
          <div class="life-wheel-hub-overlay" id="life-wheel-hub">${hubLabel}</div>
        </div>

        <div style="flex:1;">
          <div class="die-action-hint" style="justify-content:flex-start;margin-bottom:6px;">
            ${st.status === "finished" ? "" :
              (window.IS_ROBOT_SPEAKING ? '<span class="badge-speaking">🗣️ Robô falando...</span>' :
              (canSpin ? '<span class="badge-tap-roll">👆 Toque na roleta para girar</span>' :
              '<span class="badge-robot-turn">🤖 Minha vez de jogar! (Luquinhas)</span>'))}
          </div>
          <div class="life-event-card">
          <div style="font-size:0.62rem;text-transform:uppercase;letter-spacing:0.04em;color:#94a3b8;font-weight:800;">Último Acontecimento</div>
          <div style="font-size:0.84rem;font-weight:900;color:#fff;margin:3px 0;">${eventTitle}</div>
          <div style="font-size:0.7rem;color:#cbd5e1;line-height:1.32;">${eventSub}</div>
        </div>
        </div>
      </div>

      <div id="life-action-ctrls">${actionBlock}</div>

      <!-- Estrada da Vida em Serpentina com Carros Animados -->
      <div class="life-road-map board-stage-wrap" id="life-road-stage">
        <svg class="life-road-svg-bg" id="life-road-svg"></svg>
        <div class="life-road-grid">${roadStopsHtml}</div>
        <div class="pawns-overlay">
          <div class="life-car-pawn" id="life-car-user"></div>
          <div class="life-car-pawn" id="life-car-robot"></div>
        </div>
      </div>

      <div class="game-log">${(st.log || []).map((l) => `<div>${l}</div>`).join("")}</div>
    </div>
  `;

  requestAnimationFrame(() => {
    drawLifeRoadHighwaySVG();
    positionLifeCars(uPos, rPos, u, r, true);
  });
}

async function spinWheelPhysics(targetVal) {
  const rotor = document.getElementById("life-wheel-rotor");
  const pointer = document.getElementById("life-wheel-pointer");
  const hub = document.getElementById("life-wheel-hub");
  if (!rotor) return;

  const startDeg = WHEEL_ROTATION_DEG;
  const sliceCenter = (targetVal - 1) * 36;
  const desiredMod = (360 - sliceCenter) % 360;
  const currentMod = ((startDeg % 360) + 360) % 360;
  let deltaMod = (desiredMod - currentMod + 360) % 360;
  const jitter = (Math.random() - 0.5) * 12;
  const totalDelta = 360 * 5 + deltaMod + jitter;
  const endDeg = startDeg + totalDelta;

  const duration = 2150;
  const t0 = performance.now();
  let lastPegBucket = Math.floor((startDeg + 18) / 36);

  await new Promise((resolve) => {
    function frame(now) {
      const p = Math.min(1, (now - t0) / duration);
      const ease = 1 - Math.pow(1 - p, 3.6);
      const curDeg = startDeg + totalDelta * ease;
      rotor.style.transform = `rotate(${curDeg.toFixed(1)}deg)`;

      const pegBucket = Math.floor((curDeg + 18) / 36);
      if (pegBucket > lastPegBucket) {
        lastPegBucket = pegBucket;
        const shownSlice = (((10 - (pegBucket % 10)) % 10) + 10) % 10 + 1;
        if (hub) hub.textContent = shownSlice;
        if (pointer) {
          pointer.classList.add("tick-kick");
          setTimeout(() => pointer.classList.remove("tick-kick"), 50);
        }
        GameSFX.wheelTick();
      }

      if (p < 1) {
        requestAnimationFrame(frame);
      } else {
        WHEEL_ROTATION_DEG = endDeg;
        if (hub) hub.textContent = targetVal;
        resolve();
      }
    }
    requestAnimationFrame(frame);
  });
}

async function animateLifeTurn(container, prevState, nextState, evt) {
  if (evt.type === "house_bought") {
    GameSFX.coin(true);
    return;
  }
  if (evt.type !== "spin") return;

  const isRobot = evt.who === "robot";
  let curU = isRobot ? nextState.user.pos : evt.from_pos;
  let curR = isRobot ? evt.from_pos : nextState.robot.pos;
  const uInfoPrev = prevState && prevState.user ? prevState.user : nextState.user;
  const rInfoPrev = prevState && prevState.robot ? prevState.robot : nextState.robot;

  renderLife(container, prevState || nextState, {
    uPos: curU,
    rPos: curR,
    hubText: "...",
    banner: isRobot ? "🤖 Robô girando a roleta!" : "🎡 Girando a roleta!",
    sub: "Olhe a roda desacelerando...",
    statusMsg: "Aguardando a roleta parar...",
  });
  await sleep(50);

  // 1. Física da Roleta Girando com Ponteiro Oscilante
  await spinWheelPhysics(evt.val);
  await sleep(280);

  // 2. Carro dirigindo casa por casa pela Estrada da Vida
  const stage = document.getElementById("life-road-stage");
  const carEl = document.getElementById(isRobot ? "life-car-robot" : "life-car-user");
  if (carEl) carEl.classList.add("driving");

  const paydaysSet = new Set(evt.paydays_hit || []);

  for (const stepIdx of evt.steps_path || []) {
    if (isRobot) curR = stepIdx;
    else curU = stepIdx;

    stage?.querySelectorAll(".life-stop.step-active").forEach((el) => el.classList.remove("step-active"));
    const stopEl = stage?.querySelector(`[data-life-stop="${stepIdx}"]`);
    if (stopEl) stopEl.classList.add("step-active");

    positionLifeCars(curU, curR, uInfoPrev, rInfoPrev);
    GameSFX.step(isRobot);

    if (paydaysSet.has(stepIdx)) {
      GameSFX.coin(true);
      spawnBoardPop(stage, stopEl, `💰 +R$ ${evt.salary_each}!`, "pos");
    }
    await sleep(215);
  }

  if (carEl) carEl.classList.remove("driving");

  const finalStop = stage?.querySelector(`[data-life-stop="${evt.to_pos}"]`);
  if (evt.joy_delta && evt.joy_delta > 0) {
    spawnBoardPop(stage, finalStop, `+${evt.joy_delta} 😊`, "gold");
  }
  await sleep(460);
}

// ============================================================================
// 4. JOKENPÔ AO VIVO (ARENA DE DUELO COM JO-KEN-PÔ E ONDA DE IMPACTO)
// ============================================================================
function renderJokenpo(container, st, animDuel = null) {
  const names = { rock: "Pedra", paper: "Papel", scissors: "Tesoura" };
  const lr = st.last_round;

  const uHandChoice = animDuel ? animDuel.uChoice : (lr ? lr.user : "rock");
  const rHandChoice = animDuel ? animDuel.rChoice : (lr ? lr.robot : "rock");
  const pumping = Boolean(animDuel && animDuel.pumping);
  const boom = Boolean(animDuel && animDuel.boom);
  const vsText = animDuel ? animDuel.vsText : "VS";

  let uExtra = "";
  let rExtra = "";
  let bannerTxt = "Escolha sua jogada abaixo para desafiar o Robô!";
  if (!animDuel && lr) {
    if (lr.result === "user") {
      uExtra = "win-pop";
      rExtra = "lose-dim";
      bannerTxt = `✅ ${names[lr.user]} vence ${names[lr.robot]}! Ponto para Você!`;
    } else if (lr.result === "robot") {
      rExtra = "win-pop";
      uExtra = "lose-dim";
      bannerTxt = `🤖 ${names[lr.robot]} vence ${names[lr.user]}! Ponto do Robô!`;
    } else {
      bannerTxt = `⚡ Empate eletrizante! Ambos jogaram ${names[lr.user]}!`;
    }
  } else if (animDuel) {
    bannerTxt = "Prepare-se para o impacto...";
  }

  const uScore = animDuel ? animDuel.uScore : st.user_score;
  const rScore = animDuel ? animDuel.rScore : st.robot_score;

  container.innerHTML = `
    <div class="card" style="margin-top:0;text-align:center;">
      <div style="display:flex;justify-content:space-around;align-items:center;margin-bottom:10px;">
        <div>
          <div style="font-size:0.75rem;font-weight:800;color:#67e8f9;">🧑 Você</div>
          <div class="jkp-orbs">
            <span class="jkp-orb ${uScore >= 1 ? "lit-cyan" : ""}"></span>
            <span class="jkp-orb ${uScore >= 2 ? "lit-cyan" : ""}"></span>
          </div>
        </div>
        <div style="font-size:0.74rem;font-weight:800;color:var(--text-muted);">MELHOR DE 3</div>
        <div>
          <div style="font-size:0.75rem;font-weight:800;color:#d8b4fe;">🤖 Robô</div>
          <div class="jkp-orbs">
            <span class="jkp-orb ${rScore >= 1 ? "lit-purple" : ""}"></span>
            <span class="jkp-orb ${rScore >= 2 ? "lit-purple" : ""}"></span>
          </div>
        </div>
      </div>

      <div class="jkp-stage">
        <div class="jkp-duel-row">
          <div class="jkp-fighter-hand ${pumping ? "pump-left" : ""} ${uExtra}">
            ${svgJokenpoHand(uHandChoice, "user")}
          </div>
          <div class="jkp-vs-badge" id="jkp-vs-text">${vsText}</div>
          <div class="jkp-shockwave ${boom ? "boom" : ""}"></div>
          <div class="jkp-fighter-hand ${pumping ? "pump-right" : ""} ${rExtra}">
            ${svgJokenpoHand(rHandChoice, "robot")}
          </div>
        </div>
        <div style="font-size:0.8rem;font-weight:800;color:#f1f5f9;margin-top:6px;">${bannerTxt}</div>
      </div>

      ${
        st.status === "finished" && !animDuel
          ? `<div>
               <h3 style="margin-bottom:10px;">${st.winner === "user" ? "🏆 Campeão do Jokenpô (+25 🪙)!" : "🤖 Vitória do Robô na Série!"}</h3>
               <button class="btn btn-cyan btn-block" onclick="restartCurrentGame()">🔄 Jogar Nova Série</button>
             </div>`
          : `<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:9px;">
               <button class="jkp-choice-btn" ${animDuel ? "disabled" : ""} onclick="sendGameAction('jokenpo','play',{choice:'rock'})">
                 ${svgJokenpoHand("rock", "user").replace('width="84" height="84"', 'width="48" height="48"')}
                 <span>Pedra</span>
               </button>
               <button class="jkp-choice-btn" ${animDuel ? "disabled" : ""} onclick="sendGameAction('jokenpo','play',{choice:'paper'})">
                 ${svgJokenpoHand("paper", "user").replace('width="84" height="84"', 'width="48" height="48"')}
                 <span>Papel</span>
               </button>
               <button class="jkp-choice-btn" ${animDuel ? "disabled" : ""} onclick="sendGameAction('jokenpo','play',{choice:'scissors'})">
                 ${svgJokenpoHand("scissors", "user").replace('width="84" height="84"', 'width="48" height="48"')}
                 <span>Tesoura</span>
               </button>
             </div>`
      }
    </div>
  `;
}

async function animateJokenpoTurn(container, prevState, nextState, evt) {
  const prevU = prevState ? prevState.user_score : 0;
  const prevR = prevState ? prevState.robot_score : 0;

  renderJokenpo(container, nextState, {
    uChoice: "rock",
    rChoice: "rock",
    pumping: true,
    boom: false,
    vsText: "JO...",
    uScore: prevU,
    rScore: prevR,
  });

  const vsEl = document.getElementById("jkp-vs-text");
  GameSFX.step(false);
  await sleep(330);
  if (vsEl) vsEl.textContent = "KEN...";
  GameSFX.step(true);
  await sleep(330);
  if (vsEl) vsEl.textContent = "PÔ!!";
  GameSFX.step(false);
  await sleep(310);

  // Revelação com onda de choque!
  renderJokenpo(container, nextState, {
    uChoice: evt.user,
    rChoice: evt.robot,
    pumping: false,
    boom: true,
    vsText: "⚡",
    uScore: nextState.user_score,
    rScore: nextState.robot_score,
  });

  if (evt.result === "user") GameSFX.coin(true);
  else if (evt.result === "robot") GameSFX.coin(false);
  else GameSFX.wheelTick();

  await sleep(620);
}

// ============================================================================
// 5. CAÇA AO TESOURO (ILHA TROPICAL + PÁ ESCAVANDO + RADAR TÉRMICO)
// ============================================================================
function renderTreasure(container, st, diggingIdx = -1, shakeBomb = false) {
  const mapIcon = { mega: "👑", gem: "💎", bomb: "💣", sand: "🐚" };
  const boardSource = st.status === "finished" && st.revealed_board ? st.revealed_board : st.cells;
  const hints = st.cell_hints || [];
  const thermalPct = st.thermal_pct ?? 15;

  const gridHtml = boardSource
    .map((val, idx) => {
      const opened = diggingIdx === idx ? false : st.cells[idx] !== null;
      const showVal = opened || (st.status === "finished" && diggingIdx === -1) ? val : null;
      const hLvl = hints[idx] ? `heat-${hints[idx]}` : "";
      const isDigging = diggingIdx === idx;

      return `
        <div class="treasure-cell ${opened ? `open ${hLvl}` : ""} ${isDigging ? "digging-anim" : ""}"
             data-trs-cell="${idx}"
             style="${!opened && st.status === "finished" && diggingIdx === -1 ? "opacity:0.62;" : ""}"
             onclick="${!opened && st.status !== "finished" && diggingIdx === -1 ? `sendGameAction('treasure','dig',{cell:${idx}})` : ""}">
          ${isDigging ? "⛏️" : showVal ? mapIcon[showVal] || "🐚" : `<span style="font-size:0.9rem;opacity:0.45;">🏝️</span>`}
        </div>`;
    })
    .join("");

  container.innerHTML = `
    <div class="card" style="margin-top:0;padding:12px;">
      <div style="display:flex;justify-content:space-between;align-items:center;font-size:0.82rem;font-weight:900;">
        <span>⛏️ Pás: ${"⛏️".repeat(Math.max(0, st.picks_left)) || "0"} (${st.picks_left})</span>
        <span style="color:#fde68a;">🪙 BotCoins: +${st.coins_won}</span>
      </div>

      <!-- Termômetro / Radar Térmico Animado -->
      <div class="trs-radar-wrap">
        <div style="display:flex;justify-content:space-between;font-size:0.65rem;font-weight:800;color:#cbd5e1;">
          <span>❄️ Congelando</span>
          <span>🌤️ Morno</span>
          <span>🔥 PELANDO!</span>
        </div>
        <div class="trs-thermo-track">
          <div class="trs-thermo-needle" style="left:${thermalPct}%;"></div>
        </div>
        <div style="margin-top:7px;font-size:0.76rem;font-weight:800;text-align:center;color:#f8fafc;">
          ${st.last_hint}
        </div>
      </div>

      <div class="trs-ocean-frame board-stage-wrap ${shakeBomb ? "bomb-shake" : ""}" id="trs-stage">
        <div class="treasure-grid">${gridHtml}</div>
      </div>

      ${st.status === "finished" && diggingIdx === -1 ? `<button class="btn btn-cyan btn-block" onclick="restartCurrentGame()">🗺️ Explorar Nova Ilha</button>` : ""}
    </div>
  `;
}

async function animateTreasureTurn(container, prevState, nextState, evt) {
  renderTreasure(container, prevState || nextState, evt.cell, false);
  GameSFX.step(false);
  await sleep(380);

  const isBomb = evt.found === "bomb";
  renderTreasure(container, nextState, -1, isBomb);
  await sleep(30);

  const stage = document.getElementById("trs-stage");
  const cellEl = stage?.querySelector(`[data-trs-cell="${evt.cell}"]`);

  if (evt.found === "mega") {
    GameSFX.ladder();
    spawnBoardPop(stage, cellEl, "👑 +60 🪙 BAÚ!", "gold");
  } else if (evt.found === "gem") {
    GameSFX.coin(true);
    spawnBoardPop(stage, cellEl, "💎 +15 🪙", "pos");
  } else if (isBomb) {
    GameSFX.boom();
    spawnBoardPop(stage, cellEl, "💣 ARMADILHA!", "neg");
  } else if (evt.heat_level === "hot") {
    GameSFX.coin(true);
    spawnBoardPop(stage, cellEl, "🔥 PELANDO!", "gold");
  }
  await sleep(420);
}

// ============================================================================
// 6. ORÁCULO DE SILÍCIO (ESFERA MÍSTICA SVG VIVA + CARTA TAROT 3D)
// ============================================================================
function svgCrystalBallScene() {
  return `
    <svg viewBox="0 0 150 158" width="144" height="152">
      <defs>
        <radialGradient id="orbGlow" cx="45%" cy="40%" r="55%">
          <stop offset="0%" stop-color="#67e8f9" stop-opacity="0.9"/>
          <stop offset="50%" stop-color="#9333ea" stop-opacity="0.78"/>
          <stop offset="100%" stop-color="#1e1b4b" stop-opacity="0.98"/>
        </radialGradient>
      </defs>
      <!-- Base / Pedestal -->
      <path d="M40 146 L110 146 L98 118 L52 118 Z" fill="#1e293b" stroke="#22d3ee" stroke-width="2"/>
      <ellipse cx="75" cy="146" rx="40" ry="6" fill="#0f172a" stroke="#a855f7" stroke-width="2"/>
      <!-- Esfera de Cristal -->
      <circle cx="75" cy="68" r="54" fill="url(#orbGlow)" stroke="#e9d5ff" stroke-width="2.5"/>
      <!-- Nebulosa Giratória -->
      <g class="orc-nebula-spin">
        <ellipse cx="75" cy="68" rx="38" ry="15" fill="none" stroke="rgba(34,211,238,0.55)" stroke-width="2" stroke-dasharray="8 6"/>
        <ellipse cx="75" cy="68" rx="16" ry="38" fill="none" stroke="rgba(244,114,182,0.55)" stroke-width="2" stroke-dasharray="6 6"/>
        <circle cx="58" cy="54" r="3" fill="#fde047"/>
        <circle cx="94" cy="80" r="2.5" fill="#ffffff"/>
        <circle cx="84" cy="48" r="2" fill="#67e8f9"/>
      </g>
      <!-- Reflexo do Vidro -->
      <path d="M42 46 A38 38 0 0 1 72 24" fill="none" stroke="rgba(255,255,255,0.75)" stroke-width="4.5" stroke-linecap="round"/>
    </svg>`;
}

function renderOracle(container, st, channeling = false, cardFlipped = true) {
  const chips = [
    "Vou ganhar no Banco Imobiliário hoje?",
    "Devo pedir um lanche especial hoje?",
    "Essa semana vai dar tudo certo?",
  ];
  const latest = st.history && st.history[0];

  container.innerHTML = `
    <div class="card" style="margin-top:0;text-align:center;">
      <div class="orc-crystal-wrap ${channeling ? "channeling" : ""}" onclick="askOracleInput()" title="Toque para consultar o Oráculo">
        ${svgCrystalBallScene()}
      </div>

      <p style="font-size:0.75rem;color:var(--text-muted);margin-bottom:10px;">
        ${channeling ? "⚡ Canalizando os astros de silício na esfera..." : "Faça uma pergunta ou toque na Bola de Cristal!"}
      </p>

      ${
        latest || channeling
          ? `
        <div class="orc-card-scene">
          <div class="orc-prophecy-card ${!channeling && cardFlipped ? "flipped" : ""}" id="orc-card-3d">
            <div class="orc-card-face orc-card-back">
              <span>✨ REVELANDO ARCANO DE SILÍCIO... ✨</span>
            </div>
            <div class="orc-card-face orc-card-front" style="border-color:${(latest && latest.color) || "#22d3ee"};">
              <div style="font-size:0.68rem;font-weight:900;text-transform:uppercase;color:${(latest && latest.color) || "#67e8f9"};letter-spacing:0.05em;">
                ${(latest && latest.card_icon) || "🔮"} ${escapeHtml((latest && latest.card_title) || "Profecia")}
              </div>
              <div style="font-size:0.72rem;color:#94a3b8;margin:4px 0;">"${escapeHtml((latest && latest.question) || "")}"</div>
              <div style="font-size:0.86rem;font-weight:800;color:#fff;line-height:1.35;">
                ${escapeHtml((latest && latest.answer) || "")}
              </div>
            </div>
          </div>
        </div>`
          : ""
      }

      <div style="display:flex;gap:8px;margin-bottom:10px;">
        <input type="text" id="oracle-inp" class="input-dark" placeholder="Digite sua pergunta mística..." ${channeling ? "disabled" : ""}>
        <button class="btn btn-purple" ${channeling ? "disabled" : ""} onclick="askOracleInput()">Consultar</button>
      </div>

      <div style="display:flex;flex-wrap:wrap;gap:6px;justify-content:center;margin-bottom:8px;">
        ${chips
          .map(
            (q) =>
              `<button class="btn btn-ghost" style="font-size:0.68rem;padding:6px 10px;" ${channeling ? "disabled" : ""} onclick="sendGameAction('oracle','ask',{question:'${q}'})">${q}</button>`
          )
          .join("")}
      </div>

      <div class="game-log" style="text-align:left;">
        ${(st.history || [])
          .map(
            (h) =>
              `<div><strong>${h.card_icon || "🔮"} ${escapeHtml(h.question)}</strong><br><span style="color:#d8b4fe;">→ ${escapeHtml(h.answer)}</span></div>`
          )
          .join("") || "<div>Nenhuma profecia revelada ainda.</div>"}
      </div>
    </div>
  `;
}

async function animateOracleTurn(container, prevState, nextState) {
  renderOracle(container, nextState, true, false);
  GameSFX.magic();
  await sleep(1050);

  renderOracle(container, nextState, false, false);
  await sleep(60);
  const cardEl = document.getElementById("orc-card-3d");
  if (cardEl) cardEl.classList.add("flipped");
  GameSFX.coin(true);
  await sleep(750);
}

function askOracleInput() {
  if (BUSY_ACTION || IS_ANIMATING) return;
  const inp = document.getElementById("oracle-inp");
  const q = (inp && inp.value.trim()) || "O destino sorri para mim hoje?";
  if (inp) inp.value = "";
  sendGameAction("oracle", "ask", { question: q });
}


// ============================================================================
// 7. UNO • DUELO ROBÓTICO
// ============================================================================
const UNO_COLOR_NAMES = {
  red: "Vermelho",
  blue: "Azul",
  green: "Verde",
  yellow: "Amarelo",
  wild: "Curinga"
};

const UNO_COLOR_HEX = {
  red: "#ef4444",
  blue: "#3b82f6",
  green: "#10b981",
  yellow: "#f59e0b",
  wild: "#8b5cf6"
};

function isUnoPlayable(card, topCard, currentColor) {
  if (!card || !topCard) return false;
  if (card.color === "wild") return true;
  if (card.color === currentColor) return true;
  if (card.type === "number" && topCard.type === "number" && card.value === topCard.value) return true;
  if (card.type !== "number" && card.type === topCard.type) return true;
  return false;
}

function svgUnoCard(card, isPlayable, isSmall = false) {
  if (!card) return "";
  const bg = UNO_COLOR_HEX[card.color] || "#64748b";
  const w = isSmall ? 48 : 66;
  const h = isSmall ? 70 : 96;
  const rx = isSmall ? 6 : 8;
  const label = card.label || "";
  const centerFill = card.color === "wild" ? "#ffffff" : bg;
  const wildGradient = card.color === "wild" ? `
    <defs>
      <linearGradient id="wildG_${card.id}" x1="0%" y1="0%" x2="100%" y2="100%">
        <stop offset="0%" stop-color="#ef4444" />
        <stop offset="33%" stop-color="#3b82f6" />
        <stop offset="66%" stop-color="#10b981" />
        <stop offset="100%" stop-color="#f59e0b" />
      </linearGradient>
    </defs>
  ` : "";
  const rectFill = card.color === "wild" ? `url(#wildG_${card.id})` : bg;

  return `
    <svg viewBox="0 0 70 100" class="uno-card-svg ${isPlayable ? 'playable-svg' : ''}" style="width:${w}px;height:${h}px;border-radius:${rx}px;">
      ${wildGradient}
      <rect x="1.5" y="1.5" width="67" height="97" rx="${rx}" fill="${rectFill}" stroke="#ffffff" stroke-width="2.5"/>
      <ellipse cx="35" cy="50" rx="26" ry="38" fill="#ffffff" transform="rotate(-24 35 50)"/>
      <text x="35" y="55" font-family="'Impact', 'Arial Black', sans-serif" font-weight="900" font-size="${label.length > 2 ? '22' : '30'}" fill="${centerFill}" text-anchor="middle" dominant-baseline="central">${label}</text>
      <text x="9" y="18" font-family="Arial, sans-serif" font-weight="900" font-size="12" fill="#ffffff" text-anchor="middle">${label}</text>
      <text x="61" y="86" font-family="Arial, sans-serif" font-weight="900" font-size="12" fill="#ffffff" text-anchor="middle" transform="rotate(180 61 82)">${label}</text>
    </svg>
  `;
}

function svgUnoBackCard(isSmall = false) {
  const w = isSmall ? 40 : 66;
  const h = isSmall ? 58 : 96;
  const rx = isSmall ? 5 : 8;
  return `
    <svg viewBox="0 0 70 100" class="uno-card-back-svg" style="width:${w}px;height:${h}px;border-radius:${rx}px;">
      <rect x="1.5" y="1.5" width="67" height="97" rx="${rx}" fill="#0f172a" stroke="#ffffff" stroke-width="2.5"/>
      <ellipse cx="35" cy="50" rx="26" ry="38" fill="#ef4444" transform="rotate(-24 35 50)"/>
      <text x="35" y="54" font-family="'Impact', 'Arial Black', sans-serif" font-weight="900" font-size="${isSmall ? '16' : '20'}" font-style="italic" fill="#fbbf24" text-anchor="middle" dominant-baseline="central">UNO</text>
    </svg>
  `;
}

window.playUnoCard = function(cardId, cardColor) {
  if (BUSY_ACTION || IS_ANIMATING) return;
  const st = window.APP_STATE.activeGames && window.APP_STATE.activeGames["uno"];
  if (!st || st.status === "finished") return;

  const myId = (typeof getMyUserId === "function") ? getMyUserId() : (window.CURRENT_USER && window.CURRENT_USER.id) || "u_admin";
  const isMyTurn = (st.turn === "user" || st.turn === myId);

  if (!isMyTurn) {
    haptic(15);
    const activePlayerObj = (st.players || []).find(p => p.id === st.turn);
    const pName = activePlayerObj ? activePlayerObj.name : (st.turn === "robot" ? "Robô" : "outro jogador");
    showToast(`⏳ Aguarde a sua vez! Vez de ${pName}.`);
    return;
  }

  if (window.IS_ROBOT_SPEAKING) {
    window.IS_ROBOT_SPEAKING = false;
  }

  const pendingDraws = parseInt(st.pending_draws || 0);
  if (pendingDraws > 0) {
    haptic(15);
    showToast(`⚠️ Você precisa comprar ${pendingDraws} carta(s) do monte primeiro!`);
    return;
  }

  const myHand = st.user_hand || [];
  const card = myHand.find(c => c.id === cardId);
  if (card && !isUnoPlayable(card, st.top_card, st.current_color)) {
    haptic(15);
    showToast("⚠️ Essa carta não combina com a cor ou número da mesa!");
    return;
  }

  const calledUno = Boolean(window.USER_UNO_CALLED_PENDING);
  window.USER_UNO_CALLED_PENDING = false;

  if (cardColor === "wild") {
    openUnoColorPicker(cardId, calledUno);
  } else {
    if (typeof GameSFX !== "undefined" && GameSFX.deal) GameSFX.deal();
    sendGameAction("uno", "play_card", { card_id: cardId, called_uno: calledUno });
  }
};

window.openUnoColorPicker = function(cardId, calledUno = false) {
  openModal(`
    <div style="text-align:center;">
      <h3 style="margin-bottom:6px;">🌈 Escolha uma Cor</h3>
      <p style="font-size:0.8rem;color:var(--text-muted);margin-bottom:16px;">
        Selecione a cor que definirá a próxima jogada:
      </p>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:14px;">
        <button class="btn" style="background:#ef4444;color:#fff;font-weight:bold;font-size:1rem;padding:14px;border-radius:12px;border:none;" onclick="selectUnoColor('${cardId}', 'red', ${calledUno})">🔴 Vermelho</button>
        <button class="btn" style="background:#3b82f6;color:#fff;font-weight:bold;font-size:1rem;padding:14px;border-radius:12px;border:none;" onclick="selectUnoColor('${cardId}', 'blue', ${calledUno})">🔵 Azul</button>
        <button class="btn" style="background:#10b981;color:#fff;font-weight:bold;font-size:1rem;padding:14px;border-radius:12px;border:none;" onclick="selectUnoColor('${cardId}', 'green', ${calledUno})">🟢 Verde</button>
        <button class="btn" style="background:#f59e0b;color:#fff;font-weight:bold;font-size:1rem;padding:14px;border-radius:12px;border:none;" onclick="selectUnoColor('${cardId}', 'yellow', ${calledUno})">🟡 Amarelo</button>
      </div>
      <button class="btn btn-ghost btn-block" onclick="closeModal()">Cancelar</button>
    </div>
  `);
};

window.selectUnoColor = function(cardId, color, calledUno = false) {
  closeModal();
  if (typeof GameSFX !== "undefined" && GameSFX.deal) GameSFX.deal();
  sendGameAction("uno", "play_card", { card_id: cardId, chosen_color: color, called_uno: Boolean(calledUno) });
};

window.drawUnoCard = function() {
  if (BUSY_ACTION || IS_ANIMATING) return;
  const st = window.APP_STATE.activeGames && window.APP_STATE.activeGames["uno"];
  if (!st || st.status === "finished") return;

  const myId = (typeof getMyUserId === "function") ? getMyUserId() : (window.CURRENT_USER && window.CURRENT_USER.id) || "u_admin";
  const pendingDraws = parseInt(st.pending_draws || 0);
  const isForcedDrawTargetMe = pendingDraws > 0 && (st.pending_draw_target === myId || st.turn === myId);
  const isMyTurn = (st.turn === "user" || st.turn === myId) || isForcedDrawTargetMe;

  if (!isMyTurn) {
    haptic(15);
    const activePlayerObj = (st.players || []).find(p => p.id === st.turn);
    const pName = activePlayerObj ? activePlayerObj.name : (st.turn === "robot" ? "Robô" : "outro jogador");
    showToast(`⏳ Aguarde a sua vez! Vez de ${pName}.`);
    return;
  }

  if (!isForcedDrawTargetMe && st.has_drawn_this_turn) {
    haptic(15);
    showToast("⏭️ Você já comprou uma carta! Jogue uma carta válida ou toque em Passar a Vez.");
    return;
  }

  // Destrava lock de fala caso o usuário decida agir
  if (window.IS_ROBOT_SPEAKING) {
    window.IS_ROBOT_SPEAKING = false;
  }

  if (typeof GameSFX !== "undefined" && GameSFX.deal) GameSFX.deal();
  sendGameAction("uno", "draw_card", {});
};

window.callUno = function() {
  haptic(30);
  window.USER_UNO_CALLED_PENDING = true;
  const st = window.APP_STATE.activeGames && window.APP_STATE.activeGames["uno"];
  if (st) {
    st.user_uno_called = true;
  }
  if (typeof GameSFX !== "undefined" && GameSFX.unoAlert) {
    GameSFX.unoAlert();
  } else if (typeof GameSFX !== "undefined" && GameSFX.win) {
    GameSFX.win();
  }

  // Atualiza imediatamente o botão e exibe o carimbo visual sem travar a jogada nem narrar
  const pulseBtn = document.querySelector(".btn-uno-pulse");
  if (pulseBtn) {
    pulseBtn.outerHTML = `<button class="btn btn-uno-called" disabled>✅ UNO GRITADO!</button>`;
  }
  const layer = document.getElementById("uno-anim-layer");
  const userTargetEl = document.getElementById("uno-user-target");
  const wrapperEl = document.querySelector(".uno-arena-wrapper");
  if (layer && userTargetEl && wrapperEl) {
    const wr = wrapperEl.getBoundingClientRect();
    const ur = userTargetEl.getBoundingClientRect();
    spawnUnoEffectStamp(layer, { x: ur.left - wr.left + ur.width / 2, y: ur.top - wr.top + ur.height / 2 }, "🔔 UNO!");
  }
  showToast("🔔 UNO! Você avisou a mesa!");

  apiPost("/api/app/game/action", {
    game_type: "uno",
    action: "call_uno",
    payload: {},
  }).then((res) => {
    if (res && res.success && res.game) {
      const s = res.game.action_seq || 0;
      LAST_ANIMATED_SEQ["uno"] = Math.max(LAST_ANIMATED_SEQ["uno"] || 0, s);
      QUEUED_MAX_SEQ["uno"] = Math.max(QUEUED_MAX_SEQ["uno"] || 0, s);
      const curActive = window.APP_STATE.activeGames["uno"];
      if (!curActive || s >= (curActive.action_seq || 0)) {
        window.APP_STATE.activeGames["uno"] = res.game;
      }
    }
  }).catch(() => {});
};

window.passUnoTurn = function() {
  if (BUSY_ACTION || IS_ANIMATING) return;
  const st = window.APP_STATE.activeGames && window.APP_STATE.activeGames["uno"];
  if (!st || st.status === "finished") return;

  // Destrava lock de fala para permitir passar a vez imediatamente após comprar
  if (window.IS_ROBOT_SPEAKING) {
    window.IS_ROBOT_SPEAKING = false;
  }
  haptic(20);
  sendGameAction("uno", "pass_turn", {});
};

function renderUno(container, st) {
  const isFinished = st.status === "finished";
  const myId = getMyUserId();
  const isMultiplayer = Boolean(st.players && st.players.length === 3);
  const pendingDraws = parseInt(st.pending_draws || 0);
  const isForcedDraw = pendingDraws > 0;
  const isForcedDrawTargetMe = isForcedDraw && (st.pending_draw_target === myId || st.turn === myId);

  const isUserTurn = !isFinished && (st.turn === "user" || st.turn === myId);
  const isRobotTurn = !isFinished && st.turn === "robot";
  const activePlayerObj = (st.players || []).find(p => p.id === st.turn);
  const isOtherTurn = !isFinished && !isUserTurn && !isRobotTurn;


  const finishedPlayers = st.finished_players || [];
  const podium = st.podium || [];
  const isMyFinished = finishedPlayers.includes(myId);
  const firstPlaceWinner = podium.find(p => p.place === 1);

  // Ordem visual minimalista: [ 👑 Você ] ➔ [ 👤 Lucas ] ➔ [ 🤖 Luquinhas ]
  const unoPlayers = st.players || [];
  const numUnoPlayers = unoPlayers.length;
  const unoDir = st.direction || 1;

  let turnSequenceHtml = "";
  if (numUnoPlayers >= 2) {
    const arrowSymbol = unoDir === 1 ? "➔" : "🠔";

    // Jogadores ativos continuam trocando turnos
    const activeUnoPlayers = unoPlayers.filter(p => !finishedPlayers.includes(p.id));
    const finishedUnoPlayers = unoPlayers.filter(p => finishedPlayers.includes(p.id));

    const activeStepsHtml = activeUnoPlayers.map((p) => {
      const isCurrent = p.id === st.turn;
      const isMe = p.id === myId || (p.type === "human" && p.id === "user");
      const icon = p.type === "robot" ? "🤖" : (isMe ? "👑" : "👤");
      const displayName = isMe ? "Você" : (p.id === "robot" ? "Luquinhas" : p.name);

      return `
        <div class="uno-clean-step ${isCurrent ? 'is-active-turn' : ''}">
          <span class="uno-step-icon">${icon}</span>
          <span class="uno-step-name">${displayName}</span>
          ${isCurrent ? '<span class="uno-step-dot"></span>' : ''}
        </div>
      `;
    }).join(`<div class="uno-step-arrow">${arrowSymbol}</div>`);

    const finishedStepsHtml = finishedUnoPlayers.map((p) => {
      const isMe = p.id === myId || (p.type === "human" && p.id === "user");
      const displayName = isMe ? "Você" : (p.id === "robot" ? "Luquinhas" : p.name);
      const pEntry = podium.find(pod => pod.id === p.id);
      const placeNum = pEntry ? pEntry.place : 1;
      const medal = placeNum === 1 ? "🥇" : (placeNum === 2 ? "🥈" : "🥉");
      const placeLabel = `${placeNum}º`;
      return `
        <div class="uno-clean-step ${placeNum === 1 ? 'is-step-gold' : ''}" title="Já garantiu o ${placeLabel} Lugar">
          <span class="uno-step-icon">${medal}</span>
          <span class="uno-step-name">${displayName} (${placeLabel})</span>
        </div>
      `;
    }).join("");

    turnSequenceHtml = `
      <div class="uno-turn-sequence-bar" style="overflow:hidden!important;">
        <div class="uno-clean-flow" style="overflow:hidden!important;scrollbar-width:none!important;">
          ${finishedStepsHtml ? `${finishedStepsHtml} <div class="uno-step-divider"></div>` : ''}
          ${activeStepsHtml}
        </div>
      </div>
    `;
  }

  const activeColorHex = UNO_COLOR_HEX[st.current_color] || "#22d3ee";
  const activeColorName = UNO_COLOR_NAMES[st.current_color] || st.current_color;

  let bannerHtml = "";
  if (isFinished) {
    const p1 = podium[0] || { name: (st.winner_name || "Vencedor"), prize: "+50 BotCoins 🪙", type: "human" };
    const p2 = podium[1] || { name: "2º Lugar", prize: "+25 BotCoins 🪙", type: "human" };
    const p3 = podium[2] || null;

    bannerHtml = `
      <div class="uno-podium-card-banner">
        <div class="uno-podium-title">🏆 PÓDIO DA PARTIDA DE UNO</div>
        <div class="uno-podium-grid">
          <!-- 1º Lugar -->
          <div class="uno-podium-rank rank-gold">
            <div class="rank-crown">🥇 1º LUGAR</div>
            <div class="rank-name">${p1.name}</div>
            <div class="rank-prize">${p1.prize || "+50 BotCoins 🪙"}</div>
          </div>
          <!-- 2º Lugar -->
          <div class="uno-podium-rank rank-silver">
            <div class="rank-crown">🥈 2º LUGAR</div>
            <div class="rank-name">${p2.name}</div>
            <div class="rank-prize">${p2.prize || "+25 BotCoins 🪙"}</div>
          </div>
          ${p3 ? `
          <!-- 3º Lugar -->
          <div class="uno-podium-rank rank-bronze">
            <div class="rank-crown">🥉 3º LUGAR</div>
            <div class="rank-name">${p3.name}</div>
            <div class="rank-prize">${p3.prize || "3º Lugar 🥉"}</div>
          </div>` : ''}
        </div>
        <button class="btn btn-cyan btn-sm" style="margin-top:12px;font-weight:800;padding:8px 18px;" onclick="restartCurrentGame()">Jogar Novamente 🔄</button>
      </div>
    `;
  } else if (firstPlaceWinner) {
    if (isMyFinished) {
      bannerHtml = `
        <div class="turn-banner" style="border:1.5px solid rgba(16,185,129,0.5);border-top:1.5px solid #a7f3d0;background:linear-gradient(135deg,rgba(16,185,129,0.18) 0%,rgba(16,185,129,0.05) 60%,rgba(15,23,42,0.2) 100%);color:#a7f3d0;margin-bottom:8px;padding:10px 14px;border-radius:20px;backdrop-filter:var(--glass-blur);-webkit-backdrop-filter:var(--glass-blur);box-shadow:inset 0 1px 1px rgba(255,255,255,0.35);text-align:center;">
          <div style="display:flex;flex-direction:column;align-items:center;gap:3px;width:100%;">
            <span style="font-weight:800;font-size:0.84rem;">🥇 VOCÊ GARANTIU O 1º LUGAR (+50 BotCoins 🪙)!</span>
            <span style="font-size:0.75rem;color:#cbd5e1;">Aguarde os outros jogadores disputarem o 2º Lugar... 👀</span>
          </div>
        </div>
      `;
    } else {
      const activeBanner = isUserTurn ? `
        <div class="turn-banner" style="background:rgba(34,211,238,0.18);border-color:var(--cyan);color:var(--cyan);margin-bottom:10px;">
          ⭐ SUA VEZ — Disputa pelo 2º Lugar (+25 Botcoins)!
        </div>` : (isRobotTurn ? `
        <div class="turn-banner" style="background:rgba(239,68,68,0.15);border-color:var(--red);color:#fca5a5;margin-bottom:10px;cursor:pointer;" onclick="triggerRobotTurnNow('uno')">
          🤖 MINHA VEZ DE JOGAR! (Luquinhas)
        </div>` : `
        <div class="turn-banner" style="background:rgba(148,163,184,0.15);border-color:#64748b;color:#cbd5e1;margin-bottom:10px;">
          ⏳ VEZ DE ${activePlayerObj ? activePlayerObj.name.toUpperCase() : "OUTRO JOGADOR"}... (Disputa do 2º Lugar)
        </div>`);

      bannerHtml = `
        <div class="turn-banner" style="background:linear-gradient(135deg,rgba(234,179,8,0.18) 0%,rgba(234,179,8,0.05) 60%,rgba(15,23,42,0.2) 100%);border:1px solid rgba(234,179,8,0.5);border-top:1px solid #fef08a;color:#fef08a;margin-bottom:8px;font-size:0.82rem;backdrop-filter:var(--glass-blur);-webkit-backdrop-filter:var(--glass-blur);box-shadow:inset 0 1px 1px rgba(255,255,255,0.35);text-align:center;">
          <span style="display:inline-block;text-align:center;line-height:1.35;width:100%;">🥇 <strong>${firstPlaceWinner.name}</strong> garantiu o 1º Lugar! Disputa ativa pelo <strong>2º Lugar</strong> (+25 BotCoins 🪙)!</span>
        </div>
        ${activeBanner}
      `;
    }
  } else if (isForcedDraw) {
    const rsn = st.pending_draw_reason === "wild4" ? "Curinga +4" : (st.pending_draw_reason === "draw2" ? "Mais Dois (+2)" : "Penalidade UNO (+2)");
    if (isForcedDrawTargetMe) {
      bannerHtml = `
        <div class="turn-banner" style="background:rgba(239,68,68,0.25);border-color:#ef4444;color:#fee2e2;animation:pulse 1s infinite;margin-bottom:10px;">
          💥 ${rsn.toUpperCase()}! Toque no monte para comprar (${pendingDraws} restante${pendingDraws > 1 ? 's' : ''})
        </div>
      `;
    } else {
      const targetObj = (st.players || []).find(p => p.id === st.pending_draw_target);
      const targetName = targetObj ? targetObj.name : (st.pending_draw_target === "robot" ? "Robô" : "Adversário");
      bannerHtml = `
        <div class="turn-banner" style="background:rgba(234,179,8,0.18);border-color:#eab308;color:#fef08a;margin-bottom:10px;">
          💥 ${rsn.toUpperCase()} para ${targetName}! Aguarde a compra (${pendingDraws} carta${pendingDraws > 1 ? 's' : ''})...
        </div>
      `;
    }
  } else if (isUserTurn && st.has_drawn_this_turn) {
    bannerHtml = `
      <div class="turn-banner" style="background:rgba(34,211,238,0.18);border-color:var(--cyan);color:#e0f2fe;margin-bottom:10px;">
        ⭐ SUA VEZ — Jogue uma carta válida ou toque em <strong>Passar a Vez ⏭️</strong>
      </div>
    `;
  } else if (window.IS_ROBOT_SPEAKING && !isUserTurn) {
    bannerHtml = `
      <div class="turn-banner" style="background:rgba(234,179,8,0.15);border-color:#eab308;color:#fef08a;margin-bottom:10px;">
        🗣️ Robô falando... aguarde sua vez
      </div>
    `;
  } else if (isUserTurn) {
    bannerHtml = `
      <div class="turn-banner" style="background:rgba(34,211,238,0.15);border-color:var(--cyan);color:var(--cyan);margin-bottom:10px;">
        ⭐ SUA VEZ — Jogue uma carta válida ou compre do monte
      </div>
    `;
  } else if (isRobotTurn) {
    bannerHtml = `
      <div class="turn-banner" style="background:rgba(239,68,68,0.15);border-color:var(--red);color:#fca5a5;margin-bottom:10px;cursor:pointer;" onclick="triggerRobotTurnNow('uno')">
        🤖 MINHA VEZ DE JOGAR! (Luquinhas) (toque aqui se ele demorar)
      </div>
    `;
  } else {
    bannerHtml = `
      <div class="turn-banner" style="background:rgba(148,163,184,0.15);border-color:#64748b;color:#cbd5e1;margin-bottom:10px;">
        ⏳ VEZ DE ${activePlayerObj ? activePlayerObj.name.toUpperCase() : "OUTRO JOGADOR"}... Aguarde a jogada!
      </div>
    `;
  }

  // Robot card representation
  const robotCount = (st.player_card_counts && st.player_card_counts["robot"]) || st.robot_hand_count || 0;
  const robotCardsShown = Math.min(robotCount, isMultiplayer ? 5 : 8);
  let robotCardsHtml = "";
  for (let i = 0; i < robotCardsShown; i++) {
    robotCardsHtml += `<div class="uno-robot-card" style="margin-left:${i === 0 ? 0 : -20}px;">${svgUnoBackCard(true)}</div>`;
  }

  // Opponents section HTML
  let opponentsSectionHtml = "";
  if (!isMultiplayer) {
    opponentsSectionHtml = `
      <div class="uno-robot-section" id="uno-robot-target">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
          <div style="display:flex;align-items:center;gap:6px;font-weight:700;font-size:0.84rem;">
            <span>🤖 Luquinhas</span>
            <span class="badge" style="background:rgba(2,6,23,0.6);border:1px solid #334155;color:#94a3b8;font-size:0.72rem;">${robotCount} cartas</span>
          </div>
          ${st.robot_uno_called && robotCount === 1 ? '<span class="badge-uno-called" style="animation:pulse 1s infinite;">🔥 GRITOU UNO!</span>' : ''}
        </div>
        <div class="uno-robot-cards-container">
          ${robotCardsHtml}
        </div>
      </div>
    `;
  } else {
    const guestPlayer = (st.players || []).find(p => p.id !== myId && p.id !== "robot");
    const guestCount = (guestPlayer && st.player_card_counts && st.player_card_counts[guestPlayer.id]) || (guestPlayer ? 7 : 0);
    const guestCardsShown = Math.min(guestCount, 5);
    let guestCardsHtml = "";
    for (let i = 0; i < guestCardsShown; i++) {
      guestCardsHtml += `<div class="uno-robot-card" style="margin-left:${i === 0 ? 0 : -20}px;">${svgUnoBackCard(true)}</div>`;
    }
    const guestUnoCalled = Boolean(st.uno_called && guestPlayer && st.uno_called[guestPlayer.id]);
    const isGuestTurn = Boolean(guestPlayer && st.turn === guestPlayer.id);

    const dirVal = st.direction || 1;
    const dirIcon = dirVal === 1 ? "🔄" : "🔁";
    const dirText = dirVal === 1 ? "Sentido Horário" : "Sentido Invertido";

    opponentsSectionHtml = `
      <div class="uno-direction-indicator">
        <span>${dirIcon}</span> <span>${dirText}</span>
      </div>
      <div class="uno-opponents-grid">
        <!-- Oponente 1: Robô -->
        ${finishedPlayers.includes("robot") ? (() => {
          const rRank = podium.find(p => p.id === "robot");
          const rPlace = rRank ? rRank.place : (firstPlaceWinner && firstPlaceWinner.id === "robot" ? 1 : (firstPlaceWinner ? 2 : 1));
          const rMedal = rPlace === 1 ? "🥇" : (rPlace === 2 ? "🥈" : "🥉");
          const rBorder = rPlace === 1 ? "#eab308" : (rPlace === 2 ? "#94a3b8" : "#d97706");
          const rBg = rPlace === 1 ? "rgba(234,179,8,0.12)" : "rgba(148,163,184,0.12)";
          const rBadgeBg = rPlace === 1 ? "#eab308" : (rPlace === 2 ? "#94a3b8" : "#d97706");
          const rSub = rPlace === 1 ? "🏆 Zerou as cartas primeiro!" : (rPlace === 2 ? "🥈 Garantiu o 2º lugar!" : "Sobraram cartas na mão");
          return `
          <div class="uno-opponent-card is-opponent-finished" id="uno-robot-target" style="border-color:${rBorder};background:${rBg};border-radius:24px;backdrop-filter:var(--glass-blur);-webkit-backdrop-filter:var(--glass-blur);">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;">
              <div style="display:flex;align-items:center;gap:4px;font-weight:800;font-size:0.78rem;">
                <span>🤖 Luquinhas</span>
                <span class="badge" style="background:${rBadgeBg};color:#000;font-weight:900;font-size:0.65rem;padding:2px 6px;">${rMedal} ${rPlace}º LUGAR</span>
              </div>
            </div>
            <div style="font-size:0.72rem;color:${rPlace === 1 ? '#fef08a' : '#cbd5e1'};font-weight:700;margin-top:6px;text-align:center;">
              ${rSub}
            </div>
          </div>`;
        })() : `
        <div class="uno-opponent-card ${isRobotTurn ? 'is-active-turn' : ''}" id="uno-robot-target">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;">
            <div style="display:flex;align-items:center;gap:4px;font-weight:800;font-size:0.78rem;">
              <span>🤖 Luquinhas</span>
              <span class="badge" style="background:rgba(2,6,23,0.6);border:1px solid #334155;color:#94a3b8;font-size:0.68rem;padding:2px 5px;">${robotCount}</span>
            </div>
            ${st.robot_uno_called && robotCount === 1 ? '<span class="badge-uno-called" style="font-size:0.65rem;">🔥 UNO!</span>' : ''}
          </div>
          <div class="uno-opponent-cards-container">
            ${robotCardsHtml}
          </div>
        </div>`}

        <!-- Oponente 2: Jogador Humano Convidado -->
        ${guestPlayer && finishedPlayers.includes(guestPlayer.id) ? (() => {
          const gRank = podium.find(p => p.id === guestPlayer.id);
          const gPlace = gRank ? gRank.place : (firstPlaceWinner && firstPlaceWinner.id === guestPlayer.id ? 1 : (firstPlaceWinner ? 2 : 1));
          const gMedal = gPlace === 1 ? "🥇" : (gPlace === 2 ? "🥈" : "🥉");
          const gBorder = gPlace === 1 ? "#eab308" : (gPlace === 2 ? "#94a3b8" : "#d97706");
          const gBg = gPlace === 1 ? "rgba(234,179,8,0.12)" : "rgba(148,163,184,0.12)";
          const gBadgeBg = gPlace === 1 ? "#eab308" : (gPlace === 2 ? "#94a3b8" : "#d97706");
          const gSub = gPlace === 1 ? "🏆 Zerou as cartas primeiro!" : (gPlace === 2 ? "🥈 Garantiu o 2º lugar (+25 🪙)!" : "Sobraram cartas na mão");
          return `
          <div class="uno-opponent-card is-opponent-finished" id="uno-guest-target" style="border-color:${gBorder};background:${gBg};border-radius:24px;backdrop-filter:var(--glass-blur);-webkit-backdrop-filter:var(--glass-blur);">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;">
              <div style="display:flex;align-items:center;gap:4px;font-weight:800;font-size:0.78rem;">
                <span>👤 ${guestPlayer.name}</span>
                <span class="badge" style="background:${gBadgeBg};color:#000;font-weight:900;font-size:0.65rem;padding:2px 6px;">${gMedal} ${gPlace}º LUGAR</span>
              </div>
            </div>
            <div style="font-size:0.72rem;color:${gPlace === 1 ? '#fef08a' : '#cbd5e1'};font-weight:700;margin-top:6px;text-align:center;">
              ${gSub}
            </div>
          </div>`;
        })() : `
        <div class="uno-opponent-card ${isGuestTurn ? 'is-active-turn' : ''}" id="uno-guest-target">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;">
            <div style="display:flex;align-items:center;gap:4px;font-weight:800;font-size:0.78rem;">
              <span>👤 ${guestPlayer ? guestPlayer.name : "Jogador 2"}</span>
              <span class="badge" style="background:rgba(2,6,23,0.6);border:1px solid #334155;color:#94a3b8;font-size:0.68rem;padding:2px 5px;">${guestCount}</span>
            </div>
            ${guestUnoCalled && guestCount === 1 ? '<span class="badge-uno-called" style="font-size:0.65rem;">🔥 UNO!</span>' : ''}
          </div>
          <div class="uno-opponent-cards-container">
            ${guestCardsHtml}
          </div>
        </div>`}
      </div>
    `;
  }

  // User hand cards (disabled if isForcedDraw is active on user)
  const userHand = st.user_hand || [];
  let userCardsHtml = "";
  let playableCount = 0;
  userHand.forEach((card) => {
    const playable = !isForcedDrawTargetMe && isUnoPlayable(card, st.top_card, st.current_color);
    if (playable) playableCount++;
    const canClick = playable && isUserTurn && !window.IS_ROBOT_SPEAKING && !isForcedDrawTargetMe;
    userCardsHtml += `
      <div class="uno-hand-item ${playable ? 'is-playable' : 'is-unplayable'}"
           data-card-id="${card.id}"
           onclick="playUnoCard('${card.id}', '${card.color}')"
           style="${isUserTurn ? 'cursor:pointer;' : 'opacity:0.55;filter:grayscale(0.35);'}">
        
        ${svgUnoCard(card, playable, false)}
      </div>
    `;
  });

  const hasDrawnThisTurn = Boolean(st.has_drawn_this_turn);
  const canPassTurn = isUserTurn && !isForcedDrawTargetMe && (hasDrawnThisTurn || (playableCount === 0 && (st.deck_count || 0) === 0));

  // Botão central de Passar a Vez (aparece imediatamente após comprar carta!)
  const passBtnCenterHtml = canPassTurn
    ? `<button class="btn btn-uno-pass" onclick="passUnoTurn()">⏭️ PASSAR A VEZ</button>`
    : "";

  // Uno shout button state
  let unoBtnHtml = "";
  if (userHand.length <= 2 && !isFinished && !isForcedDrawTargetMe) {
    if (st.user_uno_called) {
      unoBtnHtml = `<button class="btn btn-uno-called" disabled>✅ UNO GRITADO!</button>`;
    } else {
      unoBtnHtml = `<button class="btn btn-uno-pulse" onclick="callUno()">🔔 GRITAR UNO!</button>`;
    }
  }

  // Recent logs
  const logEntries = (st.log || []).slice(0, 3).map(l => `<div class="uno-log-line">${l}</div>`).join("");

  const canClickMonte = isUserTurn && (isForcedDrawTargetMe || !hasDrawnThisTurn);

  const innerArenaHtml = `
      ${bannerHtml}
      ${turnSequenceHtml}

      <!-- Top: Oponentes (Robô e Convidado em 3P) -->
      ${opponentsSectionHtml}

      <!-- Center Table: Monte, Cor Ativa, Descarte -->
      <div class="uno-table-center">
        <!-- Monte de Compras -->
        <div class="uno-pile-box uno-draw-pile ${canClickMonte ? 'pile-clickable' : ''} ${isForcedDrawTargetMe ? 'pile-forced-draw' : ''}"
             id="uno-draw-pile-target"
             onclick="drawUnoCard()">
          <div class="uno-pile-stack">
            <div class="uno-stack-under under-2"></div>
            <div class="uno-stack-under under-1"></div>
            <div class="uno-stack-top">${svgUnoBackCard(false)}</div>
          </div>
          <div class="uno-pile-label">
            <strong>Monte</strong> (${st.deck_count || 0})
            ${isForcedDrawTargetMe ? `<span class="uno-draw-hint" style="background:#ef4444;border-color:#f87171;color:#fff;">Comprar (${pendingDraws}) 🎴</span>` : (canClickMonte ? '<span class="uno-draw-hint">Puxar 🎴</span>' : (isUserTurn && hasDrawnThisTurn ? '<span style="font-size:0.65rem;color:#94a3b8;">Já comprou</span>' : ''))}
          </div>
        </div>

        <!-- Cor Ativa e Ações Rápidas -->
        <div class="uno-center-status">
          <div class="uno-active-color-badge" style="border-color:${activeColorHex};box-shadow:0 0 16px ${activeColorHex}55;">
            <div class="uno-color-dot" style="background:${activeColorHex};box-shadow:0 0 8px ${activeColorHex};"></div>
            <span style="color:#f8fafc;font-weight:800;font-size:0.76rem;">${activeColorName.toUpperCase()}</span>
          </div>
          ${passBtnCenterHtml}
          ${unoBtnHtml}
        </div>

        <!-- Monte de Descarte -->
        <div class="uno-pile-box uno-discard-pile" id="uno-discard-pile-target" style="filter:drop-shadow(0 0 12px ${activeColorHex}66);">
          <div class="uno-top-card-wrapper">
            ${svgUnoCard(st.top_card, false, false)}
          </div>
          <div class="uno-pile-label">
            <strong>Mesa</strong>
          </div>
        </div>
      </div>

      <!-- Bottom: Mão do Usuário -->
      ${isFinished ? (() => {
        const myRank = podium.find(p => p.id === myId);
        const myPlace = myRank ? myRank.place : 3;
        if (myPlace === 1) {
          return `
          <div class="uno-user-section is-user-finished" id="uno-user-target" style="border:1.5px solid #eab308;background:linear-gradient(135deg,rgba(234,179,8,0.22),rgba(161,98,7,0.35));text-align:center;padding:16px 12px;border-radius:14px;">
            <div style="font-size:1.8rem;margin-bottom:4px;">🥇</div>
            <div style="font-weight:900;font-size:1.05rem;color:#fef08a;">Campeão da Partida! (1º Lugar)</div>
            <div style="font-size:0.82rem;color:#cbd5e1;margin-top:4px;">Parabéns! Você zerou suas cartas em 1º lugar e ganhou <strong>+50 Botcoins</strong>! 🪙</div>
          </div>`;
        } else if (myPlace === 2) {
          return `
          <div class="uno-user-section is-user-finished" id="uno-user-target" style="border:1.5px solid #94a3b8;background:linear-gradient(135deg,rgba(148,163,184,0.22),rgba(51,65,85,0.35));text-align:center;padding:16px 12px;border-radius:14px;">
            <div style="font-size:1.8rem;margin-bottom:4px;">🥈</div>
            <div style="font-weight:900;font-size:1.05rem;color:#e2e8f0;">Vice-Campeão! (2º Lugar)</div>
            <div style="font-size:0.82rem;color:#cbd5e1;margin-top:4px;">Muito bem! Você garantiu o 2º lugar e faturou <strong>+25 Botcoins</strong>! 🪙</div>
          </div>`;
        } else {
          return `
          <div class="uno-user-section is-user-finished" id="uno-user-target" style="border:1.5px solid #d97706;background:linear-gradient(135deg,rgba(217,119,6,0.18),rgba(120,53,15,0.3));text-align:center;padding:16px 12px;border-radius:14px;">
            <div style="font-size:1.8rem;margin-bottom:4px;">🥉</div>
            <div style="font-weight:900;font-size:1.05rem;color:#fed7aa;">3º Lugar na Partida</div>
            <div style="font-size:0.82rem;color:#cbd5e1;margin-top:4px;">Sobraram cartas na sua mão desta vez. Mais sorte na próxima rodada!</div>
          </div>`;
        }
      })() : (isMyFinished ? (() => {
        const myRank = podium.find(p => p.id === myId);
        const myPlace = myRank ? myRank.place : (firstPlaceWinner && firstPlaceWinner.id === myId ? 1 : 2);
        if (myPlace === 1) {
          return `
          <div class="uno-user-section is-user-finished" id="uno-user-target" style="border:1.5px solid rgba(234,179,8,0.6);border-top:1.5px solid #fef08a;background:linear-gradient(135deg,rgba(234,179,8,0.2) 0%,rgba(255,255,255,0.04) 50%,rgba(15,23,42,0.22) 100%);text-align:center;padding:18px 14px;border-radius:24px;backdrop-filter:var(--glass-blur);-webkit-backdrop-filter:var(--glass-blur);box-shadow:inset 0 1.5px 1px rgba(255,255,255,0.4),0 12px 32px rgba(0,0,0,0.35);">
            <div style="font-size:2rem;margin-bottom:4px;">🥇</div>
            <div style="font-weight:900;font-size:1.1rem;color:#fef08a;">Você garantiu o 1º Lugar!</div>
            <div style="font-size:0.82rem;color:#cbd5e1;margin-top:4px;">Parabéns! Você zerou todas as suas cartas e garantiu <strong>+50 Botcoins</strong>! 🪙</div>
            <div style="font-size:0.75rem;color:#94a3b8;margin-top:8px;">Assistindo ao duelo dos outros jogadores pelo 2º Lugar... 👀</div>
          </div>`;
        } else {
          return `
          <div class="uno-user-section is-user-finished" id="uno-user-target" style="border:1.5px solid rgba(148,163,184,0.6);border-top:1.5px solid #cbd5e1;background:linear-gradient(135deg,rgba(148,163,184,0.18) 0%,rgba(255,255,255,0.04) 50%,rgba(15,23,42,0.22) 100%);text-align:center;padding:18px 14px;border-radius:24px;backdrop-filter:var(--glass-blur);-webkit-backdrop-filter:var(--glass-blur);box-shadow:inset 0 1.5px 1px rgba(255,255,255,0.4),0 12px 32px rgba(0,0,0,0.35);">
            <div style="font-size:2rem;margin-bottom:4px;">🥈</div>
            <div style="font-weight:900;font-size:1.1rem;color:#cbd5e1;">Você garantiu o 2º Lugar!</div>
            <div style="font-size:0.82rem;color:#cbd5e1;margin-top:4px;">Parabéns! Você zerou suas cartas e garantiu <strong>+25 Botcoins</strong>! 🪙</div>
            <div style="font-size:0.75rem;color:#94a3b8;margin-top:8px;">Aguardando o fechamento do pódio... 🏁</div>
          </div>`;
        }
      })() : `
      <div class="uno-user-section" id="uno-user-target">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;gap:8px;">
          <div style="font-weight:700;font-size:0.84rem;color:#f8fafc;">
            🃏 Sua Mão <span style="color:var(--text-muted);font-size:0.75rem;">(${userHand.length} cartas)</span>
          </div>
          ${canPassTurn ? '<button class="btn btn-uno-pass-inline" onclick="passUnoTurn()">Passar a Vez ⏭️</button>' : ''}
        </div>
        <div class="uno-hand-container">
          ${userCardsHtml}
        </div>
      </div>`)}

      <!-- Log de Jogadas -->
      <div class="uno-log-box">
        ${logEntries}
      </div>
  `;

  const existingWrapper = container.querySelector(".uno-arena-wrapper");
  const existingContent = existingWrapper && existingWrapper.querySelector(".uno-arena-content");
  if (existingWrapper && existingContent) {
    existingContent.innerHTML = innerArenaHtml;
  } else {
    container.innerHTML = `
      <div class="uno-arena-wrapper">
        <div id="uno-anim-layer" class="uno-anim-layer"></div>
        <div class="uno-arena-content">${innerArenaHtml}</div>
      </div>
    `;
  }
}

async function animateUnoTurn(container, prevState, nextState) {
  if (!nextState) return;
  const evt = nextState.last_event || nextState.last_action;
  if (!evt) return;

  try {
    if (!container.querySelector(".uno-arena-wrapper")) {
      renderUno(container, prevState || nextState);
      await sleep(30);
    }

    const layer = container.querySelector("#uno-anim-layer");
    const drawPileEl = container.querySelector("#uno-draw-pile-target");
    const discardPileEl = container.querySelector("#uno-discard-pile-target");
    const robotTargetEl = container.querySelector("#uno-robot-target");
    const guestTargetEl = container.querySelector("#uno-guest-target");
    const userTargetEl = container.querySelector("#uno-user-target");
    const wrapperEl = container.querySelector(".uno-arena-wrapper");

    if (!layer || !drawPileEl || !discardPileEl || !wrapperEl) {
      return;
    }

    const wrapperRect = wrapperEl.getBoundingClientRect();

    function getCenter(el) {
      if (!el) return { x: wrapperRect.width / 2, y: wrapperRect.height / 2 };
      const r = el.getBoundingClientRect();
      return {
        x: r.left - wrapperRect.left + r.width / 2,
        y: r.top - wrapperRect.top + r.height / 2,
      };
    }

    const drawCenter = getCenter(drawPileEl);
    const discardCenter = getCenter(discardPileEl);
    const robotCenter = getCenter(robotTargetEl);
    const userCenter = getCenter(userTargetEl);
    const guestCenter = guestTargetEl ? getCenter(guestTargetEl) : robotCenter;
    const tableCenter = { x: wrapperRect.width / 2, y: wrapperRect.height / 2 };

    const myId = getMyUserId();
    function getPlayerCenter(playerId) {
      if (playerId === "robot") return robotCenter;
      if (playerId === "user" || playerId === myId) return userCenter;
      return guestCenter;
    }

    // 1. AÇÃO: JOGAR CARTA (play)
    if (evt.action === "play" && evt.card) {
      const isMe = evt.player === "user" || evt.player === myId;

      // Se o robô comprou 1 carta do monte antes e ela serviu, mostra a compra primeiro!
      if (evt.drew_before_play) {
        const drawerPos = getPlayerCenter(evt.player);
        await animateCardFromDeck(layer, drawCenter, drawerPos, tableCenter, null, false, true);
        await sleep(180);
      }

      let fromCenter = getPlayerCenter(evt.player);
      if (isMe && evt.card.id) {
        const myCardEl = container.querySelector(`.uno-hand-item[data-card-id="${evt.card.id}"]`);
        if (myCardEl) {
          fromCenter = getCenter(myCardEl);
          myCardEl.style.transition = "opacity 0.16s ease, transform 0.16s ease";
          myCardEl.style.opacity = "0";
          myCardEl.style.transform = "translateY(-14px) scale(0.75)";
          myCardEl.style.pointerEvents = "none";
        }
      } else {
        const oppBox = evt.player === "robot" ? robotTargetEl : guestTargetEl;
        const oppBacks = oppBox ? oppBox.querySelectorAll(".uno-robot-card") : null;
        if (oppBacks && oppBacks.length > 0) {
          const lastBack = oppBacks[oppBacks.length - 1];
          fromCenter = getCenter(lastBack);
          lastBack.style.transition = "opacity 0.16s ease, transform 0.16s ease";
          lastBack.style.opacity = "0";
          lastBack.style.transform = "scale(0.6)";
        }
      }

      const flyCard = document.createElement("div");
      flyCard.className = "uno-flying-card";
      flyCard.innerHTML = svgUnoCard(evt.card, false, false);
      flyCard.style.left = `${fromCenter.x - 33}px`;
      flyCard.style.top = `${fromCenter.y - 48}px`;
      flyCard.style.zIndex = "95";
      layer.appendChild(flyCard);

      if (typeof GameSFX !== "undefined" && GameSFX.cardSwoosh) GameSFX.cardSwoosh();

      const dx = discardCenter.x - fromCenter.x;
      const dy = discardCenter.y - fromCenter.y;
      const landRot = Math.floor(Math.random() * 14) - 7;

      if (flyCard.animate) {
        const keyframes = isMe
          ? [
              { transform: "translate(0, 0) scale(1.06) rotate(-6deg)", opacity: 1 },
              { transform: `translate(${dx * 0.55}px, ${dy * 0.55 - 18}px) scale(1.18) rotate(2deg)`, opacity: 1, offset: 0.48 },
              { transform: `translate(${dx}px, ${dy}px) scale(1) rotate(${landRot}deg)`, opacity: 1 }
            ]
          : [
              { transform: "translate(0, 0) scale(0.76) rotate(14deg)", opacity: 0.92 },
              { transform: `translate(${dx * 0.45}px, ${dy * 0.45 - 10}px) scale(1.28) rotate(0deg)`, opacity: 1, offset: 0.46 },
              { transform: `translate(${dx}px, ${dy}px) scale(1) rotate(${landRot}deg)`, opacity: 1 }
            ];
        const flyAnim = flyCard.animate(keyframes, {
          duration: isMe ? 430 : 560,
          easing: "cubic-bezier(0.22, 1, 0.36, 1)",
          fill: "forwards"
        });
        await flyAnim.finished;
      } else {
        await sleep(420);
      }

      // Atualiza imediatamente a carta do topo da mesa ANTES de remover o card voador (evita piscar a carta antiga!)
      const topCardWrap = discardPileEl.querySelector(".uno-top-card-wrapper");
      if (topCardWrap) {
        topCardWrap.innerHTML = svgUnoCard(evt.card, false, false);
      }
      const newCol = evt.color || nextState.current_color;
      const newHex = UNO_COLOR_HEX[newCol] || "#22d3ee";
      const newColName = UNO_COLOR_NAMES[newCol] || newCol || "";
      discardPileEl.style.filter = `drop-shadow(0 0 14px ${newHex}88)`;
      const activeBadge = container.querySelector(".uno-active-color-badge");
      if (activeBadge && newColName) {
        activeBadge.style.borderColor = newHex;
        activeBadge.style.boxShadow = `0 0 16px ${newHex}55`;
        activeBadge.innerHTML = `
          <div class="uno-color-dot" style="background:${newHex};box-shadow:0 0 8px ${newHex};"></div>
          <span style="color:#f8fafc;font-weight:800;font-size:0.76rem;">${newColName.toUpperCase()}</span>
        `;
      }

      flyCard.remove();

      if (typeof GameSFX !== "undefined" && GameSFX.cardSnap) GameSFX.cardSnap();
      discardPileEl.classList.add("uno-card-bounce");
      setTimeout(() => discardPileEl.classList.remove("uno-card-bounce"), 500);

      let waitExtra = 320;
      if (evt.card.color === "wild") {
        if (typeof GameSFX !== "undefined" && GameSFX.wildBoom) GameSFX.wildBoom();
        spawnUnoColorWave(layer, discardCenter, newCol || "wild");
        if (evt.effect === "wild4") {
          const wTarget = evt.target || (isMe ? "robot" : "user");
          spawnUnoEffectStamp(layer, getPlayerCenter(wTarget), "💥 CURINGA +4!");
          waitExtra = 820;
        } else {
          spawnUnoEffectStamp(layer, tableCenter, `🌈 ${newColName.toUpperCase()}!`);
          waitExtra = 700;
        }
      } else if (evt.effect === "skip") {
        if (typeof GameSFX !== "undefined" && GameSFX.skip) GameSFX.skip();
        const skipTargetId = evt.target || evt.skipped_player || (isMe ? "robot" : "user");
        spawnUnoEffectStamp(layer, getPlayerCenter(skipTargetId), "🚫 BLOQUEADO!");
        waitExtra = 760;
      } else if (evt.effect === "reverse") {
        if (typeof GameSFX !== "undefined" && GameSFX.skip) GameSFX.skip();
        spawnUnoEffectStamp(layer, tableCenter, evt.plays_again ? "⇄ INVERTEU! JOGA DE NOVO!" : "⇄ SENTIDO INVERTIDO!");
        waitExtra = 780;
      } else if (evt.effect === "draw2") {
        if (typeof GameSFX !== "undefined" && GameSFX.skip) GameSFX.skip();
        const d2Target = evt.target || (isMe ? "robot" : "user");
        spawnUnoEffectStamp(layer, getPlayerCenter(d2Target), "💥 +2 CARTAS!");
        waitExtra = 740;
      }

      await sleep(waitExtra);

      // Se foi Bloqueio no 1v1 e o mesmo jogador joga novamente, exibe aviso visual claro antes da próxima carta!
      if (evt.effect === "skip" && evt.plays_again) {
        const againLabel = evt.player === "robot" ? "⚡ ROBÔ JOGA DE NOVO!" : "⚡ JOGUE DE NOVO!";
        spawnUnoEffectStamp(layer, getPlayerCenter(evt.player), againLabel);
        await sleep(520);
      }

      // Se a jogada gerou compra imediata embutida no evento
      if (evt.target && (evt.drawn_count > 0 || (evt.drawn_cards && evt.drawn_cards.length > 0))) {
        const isTargetUser = evt.target === "user" || evt.target === myId;
        const cardsList = evt.drawn_cards || Array(evt.drawn_count).fill(null);
        const toPos = getPlayerCenter(evt.target);

        for (let i = 0; i < cardsList.length; i++) {
          const cardObj = cardsList[i];
          await animateCardFromDeck(layer, drawCenter, toPos, tableCenter, cardObj, isTargetUser, cardsList.length > 1);
          if (i < cardsList.length - 1) await sleep(110);
        }
      }

      // Se houve penalidade imediata por esquecer de gritar UNO
      if (evt.penalty_drawn && evt.penalty_drawn.length > 0) {
        if (typeof GameSFX !== "undefined" && GameSFX.penaltyAlert) GameSFX.penaltyAlert();
        spawnUnoEffectStamp(layer, userCenter, "⚠️ PENALIDADE UNO (+2)!");
        await sleep(350);
        for (let cardObj of evt.penalty_drawn) {
          await animateCardFromDeck(layer, drawCenter, userCenter, tableCenter, cardObj, true, true);
          await sleep(110);
        }
      }

      // Se alguém gritou UNO
      if (evt.uno_shouted) {
        if (typeof GameSFX !== "undefined" && GameSFX.unoAlert) GameSFX.unoAlert();
        const shoutPos = getPlayerCenter(evt.player);
        const shouterName = evt.player === "robot" ? "ROBÔ" : (isMe ? "VOCÊ" : "ADVERSÁRIO");
        spawnUnoEffectStamp(layer, shoutPos, `🔥 ${shouterName} GRITOU UNO!`);
        await sleep(420);
      }
    }

    // 2. AÇÃO: COMPRA DO MONTE (draw)
    else if (evt.action === "draw") {
      const targetId = evt.target || evt.player;
      const isTargetUser = targetId === "user" || targetId === myId;
      const toPos = getPlayerCenter(targetId);
      const totalCards = Math.max(1, evt.drawn_count || (evt.drawn_cards && evt.drawn_cards.length) || 1);

      for (let i = 0; i < totalCards; i++) {
        let cardObj = (evt.drawn_cards && evt.drawn_cards[i]) || (i === 0 ? evt.card : null) || null;
        if (isTargetUser && !cardObj && i === totalCards - 1 && nextState && nextState.user_hand && nextState.user_hand.length > 0) {
          cardObj = nextState.user_hand[nextState.user_hand.length - 1];
        }
        await animateCardFromDeck(layer, drawCenter, toPos, tableCenter, cardObj, isTargetUser, totalCards > 1);
        if (i < totalCards - 1) {
          await sleep(110);
        }
      }
    }

    // 3. AÇÃO: PASSAR A VEZ (pass)
    else if (evt.action === "pass") {
      if (typeof GameSFX !== "undefined" && GameSFX.cardSlide) GameSFX.cardSlide();
      const passPos = getPlayerCenter(evt.player || "user");
      spawnUnoEffectStamp(layer, passPos, "⏭️ PASSOU A VEZ!");
      await sleep(340);
    }

    // 4. AÇÃO: GRITAR UNO (call_uno) — exibe carimbo rápido apenas para outros jogadores (o próprio já viu no clique)
    else if (evt.action === "call_uno") {
      const isMe = evt.player === "user" || evt.player === myId;
      if (!isMe) {
        if (typeof GameSFX !== "undefined" && GameSFX.unoAlert) GameSFX.unoAlert();
        const callPos = getPlayerCenter(evt.player || "user");
        spawnUnoEffectStamp(layer, callPos, `🔔 ${(evt.player_name || "OPONENTE").toUpperCase()} GRITOU UNO!`);
        await sleep(220);
      }
    }
  } catch (err) {
    console.error("[animateUnoTurn] Erro:", err);
  }
}


async function animateCardFromDeck(layer, fromPos, toPos, centerPos, cardObj, isUser, fastMode = false) {
  const cardEl = document.createElement("div");
  cardEl.className = "uno-flying-card";
  const hasFace = Boolean(isUser && cardObj);
  cardEl.innerHTML = hasFace ? svgUnoCard(cardObj, false, false) : svgUnoBackCard(false);
  cardEl.style.left = `${fromPos.x - 33}px`;
  cardEl.style.top = `${fromPos.y - 48}px`;
  cardEl.style.zIndex = "90";
  
  if (hasFace && cardObj.color) {
    const colHex = UNO_COLOR_HEX[cardObj.color] || "#22d3ee";
    cardEl.style.filter = `drop-shadow(0 8px 24px ${colHex}88) drop-shadow(0 14px 28px rgba(0,0,0,0.8))`;
  }
  layer.appendChild(cardEl);

  if (typeof GameSFX !== "undefined" && GameSFX.cardDraw) GameSFX.cardDraw();

  const dxCenter = centerPos.x - fromPos.x;
  const dyCenter = centerPos.y - fromPos.y;
  const dxDest = toPos.x - fromPos.x;
  const dyDest = toPos.y - fromPos.y;

  if (cardEl.animate) {
    // FASE 1: Sai do monte suavemente até o centro da tela, aumentando de escala
    const flyToCenter = cardEl.animate([
      { transform: "translate(0, 0) scale(0.7) rotate(-12deg)", opacity: 0.6 },
      { transform: `translate(${dxCenter}px, ${dyCenter}px) scale(${hasFace ? 1.6 : 1.25}) rotate(0deg)`, opacity: 1 }
    ], {
      duration: fastMode ? 280 : 420,
      easing: "cubic-bezier(0.18, 0.9, 0.3, 1.15)",
      fill: "forwards"
    });
    await flyToCenter.finished;

    // FASE 2: Fica em destaque e visível no centro da tela para o jogador ver qual carta comprou
    if (hasFace) {
      if (typeof GameSFX !== "undefined" && GameSFX.cardSnap) GameSFX.cardSnap();
      const hoverCenter = cardEl.animate([
        { transform: `translate(${dxCenter}px, ${dyCenter}px) scale(1.6) rotate(0deg)` },
        { transform: `translate(${dxCenter}px, ${dyCenter - 8}px) scale(1.65) rotate(1deg)` },
        { transform: `translate(${dxCenter}px, ${dyCenter}px) scale(1.6) rotate(0deg)` }
      ], {
        duration: fastMode ? 480 : 760,
        easing: "ease-in-out"
      });
      await hoverCenter.finished;
    } else {
      await new Promise(r => setTimeout(r, fastMode ? 180 : 340));
    }

    // FASE 3: Desliza fluidamente do centro até a mão do jogador
    if (typeof GameSFX !== "undefined" && GameSFX.cardSlide) GameSFX.cardSlide();
    const flyToDest = cardEl.animate([
      { transform: `translate(${dxCenter}px, ${dyCenter}px) scale(${hasFace ? 1.6 : 1.25}) rotate(0deg)`, opacity: 1 },
      { transform: `translate(${dxDest}px, ${dyDest}px) scale(0.9) rotate(${isUser ? 3 : -3}deg)`, opacity: 0.15 }
    ], {
      duration: fastMode ? 300 : 440,
      easing: "cubic-bezier(0.25, 1, 0.5, 1)",
      fill: "forwards"
    });
    await flyToDest.finished;
  } else {
    await new Promise(r => setTimeout(r, 600));
  }
  cardEl.remove();
}

function spawnUnoColorWave(layer, centerPos, color) {
  const hex = UNO_COLOR_HEX[color] || "#22d3ee";
  const wave = document.createElement("div");
  wave.className = "uno-color-wave";
  wave.style.left = `${centerPos.x}px`;
  wave.style.top = `${centerPos.y}px`;
  wave.style.borderColor = hex;
  wave.style.boxShadow = `0 0 35px ${hex}`;
  layer.appendChild(wave);
  if (wave.animate) {
    wave.animate([
      { transform: "translate(-50%, -50%) scale(0.2)", opacity: 0.9 },
      { transform: "translate(-50%, -50%) scale(2.8)", opacity: 0 }
    ], {
      duration: 650,
      easing: "ease-out"
    }).finished.then(() => wave.remove());
  } else {
    setTimeout(() => wave.remove(), 650);
  }
}

function spawnUnoEffectStamp(layer, pos, text) {
  const stamp = document.createElement("div");
  stamp.className = "uno-effect-stamp";
  stamp.textContent = text;
  stamp.style.left = `${pos.x}px`;
  stamp.style.top = `${pos.y}px`;
  layer.appendChild(stamp);
  if (stamp.animate) {
    stamp.animate([
      { transform: "translate(-50%, -50%) scale(0.3) rotate(-15deg)", opacity: 0 },
      { transform: "translate(-50%, -50%) scale(1.2) rotate(4deg)", opacity: 1, offset: 0.3 },
      { transform: "translate(-50%, -50%) scale(1) rotate(0deg)", opacity: 1, offset: 0.7 },
      { transform: "translate(-50%, -50%) scale(1.1)", opacity: 0, offset: 1 }
    ], {
      duration: 800,
      easing: "cubic-bezier(0.22, 1, 0.36, 1)"
    }).finished.then(() => stamp.remove());
  } else {
    setTimeout(() => stamp.remove(), 800);
  }
}

// ============================================================================
// JOGO 8: SHOW DO MILHÃO (SHOW DO ROBÔ MILIONÁRIO)
// ============================================================================
function renderMillionaire(container, st) {
  const isFinished = st.status === "finished";
  const isSpeaking = Boolean(window.IS_ROBOT_SPEAKING || window.MILLIONAIRE_BUSY_ANSWER);
  const currTier = parseInt(st.current_tier || 0);
  const q = st.current_question || {};
  const opts = q.options || ["Opção A", "Opção B", "Opção C", "Opção D"];
  const eliminated = st.eliminated_options || [];
  const lifelines = st.lifelines || {};
  const currentPrizeFmt = st.current_prize_formatted || "R$ 1.000";
  const prizeWon = parseInt(st.prize_won || 0);
  const prizeWonFmt = `R$ ${prizeWon.toLocaleString("pt-BR")}`;
  const userWon = st.winner === "user";
  const wonMillion = prizeWon >= 1000000;

  let bannerHtml = "";
  if (isFinished) {
    bannerHtml = `
      <div class="turn-banner" style="background:${userWon ? (wonMillion ? 'linear-gradient(135deg,rgba(234,179,8,0.35),rgba(168,85,247,0.4))' : 'linear-gradient(135deg,rgba(16,185,129,0.3),rgba(6,78,59,0.5))') : 'linear-gradient(135deg,rgba(239,68,68,0.3),rgba(127,29,29,0.5))'};border-color:${userWon ? (wonMillion ? '#facc15' : 'var(--green)') : 'var(--red)'};margin-bottom:12px;text-align:center;padding:14px;">
        <div style="font-size:1.25rem;font-weight:900;">${wonMillion ? "🏆 VOCÊ GANHOU 1 MILHÃO DE REAIS!" : (userWon ? "🎉 VOCÊ PAROU E GARANTIU O PRÊMIO!" : "❌ VOCÊ ERROU A RESPOSTA!")}</div>
        <div style="font-size:0.95rem;color:#f8fafc;margin-top:6px;font-weight:700;">Prêmio Final: <span style="color:#fde047;font-size:1.15rem;">${prizeWonFmt}</span></div>
        <div style="font-size:0.8rem;color:#cbd5e1;margin-top:4px;">${wonMillion ? "Gênio absoluto! Você respondeu todas as 16 perguntas corretamente!" : (userWon ? "Parada estratégica inteligente! O dinheiro está garantido." : "Você levou metade do acumulado para casa. Tente novamente!")}</div>
        <button class="btn btn-cyan btn-sm" style="margin-top:12px;" onclick="restartCurrentGame()">Jogar Novamente 🔄</button>
      </div>
    `;
  } else {
    bannerHtml = `
      <div class="turn-banner" style="background:linear-gradient(135deg,rgba(59,130,246,0.25),rgba(147,51,234,0.25));border-color:rgba(147,51,234,0.5);margin-bottom:12px;display:flex;justify-content:space-between;align-items:center;">
        <div>
          <span style="font-size:0.75rem;color:#94a3b8;text-transform:uppercase;font-weight:700;">Pergunta ${currTier + 1} de 16</span>
          <div style="font-size:1.15rem;font-weight:900;color:#fde047;letter-spacing:0.5px;">Valendo ${currentPrizeFmt}</div>
          ${isSpeaking ? '<div style="font-size:0.7rem;color:#38bdf8;margin-top:2px;font-weight:700;display:flex;align-items:center;gap:4px;"><span>🗣️ Robô falando... aguarde</span></div>' : ''}
        </div>
        <button class="btn btn-ghost btn-sm" style="color:#ef4444;border:1px solid rgba(239,68,68,0.4);padding:6px 10px;font-size:0.75rem;" onclick="sendMillionaireAction('stop')" ${isSpeaking ? 'disabled' : ''}>
          🛑 Parar (${prizeWon > 0 ? prizeWonFmt : 'R$ 500'})
        </button>
      </div>
    `;
  }

  // Escada de Prêmios (Pills horizontais com scroll suave)
  const prizes = st.prizes || [1000, 2000, 3000, 4000, 5000, 10000, 20000, 30000, 40000, 50000, 100000, 200000, 300000, 400000, 500000, 1000000];
  const ladderHtml = `
    <div style="display:flex;gap:6px;overflow-x:auto;padding-bottom:8px;margin-bottom:12px;scrollbar-width:none;">
      ${prizes.map((p, idx) => {
        const isCurrent = idx === currTier && !isFinished;
        const isPassed = idx < currTier;
        const isMil = idx === 15;
        let bg = "rgba(15,23,42,0.6)";
        let border = "rgba(255,255,255,0.1)";
        let color = "#94a3b8";

        if (isCurrent) {
          bg = "linear-gradient(135deg,#f59e0b,#d97706)";
          border = "#fbbf24";
          color = "#000";
        } else if (isPassed) {
          bg = "rgba(16,185,129,0.2)";
          border = "rgba(16,185,129,0.5)";
          color = "#6ee7b7";
        } else if (isMil) {
          border = "rgba(234,179,8,0.5)";
          color = "#fde047";
        }

        const label = p >= 1000000 ? "1 MILHÃO" : (p >= 1000 ? `${p/1000}K` : p);
        return `
          <div style="flex:0 0 auto;padding:4px 8px;border-radius:12px;background:${bg};border:1px solid ${border};color:${color};font-size:0.68rem;font-weight:${isCurrent ? '900' : '600'};text-align:center;">
            ${isMil ? '🏆 ' : ''}${label}
          </div>
        `;
      }).join("")}
    </div>
  `;

  // Barra de Ajudas (Cartas, Universitários/Robô, Pular)
  const lifelinesHtml = isFinished ? "" : `
    <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-bottom:14px;">
      <button class="btn btn-ghost" style="padding:8px 4px;font-size:0.75rem;border-radius:12px;border:1px solid ${lifelines.cards ? 'rgba(56,189,248,0.4)' : 'rgba(255,255,255,0.06)'};opacity:${(lifelines.cards && !isSpeaking) ? '1' : '0.4'};flex-direction:column;gap:3px;cursor:${isSpeaking ? 'not-allowed' : 'pointer'};" onclick="sendMillionaireAction('use_cards')" ${(!lifelines.cards || isSpeaking) ? 'disabled' : ''}>
        <span style="font-size:1.2rem;">🃏</span>
        <span>Cartas</span>
        <span style="font-size:0.62rem;color:#38bdf8;">${lifelines.cards ? 'Disponível' : 'Usado'}</span>
      </button>

      <button class="btn btn-ghost" style="padding:8px 4px;font-size:0.75rem;border-radius:12px;border:1px solid ${lifelines.audience ? 'rgba(168,85,247,0.4)' : 'rgba(255,255,255,0.06)'};opacity:${(lifelines.audience && !isSpeaking) ? '1' : '0.4'};flex-direction:column;gap:3px;cursor:${isSpeaking ? 'not-allowed' : 'pointer'};" onclick="sendMillionaireAction('use_audience')" ${(!lifelines.audience || isSpeaking) ? 'disabled' : ''}>
        <span style="font-size:1.2rem;">🤖</span>
        <span>Dica do Robô</span>
        <span style="font-size:0.62rem;color:#c084fc;">${lifelines.audience ? 'Disponível' : 'Usado'}</span>
      </button>

      <button class="btn btn-ghost" style="padding:8px 4px;font-size:0.75rem;border-radius:12px;border:1px solid ${(lifelines.skip || 0) > 0 ? 'rgba(34,197,94,0.4)' : 'rgba(255,255,255,0.06)'};opacity:${((lifelines.skip || 0) > 0 && !isSpeaking) ? '1' : '0.4'};flex-direction:column;gap:3px;cursor:${isSpeaking ? 'not-allowed' : 'pointer'};" onclick="sendMillionaireAction('use_skip')" ${(((lifelines.skip || 0) <= 0) || isSpeaking) ? 'disabled' : ''}>
        <span style="font-size:1.2rem;">⏭️</span>
        <span>Pular</span>
        <span style="font-size:0.62rem;color:#4ade80;">${(lifelines.skip || 0) > 0 ? '1 Restante' : 'Esgotado'}</span>
      </button>
    </div>
  `;

  // Caixa da Pergunta Atual
  const questionCardHtml = isFinished ? "" : `
    <div style="background:rgba(15,23,42,0.85);border:1px solid rgba(147,51,234,0.35);border-radius:16px;padding:16px 14px;margin-bottom:14px;box-shadow:0 8px 24px rgba(0,0,0,0.3);position:relative;overflow:hidden;">
      <div style="position:absolute;top:0;left:0;right:0;height:3px;background:linear-gradient(90deg,#3b82f6,#a855f7,#ec4899);"></div>
      <div style="font-size:0.72rem;color:#a855f7;font-weight:800;letter-spacing:1px;text-transform:uppercase;margin-bottom:6px;">Pergunta do Robô</div>
      <div style="font-size:1.02rem;font-weight:700;color:#f8fafc;line-height:1.45;">
        ${escapeHtml(q.question || "Carregando pergunta...")}
      </div>
    </div>
  `;

  // Alternativas A, B, C, D
  const letters = ["A", "B", "C", "D"];
  const optionsHtml = isFinished ? "" : `
    <div style="display:flex;flex-direction:column;gap:9px;margin-bottom:14px;">
      ${opts.map((optText, idx) => {
        const isEliminated = eliminated.includes(idx);
        if (isEliminated) {
          return `
            <div style="padding:12px 14px;border-radius:14px;background:rgba(15,23,42,0.3);border:1px dashed rgba(255,255,255,0.08);opacity:0.25;display:flex;align-items:center;gap:12px;">
              <span style="font-weight:900;color:#64748b;font-size:0.95rem;">${letters[idx]}</span>
              <span style="font-size:0.88rem;color:#64748b;text-decoration:line-through;">${escapeHtml(optText)}</span>
            </div>
          `;
        }
        return `
          <button type="button" class="millionaire-option-btn" style="width:100%;text-align:left;padding:12px 14px;border-radius:14px;background:linear-gradient(135deg,rgba(30,41,59,0.7),rgba(15,23,42,0.85));border:1px solid rgba(255,255,255,0.12);color:#f8fafc;display:flex;align-items:center;gap:12px;cursor:${isSpeaking ? 'not-allowed' : 'pointer'};opacity:${isSpeaking ? '0.6' : '1'};transition:all 0.2s;" onclick="sendMillionaireAnswer(${idx})" ${isSpeaking ? 'disabled' : ''}>
            <span style="display:inline-flex;align-items:center;justify-content:center;width:28px;height:28px;border-radius:50%;background:rgba(147,51,234,0.3);border:1px solid rgba(168,85,247,0.5);color:#c084fc;font-weight:900;font-size:0.85rem;flex-shrink:0;">
              ${letters[idx]}
            </span>
            <span style="font-size:0.9rem;font-weight:600;line-height:1.3;flex:1;">
              ${escapeHtml(optText)}
            </span>
          </button>
        `;
      }).join("")}
    </div>
  `;

  // Histórico / Log do Jogo
  const logs = (st.log || []).slice(0, 4);
  const logHtml = `
    <div style="background:rgba(2,6,23,0.5);border-radius:12px;padding:10px;font-size:0.75rem;color:#94a3b8;line-height:1.4;">
      <div style="font-size:0.68rem;font-weight:800;color:#64748b;text-transform:uppercase;margin-bottom:4px;">Histórico da Partida</div>
      ${logs.map(l => `<div style="margin-bottom:3px;">${escapeHtml(l)}</div>`).join("")}
    </div>
  `;

  container.innerHTML = `
    <div style="padding:4px 2px;">
      ${bannerHtml}
      ${ladderHtml}
      ${lifelinesHtml}
      ${questionCardHtml}
      ${optionsHtml}
      ${logHtml}
    </div>
  `;
}

window.MILLIONAIRE_BUSY_ANSWER = false;

function sendMillionaireAction(action) {
  if (window.IS_ROBOT_SPEAKING || window.MILLIONAIRE_BUSY_ANSWER) {
    haptic(15);
    showToast("🗣️ Aguarde o robô terminar de falar...");
    return;
  }
  haptic(25);
  window.MILLIONAIRE_BUSY_ANSWER = true;
  if (CURRENT_GAME && window.APP_STATE.activeGames[CURRENT_GAME]) {
    renderGameArena(CURRENT_GAME, window.APP_STATE.activeGames[CURRENT_GAME]);
  }
  sendGameAction("millionaire", action, {});
  setTimeout(() => {
    window.MILLIONAIRE_BUSY_ANSWER = false;
    if (CURRENT_GAME === "millionaire" && !IS_ANIMATING && window.APP_STATE.activeGames[CURRENT_GAME]) {
      renderGameArena(CURRENT_GAME, window.APP_STATE.activeGames[CURRENT_GAME]);
    }
  }, 1200);
}

function sendMillionaireAnswer(index) {
  if (window.IS_ROBOT_SPEAKING || window.MILLIONAIRE_BUSY_ANSWER) {
    haptic(15);
    showToast("🗣️ Aguarde o robô terminar de falar...");
    return;
  }
  window.MILLIONAIRE_BUSY_ANSWER = true;
  haptic(35);

  // Feedback visual no botão clicado
  const btns = document.querySelectorAll(".millionaire-option-btn");
  if (btns && btns[index]) {
    btns[index].style.background = "linear-gradient(135deg,rgba(234,179,8,0.4),rgba(202,138,4,0.6))";
    btns[index].style.borderColor = "#facc15";
  }
  showToast("Você escolheu a sua resposta final!");

  // Desativa os botões imediatamente para evitar múltiplos cliques
  btns.forEach(b => {
    b.disabled = true;
    b.style.pointerEvents = "none";
    b.style.opacity = "0.5";
  });

  sendGameAction("millionaire", "answer", { option_index: index });
  setTimeout(() => {
    window.MILLIONAIRE_BUSY_ANSWER = false;
    if (CURRENT_GAME === "millionaire" && !IS_ANIMATING && window.APP_STATE.activeGames[CURRENT_GAME]) {
      renderGameArena(CURRENT_GAME, window.APP_STATE.activeGames[CURRENT_GAME]);
    }
  }, 1500);
}

// ============================================================================
// MÓDULO AI RPG • CRÔNICAS D20 (MESTRE GROQ + COMPANHEIRO GEMINI + D20 LCD)
// ============================================================================
let AI_RPG_BUSY = false;
let AI_RPG_FORCE_HUB = false;
let AI_RPG_SELECTED_THEME = "medieval";
let AI_RPG_ROLLING_ANIM = null; // { result, actor, until }
let _rpgPhoneAudioEl = null;

const DEFAULT_RPG_THEMES = [
  {
    id: "medieval",
    name: "Reinos Arcanos de Eldoria",
    short: "Eldoria Medieval",
    emoji: "🐉",
    default_class: "Guerreiro(a) Errante",
    world_context:
      "Fantasia medieval épica em Eldoria, onde ruínas antigas guardam relíquias de dragões adormecidos, guildas de aventureiros disputam contratos perigosos e uma névoa púrpura começou a corromper a Floresta de Âmbar.",
  },
  {
    id: "cyberpunk",
    name: "Neo-Palmas 2099",
    short: "Neo-Palmas 2099",
    emoji: "🌆",
    default_class: "Mercenário(a) Netrunner",
    world_context:
      "Metrópole cyberpunk iluminada por hologramas e chuva ácida no ano 2099. Megacorporações controlam implantes neurais e satélites orbitais, enquanto mercenários e autômatos rebeldes investigam um código secreto capaz de libertar as IAs.",
  },
  {
    id: "space",
    name: "Fronteira Estelar Órion",
    short: "Fronteira Órion",
    emoji: "🚀",
    default_class: "Capitão(ã) Explorador(a)",
    world_context:
      "Ficção científica espacial na Nebulosa de Órion. A bordo de uma corveta estelar independente, exploradores recebem um sinal de socorro vindo de uma estação alienígena abandonada à beira de uma anomalia gravitacional.",
  },
  {
    id: "mystery",
    name: "Crônicas da Mansão Carmesim",
    short: "Mansão Carmesim",
    emoji: "🕵️",
    default_class: "Investigador(a) do Oculto",
    world_context:
      "Suspense investigativo e mistério sobrenatural em uma cidade costeira enevoada do século XIX, onde relógios pararam à meia-noite e artefatos mecânicos ganharam consciência própria dentro de uma mansão ancestral.",
  },
  {
    id: "custom",
    name: "Mundo Personalizado",
    short: "Mundo Livre",
    emoji: "✍️",
    default_class: "Aventureiro(a) Livre",
    world_context: "",
  },
];

function svgRpgD20(val = 20, isRolling = false) {
  const num = val || 20;
  const isCrit = !isRolling && num === 20;
  const isFail = !isRolling && num === 1;
  const stroke = isRolling
    ? "#22d3ee"
    : isCrit
    ? "#facc15"
    : isFail
    ? "#ef4444"
    : "#38bdf8";
  const fillOuter = isRolling
    ? "#312e81"
    : isCrit
    ? "#78350f"
    : isFail
    ? "#7f1d1d"
    : "#0f172a";
  const fillInner = isRolling
    ? "#4c1d95"
    : isCrit
    ? "#b45309"
    : isFail
    ? "#991b1b"
    : "#155e75";
  const textCol = isCrit ? "#fef08a" : isFail ? "#fca5a5" : "#ffffff";

  return `
    <div class="rpg-d20-badge ${isRolling ? "rolling" : ""} ${isCrit ? "crit-20" : ""} ${isFail ? "crit-1" : ""}">
      <svg viewBox="0 0 100 100" width="66" height="66">
        <polygon points="50,5 91,28 91,72 50,95 9,72 9,28" fill="${fillOuter}" stroke="${stroke}" stroke-width="3" stroke-linejoin="round"/>
        <polygon points="50,20 77,67 23,67" fill="${fillInner}" stroke="${stroke}" stroke-width="2.2" stroke-linejoin="round"/>
        <line x1="50" y1="5" x2="50" y2="20" stroke="${stroke}" stroke-width="2"/>
        <line x1="91" y1="28" x2="50" y2="20" stroke="${stroke}" stroke-width="1.8"/>
        <line x1="9" y1="28" x2="50" y2="20" stroke="${stroke}" stroke-width="1.8"/>
        <line x1="91" y1="28" x2="77" y2="67" stroke="${stroke}" stroke-width="1.8"/>
        <line x1="91" y1="72" x2="77" y2="67" stroke="${stroke}" stroke-width="2"/>
        <line x1="50" y1="95" x2="77" y2="67" stroke="${stroke}" stroke-width="1.8"/>
        <line x1="9" y1="28" x2="23" y2="67" stroke="${stroke}" stroke-width="1.8"/>
        <line x1="9" y1="72" x2="23" y2="67" stroke="${stroke}" stroke-width="2"/>
        <line x1="50" y1="95" x2="23" y2="67" stroke="${stroke}" stroke-width="1.8"/>
        <circle cx="50" cy="51" r="16" fill="rgba(3,7,18,0.86)" stroke="${stroke}" stroke-width="1.8"/>
        <text x="50" y="52" fill="${textCol}" font-size="${String(num).length > 1 ? "17" : "19"}" font-weight="900" text-anchor="middle" dominant-baseline="central">${isRolling ? "?" : num}</text>
      </svg>
    </div>
  `;
}

async function openAiRpgArena() {
  const speechCard = document.getElementById("arena-speech-card");
  if (speechCard) speechCard.style.display = "none";

  const arenaBody = document.getElementById("arena-body");
  if (arenaBody) {
    arenaBody.innerHTML = `<div class="card" style="text-align:center;padding:26px;">🐉 Carregando grimório de campanhas...</div>`;
  }

  const res = await apiGet("/api/app/rpg/state");
  if (res && res.success) {
    window.APP_STATE.rpg = {
      active_campaign: res.active_campaign || null,
      saved_campaigns: res.saved_campaigns || [],
      themes: res.themes || DEFAULT_RPG_THEMES,
      status_hint: "",
    };
  } else if (!window.APP_STATE.rpg) {
    window.APP_STATE.rpg = {
      active_campaign: null,
      saved_campaigns: [],
      themes: DEFAULT_RPG_THEMES,
      status_hint: "",
    };
  }
  AI_RPG_FORCE_HUB = false;
  renderAiRpg();
}

window.onRpgServerUpdate = function (msg) {
  if (CURRENT_GAME !== "ai_rpg") return;
  if (msg && msg.active_campaign) {
    AI_RPG_FORCE_HUB = false;
  }
  if (msg && msg.playback_state) {
    window.RPG_AUDIO_STATE = {
      ...(window.RPG_AUDIO_STATE || {}),
      ...msg.playback_state,
    };
  }
  renderAiRpg();
};

window.onRpgDiceRoll = function (roll, campaign) {
  if (!roll) return;
  if (CURRENT_GAME !== "ai_rpg") return;
  haptic([35, 30, 55, 30, 80]);
  GameSFX.diceShake();

  AI_RPG_ROLLING_ANIM = {
    result: roll.result,
    actor: roll.actor || "Aventureiro",
    until: Date.now() + 3300,
  };
  renderAiRpg();

  // Anima números rápidos no D20 do app até cravar no resultado real
  const badgeText = () => document.querySelector(".rpg-d20-badge svg text");
  let ticks = 0;
  const iv = setInterval(() => {
    ticks++;
    const tEl = badgeText();
    if (!tEl || ticks > 20) {
      clearInterval(iv);
      return;
    }
    tEl.textContent = String(Math.floor(Math.random() * 20) + 1);
  }, 110);

  setTimeout(() => {
    clearInterval(iv);
    AI_RPG_ROLLING_ANIM = null;
    if (roll.result === 20) {
      GameSFX.victory();
      spawnParticles("✨", 7);
      showToast(`🌟 CRÍTICO NATURAL! D20 cravou 20!`);
    } else if (roll.result === 1) {
      GameSFX.penaltyAlert();
      showToast(`💀 FALHA CRÍTICA! D20 caiu em 1!`);
    } else {
      GameSFX.diceHit();
      showToast(`🎲 D20 rolou ${roll.result}!`);
    }
    if (CURRENT_GAME === "ai_rpg") {
      renderAiRpg();
    }
  }, 2450);
};

window.RPG_AUDIO_STATE = window.RPG_AUDIO_STATE || {
  status: "stopped",
  text: "",
  audioId: "",
  role: "gm",
  playedMs: 0,
  durationMs: 0,
};

window.onRpgAudioEvent = function (msg) {
  if (!msg) return;

  if (msg.event === "rpg_audio_paused") {
    window.RPG_AUDIO_STATE.status = "paused";
    if (msg.played_ms !== undefined) window.RPG_AUDIO_STATE.playedMs = msg.played_ms;
    if (_rpgPhoneAudioEl) {
      try {
        _rpgPhoneAudioEl.pause();
      } catch (_) {}
    }
    if (CURRENT_GAME === "ai_rpg") renderAiRpg();
    return;
  }

  if (msg.event === "rpg_audio_stopped") {
    window.RPG_AUDIO_STATE.status = "stopped";
    if (_rpgPhoneAudioEl) {
      try {
        _rpgPhoneAudioEl.pause();
        _rpgPhoneAudioEl = null;
      } catch (_) {}
    }
    if (CURRENT_GAME === "ai_rpg") renderAiRpg();
    return;
  }

  if (msg.event === "rpg_audio" || msg.url) {
    window.RPG_AUDIO_STATE.status = "playing";
    if (msg.audio_id) window.RPG_AUDIO_STATE.audioId = msg.audio_id;
    if (msg.text) window.RPG_AUDIO_STATE.text = msg.text;
    if (msg.role) window.RPG_AUDIO_STATE.role = msg.role;
    if (msg.duration_ms) window.RPG_AUDIO_STATE.durationMs = msg.duration_ms;

    // Tanto o Mestre quanto o Luquinhas falam direto pelo alto-falante físico do robô.
    // O app toca apenas se o robô estiver offline ou se o usuário ativou o áudio no app.
    const shouldPlay = !msg.robot_online || Boolean(window.APP_STATE.rpgPhoneAudio);
    if (shouldPlay && msg.url) {
      try {
        if (_rpgPhoneAudioEl) {
          _rpgPhoneAudioEl.pause();
          _rpgPhoneAudioEl = null;
        }
        _rpgPhoneAudioEl = new Audio(msg.url);
        _rpgPhoneAudioEl.play().catch(() => {});
      } catch (_) {}
    }
    if (CURRENT_GAME === "ai_rpg") renderAiRpg();
  }
};

window.toggleRpgNarrationAudio = async function (idx, ev) {
  if (ev) {
    ev.stopPropagation();
    ev.preventDefault();
  }
  haptic(25);
  const camp = window.APP_STATE && window.APP_STATE.rpg && window.APP_STATE.rpg.active_campaign;
  const logs = (camp && Array.isArray(camp.display_log)) ? camp.display_log : [];
  const entry = logs[idx];
  if (!entry) return;

  const text = (entry.content || "").trim();
  if (!text) return;

  const curAudioText = (window.RPG_AUDIO_STATE && window.RPG_AUDIO_STATE.text) || "";
  const isSameText = (curAudioText.trim() === text);
  const curStatus = isSameText ? (window.RPG_AUDIO_STATE.status || "stopped") : "stopped";

  if (curStatus === "playing") {
    // Pausar
    window.RPG_AUDIO_STATE.status = "paused";
    if (_rpgPhoneAudioEl) {
      try { _rpgPhoneAudioEl.pause(); } catch (_) {}
    }
    renderAiRpg();
    try {
      await apiPost("/api/app/rpg/action", { action: "pause_audio" });
      showToast("⏸️ Narração pausada no robô.");
    } catch (err) {
      console.warn("Erro ao pausar narração:", err);
    }
  } else if (curStatus === "paused") {
    // Retomar
    window.RPG_AUDIO_STATE.status = "playing";
    renderAiRpg();
    try {
      showToast("▶️ Continuando narração...");
      await apiPost("/api/app/rpg/action", { action: "resume_audio" });
    } catch (err) {
      console.warn("Erro ao retomar narração:", err);
    }
  } else {
    // Iniciar ou repetir narração deste card
    window.RPG_AUDIO_STATE = {
      status: "playing",
      text: text,
      role: entry.speaker === "companion" ? "companion" : "gm",
      msgIdx: idx,
    };
    renderAiRpg();
    try {
      showToast("🔊 Narrando no robô...");
      await apiPost("/api/app/rpg/action", {
        action: "play_narration",
        text: text,
        voice_role: entry.speaker === "companion" ? "companion" : "gm",
      });
    } catch (err) {
      console.warn("Erro ao reproduzir narração:", err);
    }
  }
};

function toggleRpgPhoneAudio() {
  haptic(20);
  window.APP_STATE.rpgPhoneAudio = !window.APP_STATE.rpgPhoneAudio;
  if (!window.APP_STATE.rpgPhoneAudio && _rpgPhoneAudioEl) {
    try {
      _rpgPhoneAudioEl.pause();
    } catch (_) {}
  }
  showToast(
    window.APP_STATE.rpgPhoneAudio
      ? "📱 Vozes do RPG ativadas também no celular!"
      : "🤖 Vozes do RPG apenas no alto-falante do robô."
  );
  renderAiRpg();
}

function selectRpgTheme(themeId) {
  haptic(15);
  const draftHero = document.getElementById("rpg-hero-name")?.value || "";
  const draftSkills = document.getElementById("rpg-hero-skills")?.value || "";
  const draftBackstory = document.getElementById("rpg-hero-backstory")?.value || "";
  const draftWorld = document.getElementById("rpg-custom-world")?.value || "";
  AI_RPG_SELECTED_THEME = themeId;
  renderAiRpg();
  const hEl = document.getElementById("rpg-hero-name");
  const cEl = document.getElementById("rpg-hero-class");
  const sEl = document.getElementById("rpg-hero-skills");
  const bEl = document.getElementById("rpg-hero-backstory");
  const wEl = document.getElementById("rpg-custom-world");
  if (hEl && draftHero) hEl.value = draftHero;
  if (sEl && draftSkills) sEl.value = draftSkills;
  if (bEl && draftBackstory) bEl.value = draftBackstory;
  if (wEl && draftWorld) wEl.value = draftWorld;
  const preset = DEFAULT_RPG_THEMES.find((t) => t.id === themeId) || DEFAULT_RPG_THEMES[0];
  if (cEl) cEl.value = preset.default_class;
}

function openRpgHubCreator() {
  haptic(20);
  AI_RPG_FORCE_HUB = true;
  renderAiRpg();
}

function returnToActiveRpg() {
  haptic(20);
  AI_RPG_FORCE_HUB = false;
  renderAiRpg();
}

async function createNewRpgCampaign() {
  if (AI_RPG_BUSY) return;
  haptic(30);

  const preset = DEFAULT_RPG_THEMES.find((t) => t.id === AI_RPG_SELECTED_THEME) || DEFAULT_RPG_THEMES[0];
  const u = (window.APP_STATE && window.APP_STATE.currentUser) || {};
  const defaultHero = u.speaker_name || u.name || u.username || "Aventureiro";

  const heroName = (document.getElementById("rpg-hero-name")?.value || defaultHero).trim();
  const heroClass = (document.getElementById("rpg-hero-class")?.value || preset.default_class).trim();
  const heroSkills = (document.getElementById("rpg-hero-skills")?.value || "").trim();
  const heroBackstory = (document.getElementById("rpg-hero-backstory")?.value || "").trim();
  const customWorld = (document.getElementById("rpg-custom-world")?.value || "").trim();
  const customTitle = (document.getElementById("rpg-custom-title")?.value || "").trim();

  if (AI_RPG_SELECTED_THEME === "custom" && !customWorld) {
    showToast("✍️ Descreva brevemente o cenário do seu Mundo Livre!");
    return;
  }

  AI_RPG_BUSY = true;
  AI_RPG_FORCE_HUB = false;
  const arenaBody = document.getElementById("arena-body");
  if (arenaBody) {
    arenaBody.innerHTML = `
      <div class="card rpg-loading-card">
        <div style="font-size:2.4rem;margin-bottom:8px;">🧙‍♂️ ✨ 🤖</div>
        <h3 style="font-size:1rem;font-weight:900;color:#fef08a;margin-bottom:6px;">Forjando sua Nova Campanha...</h3>
        <p style="font-size:0.8rem;color:#cbd5e1;line-height:1.45;">
          <strong>Gemini</strong> está criando a ficha de aventureiro do Luquinhas e o <strong>Mestre (Groq)</strong> está preparando a cena inicial!
        </p>
      </div>
    `;
  }

  const res = await apiPost("/api/app/rpg/start", {
    mode: "new",
    theme_id: AI_RPG_SELECTED_THEME === "custom" ? "medieval" : AI_RPG_SELECTED_THEME,
    title: customTitle || (AI_RPG_SELECTED_THEME === "custom" ? "✍️ Crônica Autoral" : `${preset.emoji} ${preset.name}`),
    custom_world: customWorld,
    hero_name: heroName,
    hero_class: heroClass,
    hero_skills: heroSkills,
    hero_backstory: heroBackstory,
  });

  AI_RPG_BUSY = false;
  if (res && res.success) {
    window.APP_STATE.rpg = {
      ...(window.APP_STATE.rpg || {}),
      active_campaign: res.active_campaign || null,
      saved_campaigns: res.saved_campaigns || [],
      status_hint: "",
    };
  }
  renderAiRpg();
}

async function resumeSavedRpgCampaign(campaignId) {
  if (AI_RPG_BUSY || !campaignId) return;
  haptic(30);
  AI_RPG_BUSY = true;
  AI_RPG_FORCE_HUB = false;

  const arenaBody = document.getElementById("arena-body");
  if (arenaBody) {
    arenaBody.innerHTML = `
      <div class="card rpg-loading-card">
        <div style="font-size:2.3rem;margin-bottom:8px;">📜 🧙‍♂️</div>
        <h3 style="font-size:1rem;font-weight:900;color:#fef08a;margin-bottom:6px;">Reabrindo o Grimório...</h3>
        <p style="font-size:0.8rem;color:#cbd5e1;line-height:1.45;">
          Carregando resumo contínuo da memória e pedindo ao Mestre para recapitular onde vocês pararam!
        </p>
      </div>
    `;
  }

  const res = await apiPost("/api/app/rpg/start", {
    mode: "load",
    campaign_id: campaignId,
  });

  AI_RPG_BUSY = false;
  if (res && res.success) {
    window.APP_STATE.rpg = {
      ...(window.APP_STATE.rpg || {}),
      active_campaign: res.active_campaign || null,
      saved_campaigns: res.saved_campaigns || [],
      status_hint: "",
    };
  }
  renderAiRpg();
}

async function deleteSavedRpgCampaign(campaignId) {
  if (AI_RPG_BUSY || !campaignId) return;
  haptic(25);
  const res = await apiPost("/api/app/rpg/action", {
    action: "delete_campaign",
    campaign_id: campaignId,
  });
  if (res && res.success) {
    window.APP_STATE.rpg = {
      ...(window.APP_STATE.rpg || {}),
      active_campaign: res.active_campaign || null,
      saved_campaigns: res.saved_campaigns || [],
    };
    showToast("🗑️ Campanha removida.");
    renderAiRpg();
  }
}

async function submitRpgPlayerAction() {
  if (AI_RPG_BUSY) return;
  const rpgState = window.APP_STATE.rpg || {};
  const camp = rpgState.active_campaign;
  if (!camp) return;

  if (camp.turn_phase !== "PLAYER_TURN") {
    showToast("⏳ Aguarde o turno atual terminar!");
    return;
  }

  const inp = document.getElementById("rpg-action-input");
  const text = (inp ? inp.value : "").trim();
  if (!text) {
    showToast("⚔️ Digite o que o seu personagem vai fazer!");
    return;
  }

  haptic(25);
  if (inp) inp.value = "";
  AI_RPG_BUSY = true;

  // Atualização otimista imediata na tela
  const compNameRef = (camp.companion_sheet && camp.companion_sheet.name) || "Luquinhas";
  const isCompanionCalled = /\b(?:luquinha|luquinhas|companheiro|me ajuda|ajuda|socorro|fugir|luta|o que você acha)\b/i.test(text);
  camp.turn_phase = isCompanionCalled ? "COMPANION_TURN" : "GM_TURN";
  rpgState.status_hint = isCompanionCalled
    ? `${compNameRef} está respondendo ao seu chamado...`
    : "O Mestre está avaliando sua ação...";
  renderAiRpg();

  const res = await apiPost("/api/app/rpg/action", {
    action: "player_input",
    text: text,
  });

  AI_RPG_BUSY = false;
  if (res && res.success) {
    window.APP_STATE.rpg = {
      ...(window.APP_STATE.rpg || {}),
      active_campaign: res.active_campaign || null,
      saved_campaigns: res.saved_campaigns || [],
      status_hint: "",
    };
  } else if (camp) {
    camp.turn_phase = "PLAYER_TURN";
  }
  renderAiRpg();
}

async function passRpgTurnToCompanion() {
  if (AI_RPG_BUSY) return;
  const rpgState = window.APP_STATE.rpg || {};
  const camp = rpgState.active_campaign;
  if (!camp) return;

  if (camp.turn_phase !== "PLAYER_TURN") {
    showToast("⏳ Só é possível pedir ajuda no seu turno!");
    return;
  }

  haptic([25, 35, 25]);
  AI_RPG_BUSY = true;
  const compName = (camp.companion_sheet && camp.companion_sheet.name) || "Luquinhas";
  camp.turn_phase = "COMPANION_TURN";
  rpgState.status_hint = `${compName} está preparando uma resposta para você...`;
  renderAiRpg();

  const res = await apiPost("/api/app/rpg/action", {
    action: "pass_turn",
  });

  AI_RPG_BUSY = false;
  if (res && res.success) {
    window.APP_STATE.rpg = {
      ...(window.APP_STATE.rpg || {}),
      active_campaign: res.active_campaign || null,
      saved_campaigns: res.saved_campaigns || [],
      status_hint: "",
    };
  } else if (camp) {
    camp.turn_phase = "PLAYER_TURN";
  }
  renderAiRpg();
}

async function saveAndQuitRpg() {
  if (AI_RPG_BUSY) return;
  haptic(30);
  AI_RPG_BUSY = true;
  const res = await apiPost("/api/app/rpg/action", {
    action: "save_and_quit",
  });
  AI_RPG_BUSY = false;
  if (res && res.success) {
    window.APP_STATE.rpg = {
      ...(window.APP_STATE.rpg || {}),
      active_campaign: null,
      saved_campaigns: res.saved_campaigns || [],
      status_hint: "",
    };
    showToast("💾 Campanha salva com sucesso! Você pode continuar quando quiser.");
    AI_RPG_FORCE_HUB = false;
    renderAiRpg();
  }
}

function openRpgSheetsModal() {
  const camp = window.APP_STATE.rpg && window.APP_STATE.rpg.active_campaign;
  if (!camp) return;
  haptic(20);

  const ps = camp.player_sheet || {};
  const cs = camp.companion_sheet || {};
  const pInv = Array.isArray(ps.inventory) ? ps.inventory.join(", ") : (ps.inventory || "Equipamento básico");
  const cInv = Array.isArray(cs.inventory) ? cs.inventory.join(", ") : (cs.inventory || "Ferramentas integradas");
  const summaryText = camp.story_summary
    ? escapeHtml(camp.story_summary).replace(/\n/g, "<br>")
    : "Ainda nos primeiros capítulos! O sistema condensa automaticamente a memória a cada 6 turnos via Gemini Flash.";

  openModal(`
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
      <h3 style="margin:0;font-size:1.02rem;color:#fef08a;">📜 Fichas & Memória da Campanha</h3>
      <button class="btn-close-glass" onclick="closeModal()">✕</button>
    </div>

    <div class="rpg-sheet-box player">
      <div class="rpg-sheet-header">
        <span>🗡️ ${escapeHtml(ps.name || "Jogador")} (Líder)</span>
        <span class="mini-badge" style="background:rgba(34,211,238,0.2);color:#67e8f9;">HP ${ps.hp || 20}/${ps.max_hp || 20}</span>
      </div>
      <div style="font-size:0.78rem;color:#e2e8f0;margin-bottom:4px;"><strong>Classe:</strong> ${escapeHtml(ps.archetype || "Aventureiro")} • Nível ${ps.level || 1}</div>
      ${ps.special_skills ? `<div style="font-size:0.76rem;color:#fde047;margin-bottom:5px;line-height:1.45;"><strong>✨ Habilidades & Poderes:</strong> ${escapeHtml(ps.special_skills)}</div>` : ""}
      <div style="font-size:0.75rem;color:#94a3b8;margin-bottom:4px;"><strong>Inventário:</strong> ${escapeHtml(pInv)}</div>
      <div style="font-size:0.75rem;color:#cbd5e1;line-height:1.48;margin-top:4px;"><strong>📖 História & Backstory:</strong> ${escapeHtml(ps.background || ps.backstory || "Líder da expedição.")}</div>
    </div>

    <div class="rpg-sheet-box companion">
      <div class="rpg-sheet-header">
        <span>🐾 ${escapeHtml(cs.name || "Luquinhas")} (${escapeHtml(cs.character_type || "Companheiro")})</span>
        <span class="mini-badge" style="background:rgba(16,185,129,0.2);color:#6ee7b7;">HP ${cs.hp || 18}/${cs.max_hp || 18}</span>
      </div>
      <div style="font-size:0.78rem;color:#e2e8f0;margin-bottom:4px;"><strong>Personagem/Raça:</strong> ${escapeHtml(cs.character_type || "Aventureiro")} • <strong>Classe:</strong> ${escapeHtml(cs.archetype || "Companheiro")}</div>
      <div style="font-size:0.75rem;color:#a7f3d0;margin-bottom:4px;"><strong>Habilidade:</strong> ${escapeHtml(cs.special_ability || "Scanner Tático")}</div>
      <div style="font-size:0.75rem;color:#94a3b8;margin-bottom:4px;"><strong>Inventário:</strong> ${escapeHtml(cInv)}</div>
      <div style="font-size:0.75rem;color:#cbd5e1;"><strong>Personalidade:</strong> ${escapeHtml(cs.personality || "Leal e criativo.")}</div>
    </div>

    <div class="rpg-sheet-box summary">
      <div class="rpg-sheet-header">
        <span>🧠 Resumo Contínuo (Auto-Save)</span>
        <span style="font-size:0.7rem;color:#c084fc;">Turno #${camp.turn_count || 1}</span>
      </div>
      <div style="font-size:0.76rem;color:#e2e8f0;line-height:1.45;">${summaryText}</div>
    </div>

    <button class="btn btn-cyan btn-block" style="margin-top:10px;" onclick="closeModal()">Voltar para Aventura</button>
  `);
}

function renderAiRpg() {
  const container = document.getElementById("arena-body");
  if (!container) return;

  const speechCard = document.getElementById("arena-speech-card");
  if (speechCard) speechCard.style.display = "none";

  // Preserva eventual rascunho que o jogador esteja digitando
  const prevInput = document.getElementById("rpg-action-input");
  const draftAction = prevInput ? prevInput.value : "";

  const rpg = window.APP_STATE.rpg || {};
  const camp = rpg.active_campaign;
  const savedList = rpg.saved_campaigns || [];

  // =========================================================================
  // TELA 1: HUB DE CRIAÇÃO E CARREGAMENTO DE CAMPANHA (SAVE / LOAD)
  // =========================================================================
  if (!camp || AI_RPG_FORCE_HUB) {
    const u = (window.APP_STATE && window.APP_STATE.currentUser) || {};
    const defaultHero = u.speaker_name || u.name || u.username || "Ricardo";
    const preset = DEFAULT_RPG_THEMES.find((t) => t.id === AI_RPG_SELECTED_THEME) || DEFAULT_RPG_THEMES[0];

    const activeReturnBanner = camp
      ? `
        <div class="rpg-return-banner" onclick="returnToActiveRpg()">
          <div>
            <div style="font-weight:900;font-size:0.86rem;color:#34d399;">↩️ Campanha Ativa em Memória</div>
            <div style="font-size:0.74rem;color:#cbd5e1;">${escapeHtml(camp.title)} • Turno #${camp.turn_count || 1}</div>
          </div>
          <span class="mini-badge" style="background:rgba(16,185,129,0.25);color:#6ee7b7;">Continuar</span>
        </div>
      `
      : "";

    const savedHtml = savedList.length
      ? `
        <div class="card" style="margin-bottom:12px;padding:12px;">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
            <strong style="font-size:0.84rem;color:#fde68a;">💾 Campanhas Salvas (${savedList.length})</strong>
            <span style="font-size:0.68rem;color:#94a3b8;">Save/Load JSON</span>
          </div>
          <div style="display:flex;flex-direction:column;gap:8px;">
            ${savedList
              .map(
                (sc) => `
              <div class="rpg-saved-row">
                <div style="min-width:0;flex:1;">
                  <div style="font-weight:800;font-size:0.83rem;color:#f8fafc;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">
                    ${escapeHtml(sc.title || "Campanha")}
                  </div>
                  <div style="font-size:0.71rem;color:#94a3b8;">
                    🗡️ ${escapeHtml(sc.player_name || "Herói")} & 🤖 ${escapeHtml(sc.companion_name || "Luquinhas")} • Turno ${sc.turn_count || 1}
                  </div>
                </div>
                <div style="display:flex;gap:6px;align-items:center;flex-shrink:0;">
                  <button class="btn btn-cyan" style="padding:6px 11px;font-size:0.75rem;" onclick="resumeSavedRpgCampaign('${escapeHtml(sc.campaign_id)}')">
                    ▶️ Continuar
                  </button>
                  <button class="btn btn-ghost" style="padding:6px 8px;font-size:0.75rem;color:#f87171;" onclick="deleteSavedRpgCampaign('${escapeHtml(sc.campaign_id)}')" title="Excluir campanha">
                    🗑️
                  </button>
                </div>
              </div>
            `
              )
              .join("")}
          </div>
        </div>
      `
      : "";

    container.innerHTML = `
      <div class="rpg-hub-wrap">
        ${activeReturnBanner}
        ${savedHtml}

        <div class="card" style="padding:14px;">
          <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:8px;">
            <strong style="font-size:0.92rem;color:#f8fafc;">⚔️ Nova Campanha de AI RPG</strong>
            <span class="mini-badge" style="background:rgba(168,85,247,0.22);color:#e9d5ff;">D20 + 2 IAs</span>
          </div>
          <p style="font-size:0.75rem;color:#94a3b8;line-height:1.4;margin-bottom:10px;">
            O <strong>Mestre (Groq)</strong> narra com voz sábia e rosto próprio no LCD do robô, enquanto <strong>Luquinhas (Gemini)</strong> cria sua própria ficha e luta ao seu lado!
          </p>

          <label class="rpg-field-label">1. Escolha o Universo da Aventura:</label>
          <div class="rpg-theme-pills">
            ${DEFAULT_RPG_THEMES.map(
              (t) => `
              <button type="button" class="rpg-theme-pill ${t.id === AI_RPG_SELECTED_THEME ? "active" : ""}" onclick="selectRpgTheme('${t.id}')">
                <span>${t.emoji}</span>
                <span>${escapeHtml(t.short)}</span>
              </button>
            `
            ).join("")}
          </div>

          ${
            AI_RPG_SELECTED_THEME === "custom"
              ? `
            <div style="margin-bottom:10px;">
              <label class="rpg-field-label">Título da Crônica:</label>
              <input type="text" id="rpg-custom-title" class="input-dark" placeholder="Ex: A Torre de Cristal" maxlength="50" style="width:100%;margin-bottom:8px;">
              <label class="rpg-field-label">Premissa do Mundo (Cenário):</label>
              <textarea id="rpg-custom-world" class="input-dark" rows="3" maxlength="350" placeholder="Descreva o mundo, época, magia ou tecnologia da aventura..." style="width:100%;resize:vertical;"></textarea>
            </div>
          `
              : `
            <div class="rpg-world-preview">
              ${escapeHtml(preset.world_context)}
            </div>
          `
          }

          <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:10px;">
            <div>
              <label class="rpg-field-label">Seu Nome / Herói:</label>
              <input type="text" id="rpg-hero-name" class="input-dark" value="${escapeHtml(defaultHero)}" maxlength="32" style="width:100%;">
            </div>
            <div>
              <label class="rpg-field-label">Sua Classe / Arquétipo:</label>
              <input type="text" id="rpg-hero-class" class="input-dark" value="${escapeHtml(preset.default_class)}" maxlength="40" style="width:100%;">
            </div>
          </div>

          <div style="margin-bottom:10px;">
            <label class="rpg-field-label">✨ Poderes & Habilidades Especiais do Personagem:</label>
            <textarea id="rpg-hero-skills" class="input-dark" rows="4" maxlength="1500" placeholder="Ex: Lâmina Flamejante (conjura fogo na arma), Teletransporte curto nas sombras, Olhar Verdadeiro (detecta mentiras e ilusões), Tiro Preciso Perfurante..." style="width:100%;resize:vertical;font-size:0.8rem;line-height:1.45;"></textarea>
            <div style="font-size:0.65rem;color:#94a3b8;margin-top:2px;">Esses poderes e habilidades serão levados em conta pelo Mestre e pelo Luquinhas durante toda a campanha.</div>
          </div>

          <div style="margin-bottom:14px;">
            <label class="rpg-field-label">📖 História & Origem do Personagem (Backstory detalhado):</label>
            <textarea id="rpg-hero-backstory" class="input-dark" rows="6" maxlength="3000" placeholder="Conte com detalhes de onde veio seu personagem, seus feitos marcantes, motivações, segredos ou juramentos... Quanto mais detalhes, mais rica e personalizada será a narrativa do Mestre!" style="width:100%;resize:vertical;font-size:0.8rem;line-height:1.45;"></textarea>
          </div>

          <button type="button" class="btn btn-purple btn-block" style="height:46px;font-weight:800;font-size:0.9rem;" onclick="createNewRpgCampaign()">
            🐉 Iniciar Aventura com Mestre & Luquinhas
          </button>
        </div>
      </div>
    `;
    return;
  }

  // =========================================================================
  // TELA 2: ARENA DE CAMPANHA ATIVA (CRÔNICA + D20 + PASSAR A VEZ)
  // =========================================================================
  const ps = camp.player_sheet || {};
  const cs = camp.companion_sheet || {};
  const compName = cs.name || "Luquinhas";
  const heroName = ps.name || "Herói";
  const compCharType = cs.character_type || cs.race || cs.archetype || "Companheiro";

  let compEmoji = "🤖";
  const ctLow = compCharType.toLowerCase();
  if (ctLow.includes("elfo") || ctLow.includes("elf")) compEmoji = "🧝";
  else if (ctLow.includes("anão") || ctLow.includes("dwarf")) compEmoji = "🧔";
  else if (ctLow.includes("lobo") || ctLow.includes("wolf")) compEmoji = "🐺";
  else if (ctLow.includes("felino") || ctLow.includes("gato")) compEmoji = "🐱";
  else if (ctLow.includes("cão") || ctLow.includes("cachorro")) compEmoji = "🐕";
  else if (ctLow.includes("humano")) compEmoji = "🧑‍🌾";
  else if (ctLow.includes("mago") || ctLow.includes("druida")) compEmoji = "🔮";
  else if (ctLow.includes("arqueiro") || ctLow.includes("guerreiro")) compEmoji = "🏹";
  else if (ctLow.includes("robô") || ctLow.includes("autômato") || ctLow.includes("ciborgue")) compEmoji = "🤖";
  else compEmoji = "🐾";

  const phase = camp.turn_phase || "PLAYER_TURN";
  const isPlayerTurn = phase === "PLAYER_TURN" && !AI_RPG_BUSY;
  const isGmActive = phase === "GM_TURN";
  const isCompActive = phase === "COMPANION_TURN";

  const rollingNow = AI_RPG_ROLLING_ANIM && Date.now() < AI_RPG_ROLLING_ANIM.until;
  const shownD20 = rollingNow
    ? AI_RPG_ROLLING_ANIM.result
    : (camp.last_dice_roll && camp.last_dice_roll.result) || 20;

  let phaseBadgeHtml = "";
  if (rollingNow) {
    phaseBadgeHtml = `<span class="rpg-phase-pill dice">🎲 ROLANDO D20 (${escapeHtml(AI_RPG_ROLLING_ANIM.actor)})...</span>`;
  } else if (isCompActive) {
    phaseBadgeHtml = `<span class="rpg-phase-pill companion">🤖 VEZ DE ${escapeHtml(compName.toUpperCase())} (GEMINI)</span>`;
  } else if (isGmActive) {
    phaseBadgeHtml = `<span class="rpg-phase-pill gm">🧙‍♂️ MESTRE NARRANDO (GROQ)...</span>`;
  } else {
    phaseBadgeHtml = `<span class="rpg-phase-pill player">🗡️ SEU TURNO, ${escapeHtml(heroName.toUpperCase())}!</span>`;
  }

  const hintLine =
    rpg.status_hint ||
    (isPlayerTurn
      ? "Digite sua ação abaixo ou fale no microfone do robô! Luquinhas jogará logo em seguida e o Mestre julgará a rodada."
      : "Acompanhe as ações e o desenrolar da rodada...");

  const logs = Array.isArray(camp.display_log) ? camp.display_log : [];
  const logItemsHtml = logs.length
    ? logs
        .map((entry, idx) => {
          const spk = entry.speaker || "gm";
          const contentHtml = escapeHtml(entry.content || "").replace(/\n/g, "<br>");
          if (spk === "dice") {
            const dr = entry.dice_result || 10;
            const dCls = dr === 20 ? "crit" : dr === 1 ? "fail" : "";
            return `
              <div class="rpg-msg-dice ${dCls}">
                <span>🎲 ${contentHtml}</span>
              </div>
            `;
          }
          if (spk === "player") {
            const viaVoice = entry.source === "voice";
            return `
              <div class="rpg-msg-card player">
                <div class="rpg-msg-meta">
                  <span>🗡️ ${escapeHtml(entry.speaker_name || heroName)}</span>
                  <span>${viaVoice ? "🎙️ Voz no Robô" : "Você"}</span>
                </div>
                <div class="rpg-msg-text">${contentHtml}</div>
              </div>
            `;
          }

          const entryText = (entry.content || "").trim();
          const currentAudioText = (window.RPG_AUDIO_STATE && window.RPG_AUDIO_STATE.text) || "";
          const isCurrentAudio = Boolean(currentAudioText && (currentAudioText.trim() === entryText || (idx === logs.length - 1 && window.RPG_AUDIO_STATE.status !== "stopped")));
          const isAudioActive = isCurrentAudio && window.RPG_AUDIO_STATE.status === "playing";
          const isAudioPaused = isCurrentAudio && window.RPG_AUDIO_STATE.status === "paused";

          const audioBtnHtml = `
            <button type="button" class="btn-rpg-audio ${isAudioActive ? "active-playing" : isAudioPaused ? "active-paused" : ""}"
              onclick="toggleRpgNarrationAudio(${idx}, event)"
              title="${isAudioActive ? "Pausar narração no robô" : isAudioPaused ? "Continuar narração de onde parou" : "Ouvir narração"}">
              ${isAudioActive ? "⏸️ Pausar" : isAudioPaused ? "▶️ Continuar" : "🔊 Ouvir"}
            </button>
          `;

          if (spk === "companion") {
            return `
              <div class="rpg-msg-card companion ${isAudioActive ? "is-narrating" : ""}">
                <div class="rpg-msg-meta">
                  <span>🤖 ${escapeHtml(entry.speaker_name || compName)}</span>
                  <div class="rpg-msg-actions">
                    <span>Aliado IA</span>
                    ${audioBtnHtml}
                  </div>
                </div>
                <div class="rpg-msg-text">${contentHtml}</div>
              </div>
            `;
          }
          const rollTag = entry.dice_result
            ? `<span class="rpg-inline-d20">🎲 D20: ${entry.dice_result}</span>`
            : "";
          return `
            <div class="rpg-msg-card gm ${isAudioActive ? "is-narrating" : ""}">
              <div class="rpg-msg-meta">
                <span>🧙‍♂️ Mestre do Jogo</span>
                <div class="rpg-msg-actions">
                  ${rollTag}
                  ${audioBtnHtml}
                </div>
              </div>
              <div class="rpg-msg-text">${contentHtml}</div>
            </div>
          `;
        })
        .join("")
    : `<div style="text-align:center;color:#94a3b8;padding:18px;font-size:0.8rem;">O Mestre está abrindo os pergaminhos da aventura...</div>`;

  const phoneAudioActive = Boolean(window.APP_STATE.rpgPhoneAudio);

  container.innerHTML = `
    <div class="rpg-arena-wrap">
      <!-- Topo de Controle Rápido da Campanha -->
      <div class="rpg-toolbar">
        <button type="button" class="btn btn-ghost" style="padding:6px 10px;font-size:0.74rem;" onclick="openRpgSheetsModal()">
          📜 Fichas & Resumo
        </button>
        <button type="button" class="btn btn-ghost" style="padding:6px 10px;font-size:0.74rem;${phoneAudioActive ? "border-color:#22d3ee;color:#67e8f9;" : ""}" onclick="toggleRpgPhoneAudio()" title="Ouvir narração também no celular">
          ${phoneAudioActive ? "📱 Voz App: ON" : "📱 Voz App: Auto"}
        </button>
        <button type="button" class="btn btn-ghost" style="padding:6px 10px;font-size:0.74rem;color:#fde68a;border-color:rgba(250,204,21,0.35);" onclick="saveAndQuitRpg()">
          💾 Salvar e Sair
        </button>
      </div>

      <!-- Palco Visual Mestre vs D20 vs Companheiro -->
      <div class="rpg-stage-card">
        <div class="rpg-stage-actors">
          <div class="rpg-actor-pill gm ${isGmActive || (window.RPG_AUDIO_STATE && window.RPG_AUDIO_STATE.role === 'gm' && window.RPG_AUDIO_STATE.status === 'playing') ? "active" : ""}">
            <div class="rpg-actor-avatar">🧙‍♂️</div>
            <div class="rpg-actor-info">
              <strong>O Mestre</strong>
              <span>${window.RPG_AUDIO_STATE && window.RPG_AUDIO_STATE.role === 'gm' && window.RPG_AUDIO_STATE.status === 'playing' ? "🗣️ Narrando..." : window.RPG_AUDIO_STATE && window.RPG_AUDIO_STATE.role === 'gm' && window.RPG_AUDIO_STATE.status === 'paused' ? "⏸️ Pausado" : "Voz Sábia • Tela LCD"}</span>
            </div>
          </div>

          <div class="rpg-d20-center" title="Último Dado D20">
            ${svgRpgD20(shownD20, rollingNow)}
          </div>

          <div class="rpg-actor-pill companion ${isCompActive ? "active" : ""}">
            <div class="rpg-actor-avatar">${compEmoji}</div>
            <div class="rpg-actor-info">
              <strong>${escapeHtml(compName)}</strong>
              <span>${escapeHtml(compCharType)} • Voz Normal</span>
            </div>
          </div>
        </div>

        <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;margin-top:8px;flex-wrap:wrap;">
          ${phaseBadgeHtml}
          <span style="font-size:0.7rem;color:#94a3b8;font-weight:700;">${escapeHtml(camp.title)} • Turno #${camp.turn_count || 1}</span>
        </div>
        <div class="rpg-stage-hint">${escapeHtml(hintLine)}</div>
      </div>

      <!-- Crônica Rolável da História -->
      <div class="rpg-chronicle-list" id="rpg-chronicle-list">
        ${logItemsHtml}
      </div>

      <!-- Console de Ação do Jogador + Botão Passar a Vez no App -->
      <div class="rpg-controls-card ${!isPlayerTurn ? "is-waiting" : ""}">
        <div style="display:flex;gap:8px;align-items:stretch;margin-bottom:8px;">
          <textarea
            id="rpg-action-input"
            class="input-dark"
            rows="2"
            maxlength="400"
            placeholder="${isPlayerTurn ? "O que você faz? (ou chame: 'Luquinhas, me ajuda aqui!')..." : "Aguardando resolução do turno..."}"
            style="flex:1;resize:none;font-size:0.83rem;line-height:1.35;"
            ${!isPlayerTurn ? "disabled" : ""}
          ></textarea>
          <button
            type="button"
            class="btn btn-cyan"
            style="padding:0 16px;font-weight:900;font-size:0.86rem;flex-shrink:0;"
            onclick="submitRpgPlayerAction()"
            ${!isPlayerTurn ? "disabled" : ""}
          >
            ⚔️ Agir
          </button>
        </div>

        <button
          type="button"
          class="btn rpg-pass-turn-btn btn-block"
          onclick="passRpgTurnToCompanion()"
          ${!isPlayerTurn ? "disabled" : ""}
        >
          🤝 Pedir Ajuda ou Opinião de ${escapeHtml(compName)}
        </button>
      </div>
    </div>
  `;

  // Restaura eventual texto em digitação e prende Enter para enviar rápido
  const newInp = document.getElementById("rpg-action-input");
  if (newInp) {
    if (draftAction) newInp.value = draftAction;
    newInp.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter" && !ev.shiftKey) {
        ev.preventDefault();
        submitRpgPlayerAction();
      }
    });
  }

  // Auto-scroll suave até o final da crônica
  const chron = document.getElementById("rpg-chronicle-list");
  if (chron) {
    chron.scrollTop = chron.scrollHeight;
  }
}

// ============================================================================
// 🏠 A CASA DO LUQUINHAS - MOTOR PIXEL ART TOP-DOWN (PALCO PRINCIPAL & CUIDADOS)
// ============================================================================
let _phAnimRaf = null;
let _phBusy = false;
let _phLastFrameTs = 0;
let _phAutoWalkTimer = 0;
let _phForceHouseView = false; // Permite espiar a casinha mesmo quando ele está no Escritório
let _phReturnFaceTimer = null;

const _PH_ROOM_DOORS = {
  office: { doorX: 40, doorY: 112, entryY: 94, name: "Escritório" },
  living_room: { doorX: 120, doorY: 112, entryY: 94, name: "Sala de Estar" },
  kitchen: { doorX: 200, doorY: 112, entryY: 94, name: "Cozinha" },
  bedroom: { doorX: 70, doorY: 112, entryY: 136, name: "Quarto" },
  bathroom: { doorX: 188, doorY: 112, entryY: 136, name: "Banheiro" },
};

const _PH_PET_SPOTS = [
  { x: 20, y: 88, room: "office" },
  { x: 58, y: 86, room: "office" },
  { x: 94, y: 86, room: "living_room" },
  { x: 140, y: 86, room: "living_room" },
  { x: 120, y: 60, room: "living_room" },
  { x: 174, y: 86, room: "kitchen" },
  { x: 214, y: 86, room: "kitchen" },
  { x: 66, y: 176, room: "bedroom" },
  { x: 96, y: 174, room: "bedroom" },
  { x: 174, y: 174, room: "bathroom" },
];

let _phBotPos = {
  x: 40,
  y: 64,
  room: "office",
  targetX: 40,
  targetY: 64,
  targetRoom: "office",
  waypoints: [],
  dir: "up",
  walking: false,
};

let _phCatPos = {
  x: 94,
  y: 86,
  room: "living_room",
  waypoints: [],
  dir: "right",
  walking: false,
  waitTimer: 2.5,
};

let _phDogPos = {
  x: 66,
  y: 176,
  room: "bedroom",
  waypoints: [],
  dir: "left",
  walking: false,
  waitTimer: 1.5,
};

const _PH_ROOM_CENTERS = {
  office: { x: 42, y: 56 },
  living_room: { x: 120, y: 56 },
  kitchen: { x: 200, y: 56 },
  bedroom: { x: 65, y: 154 },
  bathroom: { x: 185, y: 154 },
};

let _phCamera = {
  zoom: 1.85,
  targetZoom: 1.85,
  x: 42,
  y: 56,
  targetX: 42,
  targetY: 56,
  isDragging: false,
  dragDistance: 0,
  initialPinchDist: 0,
  initialPinchZoom: 1.85,
  userInteracted: false,
  userInteractedTimer: null,
};

function _updatePixelHouseCamera(dt) {
  if (!_phCamera.userInteracted && !_phCamera.isDragging) {
    const curR = _phBotPos.room || "office";
    const center = _PH_ROOM_CENTERS[curR] || { x: _phBotPos.x, y: _phBotPos.y };
    _phCamera.targetX = center.x;
    _phCamera.targetY = center.y;
  }

  const panSpeed = Math.min(1.0, dt * 5.0);
  _phCamera.x += (_phCamera.targetX - _phCamera.x) * panSpeed;
  _phCamera.y += (_phCamera.targetY - _phCamera.y) * panSpeed;

  const zoomSpeed = Math.min(1.0, dt * 6.0);
  _phCamera.zoom += (_phCamera.targetZoom - _phCamera.zoom) * zoomSpeed;
  _phCamera.zoom = Math.max(1.0, Math.min(3.0, _phCamera.zoom));

  // Limites da câmera adaptados para o formato vertical 9:16 (240x426)
  const halfW = 120 / _phCamera.zoom;
  const halfH = 213 / _phCamera.zoom;
  const minX = Math.min(120, halfW);
  const maxX = Math.max(120, 240 - halfW);
  _phCamera.x = Math.max(minX, Math.min(maxX, _phCamera.x));
  const minY = Math.min(100, halfH);
  const maxY = Math.max(100, 200 - halfH);
  _phCamera.y = Math.max(minY, Math.min(maxY, _phCamera.y));
}

function _bindPixelHouseCameraEvents(canvas) {
  if (!canvas || canvas._cameraBound) return;
  canvas._cameraBound = true;

  let dragStartClientX = 0;
  let dragStartClientY = 0;
  let dragStartCamX = 0;
  let dragStartCamY = 0;

  // Touch Events (1 dedo = pan arrastar / 2 dedos = pinch zoom)
  canvas.addEventListener("touchstart", (e) => {
    if (e.cancelable) e.preventDefault();
    if (e.touches.length === 1) {
      _phCamera.isDragging = true;
      _phCamera.dragDistance = 0;
      dragStartClientX = e.touches[0].clientX;
      dragStartClientY = e.touches[0].clientY;
      dragStartCamX = _phCamera.targetX;
      dragStartCamY = _phCamera.targetY;
      _phCamera.userInteracted = true;
      clearTimeout(_phCamera.userInteractedTimer);
    } else if (e.touches.length === 2) {
      _phCamera.isDragging = false;
      const dx = e.touches[0].clientX - e.touches[1].clientX;
      const dy = e.touches[0].clientY - e.touches[1].clientY;
      _phCamera.initialPinchDist = Math.hypot(dx, dy);
      _phCamera.initialPinchZoom = _phCamera.zoom;
      _phCamera.userInteracted = true;
      clearTimeout(_phCamera.userInteractedTimer);
    }
  }, { passive: false });

  canvas.addEventListener("touchmove", (e) => {
    if (e.cancelable) e.preventDefault();
    if (_phCamera.isDragging && e.touches.length === 1) {
      const deltaX = e.touches[0].clientX - dragStartClientX;
      const deltaY = e.touches[0].clientY - dragStartClientY;
      _phCamera.dragDistance += Math.hypot(deltaX, deltaY);
      const rect = canvas.getBoundingClientRect();
      const scaleX = (240 / rect.width) / _phCamera.zoom;
      const scaleY = (426 / rect.height) / _phCamera.zoom;
      _phCamera.targetX = dragStartCamX - deltaX * scaleX;
      _phCamera.targetY = dragStartCamY - deltaY * scaleY;
    } else if (e.touches.length === 2 && _phCamera.initialPinchDist > 0) {
      const dx = e.touches[0].clientX - e.touches[1].clientX;
      const dy = e.touches[0].clientY - e.touches[1].clientY;
      const dist = Math.hypot(dx, dy);
      const factor = dist / _phCamera.initialPinchDist;
      _phCamera.targetZoom = Math.max(1.0, Math.min(3.0, _phCamera.initialPinchZoom * factor));
    }
  }, { passive: false });

  canvas.addEventListener("touchend", () => {
    _phCamera.isDragging = false;
    _phCamera.initialPinchDist = 0;
    _phCamera.userInteractedTimer = setTimeout(() => {
      _phCamera.userInteracted = false;
    }, 18000);
  });

  // Mouse Drag Events
  canvas.addEventListener("mousedown", (e) => {
    if (e.button !== 0) return;
    _phCamera.isDragging = true;
    _phCamera.dragDistance = 0;
    dragStartClientX = e.clientX;
    dragStartClientY = e.clientY;
    dragStartCamX = _phCamera.targetX;
    dragStartCamY = _phCamera.targetY;
    _phCamera.userInteracted = true;
    clearTimeout(_phCamera.userInteractedTimer);
    canvas.style.cursor = "grabbing";
  });

  window.addEventListener("mousemove", (e) => {
    if (!_phCamera.isDragging) return;
    const deltaX = e.clientX - dragStartClientX;
    const deltaY = e.clientY - dragStartClientY;
    _phCamera.dragDistance += Math.hypot(deltaX, deltaY);
    const rect = canvas.getBoundingClientRect();
    const scaleX = (240 / rect.width) / _phCamera.zoom;
    const scaleY = (200 / rect.height) / _phCamera.zoom;
    _phCamera.targetX = dragStartCamX - deltaX * scaleX;
    _phCamera.targetY = dragStartCamY - deltaY * scaleY;
  });

  window.addEventListener("mouseup", () => {
    if (_phCamera.isDragging) {
      _phCamera.isDragging = false;
      canvas.style.cursor = "grab";
      _phCamera.userInteractedTimer = setTimeout(() => {
        _phCamera.userInteracted = false;
      }, 18000);
    }
  });

  // Mouse Wheel Zoom (Ctrl + Scroll ou Scroll normal)
  canvas.addEventListener("wheel", (e) => {
    e.preventDefault();
    _phCamera.userInteracted = true;
    clearTimeout(_phCamera.userInteractedTimer);
    const zoomDelta = e.deltaY > 0 ? -0.2 : 0.2;
    _phCamera.targetZoom = Math.max(1.0, Math.min(3.0, _phCamera.targetZoom + zoomDelta));
    const zBtn = document.getElementById("ph-zoom-toggle-btn");
    if (zBtn) zBtn.textContent = _phCamera.targetZoom > 1.4 ? "🔍 1.0x" : "🔍 1.8x";
    _phCamera.userInteractedTimer = setTimeout(() => {
      _phCamera.userInteracted = false;
    }, 18000);
  }, { passive: false });
}

window.togglePixelHouseZoom = function () {
  haptic(20);
  _phCamera.userInteracted = true;
  clearTimeout(_phCamera.userInteractedTimer);
  if (_phCamera.targetZoom > 1.4) {
    _phCamera.targetZoom = 1.0;
    _phCamera.targetX = 120;
    _phCamera.targetY = 100;
  } else {
    const curR = _phBotPos.room || "office";
    const center = _PH_ROOM_CENTERS[curR] || { x: _phBotPos.x, y: _phBotPos.y };
    _phCamera.targetZoom = 1.85;
    _phCamera.targetX = center.x;
    _phCamera.targetY = center.y;
  }
  const zBtn = document.getElementById("ph-zoom-toggle-btn");
  if (zBtn) zBtn.textContent = _phCamera.targetZoom > 1.4 ? "🔍 1.0x" : "🔍 1.8x";
  _phCamera.userInteractedTimer = setTimeout(() => {
    _phCamera.userInteracted = false;
  }, 18000);
};

function _detectRoomAtCoord(x, y) {
  if (y < 106) {
    if (x < 80) return "office";
    if (x < 160) return "living_room";
    return "kitchen";
  }
  if (y > 122) {
    if (x < 138) return "bedroom";
    return "bathroom";
  }
  return "corridor";
}

function _buildHousePath(fromX, fromY, fromRoom, toX, toY, toRoom) {
  const pts = [];
  const startRoom = fromRoom || _detectRoomAtCoord(fromX, fromY);
  const endRoom = toRoom || _detectRoomAtCoord(toX, toY);

  if (startRoom === endRoom || Math.hypot(toX - fromX, toY - fromY) < 8) {
    pts.push({ x: toX, y: toY });
    return pts;
  }

  // Atalho pelas portas laterais da fileira superior (y = 82)
  const topRow = ["office", "living_room", "kitchen"];
  if (topRow.includes(startRoom) && topRow.includes(endRoom)) {
    if (
      (startRoom === "office" && endRoom === "living_room") ||
      (startRoom === "living_room" && endRoom === "office")
    ) {
      pts.push({ x: startRoom === "office" ? 68 : 90, y: 82 });
      pts.push({ x: startRoom === "office" ? 90 : 68, y: 82 });
      pts.push({ x: toX, y: toY });
      return pts;
    }
    if (
      (startRoom === "living_room" && endRoom === "kitchen") ||
      (startRoom === "kitchen" && endRoom === "living_room")
    ) {
      pts.push({ x: startRoom === "living_room" ? 148 : 170, y: 82 });
      pts.push({ x: startRoom === "living_room" ? 170 : 148, y: 82 });
      pts.push({ x: toX, y: toY });
      return pts;
    }
  }

  // Caminho padrão pelo Corredor Central (y = 112) sem atravessar paredes!
  const dFrom = _PH_ROOM_DOORS[startRoom];
  const dTo = _PH_ROOM_DOORS[endRoom];
  if (dFrom) {
    pts.push({ x: dFrom.doorX, y: dFrom.entryY });
    pts.push({ x: dFrom.doorX, y: dFrom.doorY });
  } else {
    pts.push({ x: fromX, y: 112 });
  }
  if (dTo) {
    pts.push({ x: dTo.doorX, y: dTo.doorY });
    pts.push({ x: dTo.doorX, y: dTo.entryY });
  }
  pts.push({ x: toX, y: toY });
  return pts;
}

function _setPixelHouseTarget(tx, ty, tRoom, snap = false) {
  const nx = Number(tx) || 40;
  const ny = Number(ty) || 64;
  const nr = tRoom || _detectRoomAtCoord(nx, ny);
  if (snap) {
    _phBotPos.x = nx;
    _phBotPos.y = ny;
    _phBotPos.room = nr;
    _phBotPos.targetX = nx;
    _phBotPos.targetY = ny;
    _phBotPos.targetRoom = nr;
    _phBotPos.waypoints = [];
    _phBotPos.walking = false;
    return;
  }
  if (Math.hypot(nx - _phBotPos.targetX, ny - _phBotPos.targetY) < 2 && nr === _phBotPos.targetRoom) {
    return;
  }
  _phBotPos.targetX = nx;
  _phBotPos.targetY = ny;
  _phBotPos.targetRoom = nr;
  _phBotPos.waypoints = _buildHousePath(_phBotPos.x, _phBotPos.y, _phBotPos.room, nx, ny, nr);
  if (_phBotPos.waypoints.length > 0) {
    _phBotPos.walking = true;
  }
}

function _getHouseStageContainer() {
  const mainStage = document.getElementById("main-pixel-house-stage");
  if (mainStage && mainStage.style.display !== "none") {
    return mainStage;
  }
  const arenaBody = document.getElementById("arena-body");
  if (arenaBody && CURRENT_GAME === "pixel_house") {
    return arenaBody;
  }
  return mainStage;
}

function syncOledStatusBarLocation(isHouse) {
  const bar = document.getElementById("oled-status-bar");
  const expCard = document.getElementById("island-expanded-card");
  if (!bar) return;
  if (isHouse) {
    const phStage = document.getElementById("ph-stage-container");
    if (phStage && !phStage.contains(bar)) {
      if (expCard) phStage.prepend(expCard);
      phStage.prepend(bar);
    }
  } else {
    const bezel = document.getElementById("oled-bezel");
    if (bezel && !bezel.contains(bar)) {
      if (expCard) bezel.prepend(expCard);
      bezel.prepend(bar);
    }
  }
}

window.syncMainStageHouseView = function () {
  const mainStage = document.getElementById("main-pixel-house-stage");
  const oledBezel = document.getElementById("oled-bezel");
  if (!mainStage || !oledBezel) return;

  const hData = (window.APP_STATE && window.APP_STATE.house) || {};
  const st = hData.state || {};
  const curRoom = st.current_room || "office";

  // Mostra a Casinha Top-Down no lugar da carinha OLED sempre que o robô NÃO estiver no escritório,
  // ou enquanto estiver caminhando de volta, ou se o usuário clicou para espiar a casinha!
  const shouldShowHouse = curRoom !== "office" || _phForceHouseView || _phBotPos.walking;
  const speechBubble = document.querySelector(".speech-bubble");

  if (shouldShowHouse) {
    const wasHidden = mainStage.style.display === "none";
    oledBezel.style.display = "none";
    if (speechBubble) speechBubble.style.display = "none";
    mainStage.style.display = "block";
    if (wasHidden) {
      _setPixelHouseTarget(st.x || 40, st.y || 64, curRoom, !_phBotPos.walking);
    }
    renderPixelHouseUI();
    syncOledStatusBarLocation(true);
    if (!_phAnimRaf) {
      startPixelHouseLoop();
    }
    if (st.bubble_text) {
      const spk = document.getElementById("robot-speech-text");
      if (spk) spk.textContent = st.bubble_text;
    }
  } else {
    mainStage.style.display = "none";
    oledBezel.style.display = "";
    if (speechBubble) speechBubble.style.display = "";
    syncOledStatusBarLocation(false);
    if (CURRENT_GAME !== "pixel_house") {
      stopPixelHouseLoop();
    }
  }
};

window.sendLuquinhasOutOrPeekHouse = async function () {
  haptic(20);
  _phForceHouseView = true;
  window.syncMainStageHouseView();
  await triggerPixelHouseRoamNow(true);
};

window.closePeekHouseToFace = function () {
  haptic(15);
  _phForceHouseView = false;
  window.syncMainStageHouseView();
};

window.toggleOrRoamMainHouse = async function () {
  const hData = (window.APP_STATE && window.APP_STATE.house) || {};
  const st = hData.state || {};
  if (st.current_room && st.current_room !== "office") {
    await callLuquinhasToOffice();
  } else {
    _phForceHouseView = true;
    window.syncMainStageHouseView();
    await triggerPixelHouseRoamNow(false);
  }
};

async function openPixelHouseArena() {
  _phForceHouseView = true;
  const res = await apiGet("/api/app/house/state");
  if (res && res.success) {
    window.APP_STATE.house = res;
    if (res.state) {
      _setPixelHouseTarget(res.state.x || 40, res.state.y || 64, res.state.current_room || "office", true);
    }
  }
  _phAutoWalkTimer = 0;
  window.syncMainStageHouseView();
  renderPixelHouseUI();
  startPixelHouseLoop();
}

function stopPixelHouseLoop() {
  if (_phAnimRaf) {
    cancelAnimationFrame(_phAnimRaf);
    _phAnimRaf = null;
  }
}

window.onHouseServerUpdate = function (msg) {
  if (!msg || !msg.house) return;
  window.APP_STATE.house = msg.house;
  if (msg.house.state) {
    _setPixelHouseTarget(
      msg.house.state.x || 40,
      msg.house.state.y || 64,
      msg.house.state.current_room || "office",
      false
    );
  }
  if (msg.bonus_coins && msg.bonus_coins > 0) {
    spawnParticles("🪙", 6);
    showToast(`🎁 Surpresa na decoração! +${msg.bonus_coins} BotCoins!`);
  }
  window.syncMainStageHouseView();
  renderPixelHouseUI();
};

async function movePixelHouseRoom(roomId, objectId = null) {
  if (_phBusy) return;
  _phBusy = true;
  _phAutoWalkTimer = 0;
  if (_phReturnFaceTimer) {
    clearTimeout(_phReturnFaceTimer);
    _phReturnFaceTimer = null;
  }
  haptic(25);
  try {
    const res = await apiPost("/api/app/house/action", {
      action: objectId ? "interact_object" : "move_room",
      room_id: roomId,
      object_id: objectId,
    });
    if (res && res.success) {
      window.APP_STATE.house = res;
      if (res.state) {
        _setPixelHouseTarget(
          res.state.x || 40,
          res.state.y || 64,
          res.state.current_room || roomId,
          false
        );
      }
      window.syncMainStageHouseView();
      renderPixelHouseUI();
    }
  } finally {
    _phBusy = false;
  }
}

async function triggerPixelHouseRoamNow(silent = false) {
  if (_phBusy) return;
  _phBusy = true;
  _phAutoWalkTimer = 0;
  if (!silent) haptic(20);
  try {
    const res = await apiPost("/api/app/house/action", { action: "roam_now" });
    if (res && res.success) {
      window.APP_STATE.house = res;
      if (res.state) {
        _setPixelHouseTarget(
          res.state.x || 40,
          res.state.y || 64,
          res.state.current_room || "living_room",
          false
        );
      }
      window.syncMainStageHouseView();
      renderPixelHouseUI();
    }
  } finally {
    _phBusy = false;
  }
}

async function togglePixelHouseAutoRoam() {
  if (_phBusy) return;
  _phBusy = true;
  haptic(20);
  try {
    const hData = window.APP_STATE.house || {};
    const curAuto = hData.state ? hData.state.auto_roam !== false : true;
    const res = await apiPost("/api/app/house/action", {
      action: "toggle_auto_roam",
      enabled: !curAuto,
    });
    if (res && res.success) {
      window.APP_STATE.house = res;
      showToast(
        res.state && res.state.auto_roam
          ? "🚶 Passeio autônomo ativado! Luquinhas vai andar pela casa."
          : "⏸️ Passeio autônomo pausado."
      );
      renderPixelHouseUI();
    }
  } finally {
    _phBusy = false;
  }
}

async function callLuquinhasToOffice() {
  if (_phBusy) return;
  _phBusy = true;
  _phAutoWalkTimer = 0;
  _phForceHouseView = false;
  haptic([30, 50]);
  try {
    const res = await apiPost("/api/app/house/action", { action: "call_to_office" });
    if (res && res.success) {
      window.APP_STATE.house = res;
      if (res.state) {
        _setPixelHouseTarget(res.state.x || 40, res.state.y || 64, "office", false);
      }
      showToast("🖥️ Luquinhas está voltando pro Escritório!");
      renderPixelHouseUI();
      // Quando terminar de caminhar até a mesa do PC, volta automaticamente para a carinha OLED
      if (_phReturnFaceTimer) clearTimeout(_phReturnFaceTimer);
      _phReturnFaceTimer = setTimeout(() => {
        _phBotPos.walking = false;
        _phBotPos.waypoints = [];
        window.syncMainStageHouseView();
      }, 2400);
    }
  } finally {
    _phBusy = false;
  }
}

async function setPixelHouseTheme(themeId) {
  if (_phBusy) return;
  _phBusy = true;
  haptic(25);
  try {
    const res = await apiPost("/api/app/house/action", {
      action: "set_theme",
      theme_id: themeId,
    });
    if (res && res.success) {
      window.APP_STATE.house = res;
      const tInfo = res.active_theme_info || {};
      spawnParticles(tInfo.emoji || "✨", 6);
      showToast(`${tInfo.emoji || "🎨"} Tema alterado para ${tInfo.name || themeId}!`);
      renderPixelHouseUI();
    }
  } finally {
    _phBusy = false;
  }
}

async function refreshPixelHouseThought() {
  if (_phBusy) return;
  _phBusy = true;
  haptic(20);
  try {
    const res = await apiPost("/api/app/house/action", { action: "new_thought" });
    if (res && res.success) {
      window.APP_STATE.house = res;
      renderPixelHouseUI();
    }
  } finally {
    _phBusy = false;
  }
}

async function pushAwaySignToLcdNow() {
  haptic(20);
  const res = await apiPost("/api/app/house/action", { action: "push_lcd_sign" });
  if (res && res.success) {
    showToast("🪧 Plaquinha 'Volto Logo' reenviada para o visor LCD físico!");
  }
}

function renderPixelHouseUI() {
  const container = _getHouseStageContainer();
  if (!container) return;

  const hData = window.APP_STATE.house || {};
  const st = hData.state || {
    current_room: "office",
    current_object: "pc_desk",
    current_activity: "working_pc",
    activity_label: "Trabalhando no PC",
    status_tag: "💻 Trabalhando no PC",
    active_theme: "christmas",
    bubble_text: "Bem-vindo à minha casinha Top-Down em Pixel Art!",
    auto_roam: true,
    bot_wallet: 50,
    x: 40,
    y: 64,
  };
  const rooms = hData.rooms || [];
  const themes = hData.themes || [];
  const curRoom = hData.current_room_info || rooms.find((r) => r.id === st.current_room) || {
    id: "office",
    name: "Escritório",
    emoji: "🖥️",
    subtitle: "Terminal Conectado ao Visor LCD Físico",
    objects: [],
  };

  const robotLive = (window.APP_STATE && window.APP_STATE.robot) || {};
  const lightPct = Number(robotLive.light_percent ?? 50);
  const isDarkRoom = lightPct > 0 && lightPct < 15;

  const themesBarHtml = themes
    .map((t) => {
      const isAct = t.id === st.active_theme;
      return `
        <button type="button" class="ph-theme-pill ${isAct ? "active" : ""}" onclick="setPixelHouseTheme('${t.id}')">
          <span>${t.emoji}</span>
          <span>${escapeHtml(t.name)}</span>
        </button>
      `;
    })
    .join("");

  const autoRoamOn = st.auto_roam !== false;
  const lightBadge = isDarkRoom
    ? `🌙 Luz Apagada (${lightPct}%)`
    : `☀️ Luz: ${lightPct}%`;
  const botCoins = st.bot_wallet ?? 50;

  // Se o canvas da casinha já está montado no DOM, atualizamos apenas o conteúdo dinâmico
  const existingCanvas = container.querySelector("#pixel-house-canvas");
  if (existingCanvas) {
    const themesBar = container.querySelector(".ph-themes-bar");
    if (themesBar) themesBar.innerHTML = themesBarHtml;

    const stCont = container.querySelector("#ph-stage-container");
    if (stCont) {
      stCont.className = `ph-stage-container theme-${escapeHtml(st.active_theme)}`;
    }

    const bHead = container.querySelector(".ph-bubble-header-title");
    if (bHead) bHead.textContent = `LUQUINHAS (${(curRoom.name || "CASA").toUpperCase()}) • 🐱 BITCAT & 🐶 BITDOG`;

    const bText = container.querySelector("#ph-bubble-text");
    if (bText) bText.textContent = st.bubble_text || "Bip bop!";

    const wVal = container.querySelector("#ph-wallet-val");
    if (wVal) wVal.textContent = botCoins;

    const zBtn = container.querySelector("#ph-zoom-toggle-btn");
    if (zBtn) zBtn.textContent = _phCamera.targetZoom > 1.4 ? "🔍 1.0x" : "🔍 1.8x";

    if (st.bubble_text) {
      const spk = document.getElementById("robot-speech-text");
      if (spk) spk.textContent = st.bubble_text;
    }
    syncOledStatusBarLocation(true);
    return;
  }

  // Posição inicial precisa projetada pela câmera para a Tag Flutuante do robô no formato vertical 9:16 (240x426)
  const initScreenX = ((_phBotPos.x || 40) - _phCamera.x) * _phCamera.zoom + 120;
  const initScreenY = (((_phBotPos.y || 64) - 18) - _phCamera.y) * _phCamera.zoom + 213;
  const initPctX = Math.max(10, Math.min(90, (initScreenX / 240) * 100));
  const initPctY = Math.max(8, Math.min(92, (initScreenY / 426) * 100));

  container.innerHTML = `
    <div class="pixel-house-wrap">
      <!-- Card Amarelo de Fala de Luquinhas no Topo (Substitui o antigo card do TFT) -->
      <div class="ph-speech-bubble top-yellow-card" id="ph-speech-bubble">
        <div class="ph-bubble-header">
          <div class="ph-bubble-header-title">
            LUQUINHAS (${(curRoom.name || "CASA").toUpperCase()}) • 🐱 BITCAT & 🐶 BITDOG
          </div>
          <div style="display:flex;align-items:center;gap:6px;">
            <button type="button" class="ph-wallet-badge" onclick="openBotWalletModal()" title="Ver carteira e mesada do Luquinhas">
              🪙 <strong id="ph-wallet-val">${botCoins}</strong>
            </button>
            <button type="button" class="ph-bubble-refresh-btn" onclick="refreshPixelHouseThought()" title="Nova Fala">
              💭 Nova Fala
            </button>
          </div>
        </div>
        <div id="ph-bubble-text" class="ph-bubble-text">${escapeHtml(st.bubble_text || "Bip bop!")}</div>
      </div>

      <!-- Barra Superior de Troca de Temas (Largura Total Fluida sem botões comprimindo) -->
      <div class="ph-themes-bar" style="width:100%;margin:4px 0 8px 0;display:flex;gap:6px;overflow-x:auto;-webkit-overflow-scrolling:touch;">
        ${themesBarHtml}
      </div>

      <!-- Palco Pixel Art Top-Down em Proporção 9:16 Vertical para Smartphones -->
      <div class="ph-stage-container theme-${escapeHtml(st.active_theme)}" id="ph-stage-container">
        <!-- Botão Flutuante de Zoom -->
        <button type="button" id="ph-zoom-toggle-btn" class="ph-zoom-floating-btn" onclick="togglePixelHouseZoom()" title="Alternar entre Zoom no Cômodo e Visão Geral">
          🔍 ${_phCamera.targetZoom > 1.4 ? "1.0x" : "1.8x"}
        </button>

        <!-- Tag Flutuante Estilo AI-Agent Office em cima do Robô -->
        <div class="ph-agent-tag" id="ph-agent-tag" style="left:${initPctX}%;top:${initPctY}%;">
          <div class="ph-agent-tag-status" id="ph-agent-tag-status">
            ${escapeHtml(st.status_tag || st.activity_label || "Trabalhando")}
          </div>
          <div class="ph-agent-tag-sub" id="ph-agent-tag-sub">
            ${escapeHtml(curRoom.name)}
          </div>
        </div>

        <canvas id="pixel-house-canvas" width="480" height="854" title="Toque diretamente nos móveis da planta para interagir!"></canvas>
      </div>
    </div>
  `;

  if (st.bubble_text) {
    const spk = document.getElementById("robot-speech-text");
    if (spk) spk.textContent = st.bubble_text;
  }

  syncOledStatusBarLocation(true);

  const canvas = document.getElementById("pixel-house-canvas");
  if (canvas) {
    _bindPixelHouseCameraEvents(canvas);
    canvas.onclick = (ev) => {
      // Se estava arrastando a tela para mover a câmera, não considera clique
      if (_phCamera.dragDistance > 8) {
        return;
      }

      const rect = canvas.getBoundingClientRect();
      if (!rect.width || !rect.height) return;

      // Converte coordenadas do clique para a tela virtual 9:16 (240x426)
      const screenX = ((ev.clientX - rect.left) / rect.width) * 240;
      const screenY = ((ev.clientY - rect.top) / rect.height) * 426;

      // Inversão da transformação da câmera para achar coordenadas no mapa
      const mapX = ((screenX - 120) / _phCamera.zoom) + _phCamera.x;
      const mapY = ((screenY - 213) / _phCamera.zoom) + _phCamera.y;

      let bestRoomId = null;
      let bestObjId = null;
      let bestDist = 9999;

      rooms.forEach((r) => {
        (r.objects || []).forEach((o) => {
          const d = Math.hypot((o.x || 0) - mapX, (o.y || 0) - mapY);
          if (d < bestDist) {
            bestDist = d;
            bestRoomId = r.id;
            bestObjId = o.id;
          }
        });
      });

      if (bestRoomId && bestObjId && bestDist < 26) {
        onPixelHouseObjectClicked(bestRoomId, bestObjId);
        return;
      }

      const clickedRoom = _detectRoomAtCoord(mapX, mapY);
      if (clickedRoom && clickedRoom !== "corridor") {
        movePixelHouseRoom(clickedRoom, null);
      } else {
        refreshPixelHouseThought();
      }
    };
  }
}

window.onPixelHouseObjectClicked = function (roomId, objId) {
  haptic(20);
  movePixelHouseRoom(roomId, objId);
  if (["fridge", "sink_mirror", "cabinet", "console_tv", "google_home", "ac_thermostat"].includes(objId)) {
    setTimeout(() => {
      window.openMiamiNightsMenu(objId);
    }, 150);
  }
};

window.openMiamiNightsMenu = function (targetType) {
  haptic(25);
  const stage = document.getElementById("ph-stage-container");
  if (!stage) return;

  window.closeMiamiNightsMenu();

  const overlay = document.createElement("div");
  overlay.className = "miami-popup-overlay";
  overlay.id = "miami-popup-overlay";
  overlay.onclick = function (e) {
    if (e.target === overlay) window.closeMiamiNightsMenu();
  };

  const cats = (window.APP_STATE && window.APP_STATE.catalogs) || {};
  let titleHtml = "";
  let subHint = "";
  let itemsHtml = "";

  if (targetType === "fridge") {
    titleHtml = `<span>🍔 Geladeira • Comidinhas</span>`;
    subHint = "Toque num lanche para alimentar o Luquinhas:";
    const foods = cats.foods && cats.foods.length > 0 ? cats.foods : [
      { id: "apple", name: "Maçã", emoji: "🍎", cost: 10, hunger: 15 },
      { id: "pizza", name: "Pizza", emoji: "🍕", cost: 25, hunger: 35 },
      { id: "burger", name: "Burger", emoji: "🍔", cost: 30, hunger: 40 },
      { id: "sandwich", name: "Sanduba", emoji: "🥪", cost: 15, hunger: 20 },
      { id: "juice", name: "Suco", emoji: "🧃", cost: 10, hunger: 10 },
      { id: "coffee", name: "Café", emoji: "☕", cost: 12, hunger: 10 },
      { id: "cake", name: "Bolo", emoji: "🍰", cost: 20, hunger: 25 },
      { id: "sushi", name: "Sushi", emoji: "🍣", cost: 35, hunger: 50 },
    ];
    itemsHtml = foods.map((f) => `
      <button type="button" class="miami-item-btn" onclick="feedRobot('${f.id}', '${f.emoji}'); window.closeMiamiNightsMenu();" title="${escapeHtml(f.name)} (${f.cost} BotCoins)">
        <div class="miami-circle-icon">
          <span>${f.emoji}</span>
          <span class="miami-item-cost">🪙 ${f.cost}</span>
        </div>
        <span class="miami-item-label">${escapeHtml(f.name)}</span>
      </button>
    `).join("");
  } else if (targetType === "sink_mirror" || targetType === "cabinet") {
    titleHtml = `<span>💊 Farmácia & Cuidados</span>`;
    subHint = "Remédios e exames para cuidar da saúde do robô:";
    const meds = cats.medicines && cats.medicines.length > 0 ? cats.medicines : [
      { id: "vitamin", name: "Vitamina", emoji: "🍊", cost: 15, health: 20 },
      { id: "bandage", name: "Curativo", emoji: "🩹", cost: 20, health: 30 },
      { id: "syrup", name: "Xarope", emoji: "🍯", cost: 25, health: 40 },
      { id: "pill", name: "Remédio", emoji: "💊", cost: 40, health: 60 },
      { id: "nanobots", name: "Nanobots", emoji: "💉", cost: 60, health: 100 },
    ];
    const medsButtons = meds.map((m) => `
      <button type="button" class="miami-item-btn" onclick="healRobot('${m.id}', '${m.emoji}'); window.closeMiamiNightsMenu();" title="${escapeHtml(m.name)} (${m.cost} BotCoins)">
        <div class="miami-circle-icon med">
          <span>${m.emoji}</span>
          <span class="miami-item-cost">🪙 ${m.cost}</span>
        </div>
        <span class="miami-item-label">${escapeHtml(m.name)}</span>
      </button>
    `).join("");

    const scanBtn = `
      <button type="button" class="miami-item-btn" onclick="runMedicalScan(); window.closeMiamiNightsMenu();" title="Exame e Scan Médico Geral">
        <div class="miami-circle-icon med">
          <span>🩺</span>
          <span class="miami-item-cost">Grátis</span>
        </div>
        <span class="miami-item-label">Scan Geral</span>
      </button>
    `;
    itemsHtml = medsButtons + scanBtn;
  } else if (targetType === "console_tv") {
    titleHtml = `<span>📺 Smart TV da Sala</span>`;
    subHint = "Toque para reproduzir na TV via Home Assistant:";
    const playlists = (typeof getStoredPlaylists === "function" ? getStoredPlaylists() : []) || [];
    const plList = playlists.length > 0 ? playlists : [
      { id: "pl_lofi", name: "☕ Lofi Beats", url: "https://www.youtube.com/watch?v=rFZHOHl-L8A" },
      { id: "pl_pop", name: "🔥 Pop Hits", url: "https://www.youtube.com/playlist?list=PLMC9KNkIncKtPzgY-5rmhvj7fax8fdxoj" },
      { id: "pl_rock", name: "🎸 Rock Clássico", url: "https://www.youtube.com/watch?v=erfv9QasZAw" },
      { id: "pl_sertanejo", name: "🤠 Sertanejo", url: "https://www.youtube.com/watch?v=K44oVjSPbbk" },
      { id: "pl_chuva", name: "🌧️ Som Chuva", url: "https://www.youtube.com/watch?v=eTeD8DAta4c" }
    ];
    const plButtons = plList.map((p) => {
      const pEmoji = p.name.match(/\p{Emoji}/u)?.[0] || "📺";
      const shortName = p.name.replace(/\p{Emoji}/u, "").trim();
      return `
        <button type="button" class="miami-item-btn" onclick="playPlaylistOnTarget('${p.url}', 'media_player.tv'); window.closeMiamiNightsMenu();" title="Tocar ${escapeHtml(p.name)}">
          <div class="miami-circle-icon tv">
            <span>${pEmoji}</span>
            <span class="miami-item-cost">TV</span>
          </div>
          <span class="miami-item-label">${escapeHtml(shortName || p.name)}</span>
        </button>
      `;
    }).join("");

    const ctrlButtons = `
      <button type="button" class="miami-item-btn" onclick="sendHaMediaAction('media_play_pause', 'media_player.tv'); window.closeMiamiNightsMenu();" title="Pausar ou Retomar TV">
        <div class="miami-circle-icon tv">
          <span>⏯️</span>
          <span class="miami-item-cost">Pause</span>
        </div>
        <span class="miami-item-label">Play/Pause</span>
      </button>
      <button type="button" class="miami-item-btn" onclick="sendHaMediaAction('media_stop', 'media_player.tv'); window.closeMiamiNightsMenu();" title="Parar Reprodução">
        <div class="miami-circle-icon tv">
          <span>⏹️</span>
          <span class="miami-item-cost">Stop</span>
        </div>
        <span class="miami-item-label">Parar TV</span>
      </button>
    `;
    itemsHtml = plButtons + ctrlButtons;
  } else if (targetType === "google_home") {
    titleHtml = `<span>🔊 Google Home Speaker</span>`;
    subHint = "Toque para reproduzir no alto-falante inteligente:";
    const playlists = (typeof getStoredPlaylists === "function" ? getStoredPlaylists() : []) || [];
    const plList = playlists.length > 0 ? playlists : [
      { id: "pl_lofi", name: "☕ Lofi Beats", url: "https://www.youtube.com/watch?v=rFZHOHl-L8A" },
      { id: "pl_pop", name: "🔥 Pop Hits", url: "https://www.youtube.com/playlist?list=PLMC9KNkIncKtPzgY-5rmhvj7fax8fdxoj" },
      { id: "pl_rock", name: "🎸 Rock Clássico", url: "https://www.youtube.com/watch?v=erfv9QasZAw" },
      { id: "pl_sertanejo", name: "🤠 Sertanejo", url: "https://www.youtube.com/watch?v=K44oVjSPbbk" },
      { id: "pl_chuva", name: "🌧️ Som Chuva", url: "https://www.youtube.com/watch?v=eTeD8DAta4c" }
    ];
    const plButtons = plList.map((p) => {
      const pEmoji = p.name.match(/\p{Emoji}/u)?.[0] || "🔊";
      const shortName = p.name.replace(/\p{Emoji}/u, "").trim();
      return `
        <button type="button" class="miami-item-btn" onclick="playPlaylistOnTarget('${p.url}', 'media_player.home'); window.closeMiamiNightsMenu();" title="Tocar ${escapeHtml(p.name)}">
          <div class="miami-circle-icon music">
            <span>${pEmoji}</span>
            <span class="miami-item-cost">Home</span>
          </div>
          <span class="miami-item-label">${escapeHtml(shortName || p.name)}</span>
        </button>
      `;
    }).join("");

    const ctrlButtons = `
      <button type="button" class="miami-item-btn" onclick="sendHaMediaAction('media_play_pause', 'media_player.home'); window.closeMiamiNightsMenu();" title="Pausar ou Retomar Google Home">
        <div class="miami-circle-icon music">
          <span>⏯️</span>
          <span class="miami-item-cost">Pause</span>
        </div>
        <span class="miami-item-label">Play/Pause</span>
      </button>
      <button type="button" class="miami-item-btn" onclick="sendHaMediaAction('media_stop', 'media_player.home'); window.closeMiamiNightsMenu();" title="Parar Reprodução">
        <div class="miami-circle-icon music">
          <span>⏹️</span>
          <span class="miami-item-cost">Stop</span>
        </div>
        <span class="miami-item-label">Parar Home</span>
      </button>
    `;
    itemsHtml = plButtons + ctrlButtons;
  } else if (targetType === "ac_thermostat") {
    titleHtml = `<span>❄️ Ar-Condicionado & Clima</span>`;
    subHint = "Controle o clima do quarto pelo Home Assistant:";
    itemsHtml = `
      <button type="button" class="miami-item-btn" onclick="sendHaClimateAction('set_hvac_mode', null, 'cool'); window.closeMiamiNightsMenu();" title="Ligar Ar no Modo Frio">
        <div class="miami-circle-icon climate">
          <span>❄️</span>
          <span class="miami-item-cost">Cool</span>
        </div>
        <span class="miami-item-label">Ligar Frio</span>
      </button>
      <button type="button" class="miami-item-btn" onclick="sendHaClimateAction('set_temperature', 22); window.closeMiamiNightsMenu();" title="Ajustar para 22°C Agradável">
        <div class="miami-circle-icon climate">
          <span>🌡️</span>
          <span class="miami-item-cost">22°C</span>
        </div>
        <span class="miami-item-label">22°C Normal</span>
      </button>
      <button type="button" class="miami-item-btn" onclick="sendHaClimateAction('set_temperature', 20); window.closeMiamiNightsMenu();" title="Ajustar para 20°C Mais Gelado">
        <div class="miami-circle-icon climate">
          <span>🧊</span>
          <span class="miami-item-cost">20°C</span>
        </div>
        <span class="miami-item-label">20°C Gelado</span>
      </button>
      <button type="button" class="miami-item-btn" onclick="sendHaClimateAction('set_temperature', 24); window.closeMiamiNightsMenu();" title="Ajustar para 24°C Econômico">
        <div class="miami-circle-icon climate">
          <span>🍃</span>
          <span class="miami-item-cost">24°C</span>
        </div>
        <span class="miami-item-label">24°C Suave</span>
      </button>
      <button type="button" class="miami-item-btn" onclick="sendHaClimateAction('set_hvac_mode', null, 'fan_only'); window.closeMiamiNightsMenu();" title="Modo Ventilação">
        <div class="miami-circle-icon climate">
          <span>💨</span>
          <span class="miami-item-cost">Vent</span>
        </div>
        <span class="miami-item-label">Ventilar</span>
      </button>
      <button type="button" class="miami-item-btn" onclick="sendHaClimateAction('turn_off'); window.closeMiamiNightsMenu();" title="Desligar Ar-Condicionado">
        <div class="miami-circle-icon climate">
          <span>⭕</span>
          <span class="miami-item-cost">Off</span>
        </div>
        <span class="miami-item-label">Desligar</span>
      </button>
    `;
  }

  overlay.innerHTML = `
    <div class="miami-radial-card" onclick="event.stopPropagation()">
      <div class="miami-header">
        <div class="miami-title">${titleHtml}</div>
        <button type="button" class="miami-close-btn" onclick="window.closeMiamiNightsMenu()" title="Fechar">✕</button>
      </div>
      <div class="miami-sub-hint">${subHint}</div>
      <div class="miami-items-grid">
        ${itemsHtml}
      </div>
    </div>
  `;

  stage.appendChild(overlay);
};

window.closeMiamiNightsMenu = function () {
  const existing = document.getElementById("miami-popup-overlay");
  if (existing) existing.remove();
};

window.playPlaylistOnTarget = async function (url, entityId) {
  haptic(25);
  const isTv = entityId === "media_player.tv";
  const devName = isTv ? "TV da Sala" : "Google Home";
  try {
    if (typeof showToast === "function") {
      showToast(`Iniciando playlist no ${devName}...`);
    }
    await apiPost("/api/app/ha/media/play", { entity_id: entityId, url: url });
  } catch (err) {
    console.warn("Erro ao enviar playlist:", err);
  }
};

window.sendHaClimateAction = async function (action, temperature = null, hvac_mode = null) {
  haptic(25);
  if (typeof showToast === "function") {
    showToast("❄️ Enviando comando para o Ar-Condicionado...");
  }
  try {
    const res = await fetch("/api/app/ha/climate/control", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        action: action,
        temperature: temperature,
        hvac_mode: hvac_mode,
        entity_id: "climate.quarto_ar_condicionado"
      })
    });
    const data = await res.json();
    if (data.success || data.ok) {
      if (typeof showToast === "function") {
        showToast(data.message || "❄️ Clima atualizado no Home Assistant!");
      }
    } else {
      if (typeof showToast === "function") {
        showToast("⚠️ " + (data.error || "Não foi possível enviar comando ao HA"), "warning");
      }
    }
  } catch (err) {
    console.error("sendHaClimateAction erro:", err);
    if (typeof showToast === "function") {
      showToast("⚠️ Erro de rede ao comunicar com Home Assistant", "error");
    }
  }
};

window.openBotWalletModal = async function () {
  haptic(20);
  let expenses = [];
  try {
    const res = await fetch("/api/app/bot/expenses");
    const data = await res.json();
    if (data.success || data.ok) expenses = data.expenses || [];
  } catch (e) {
    console.error("Erro ao carregar extrato do robô:", e);
  }

  const hData = window.APP_STATE.house || {};
  const botCoins = hData.state?.bot_wallet ?? 50;
  // Saldo real do usuário em BotCoins no banco de dados
  const userCoins = Number(window.APP_STATE.profile?.botcoins ?? window.APP_STATE.profile?.coins ?? 0);

  const expListHtml = expenses.length > 0
    ? expenses.map(e => `
        <div style="display:flex;justify-content:space-between;align-items:center;padding:6px 0;border-bottom:1px solid rgba(255,255,255,0.08);font-size:0.73rem;">
          <div>
            <div style="color:#f8fafc;font-weight:700;">${escapeHtml(e.description || e.title || "Gasto")}</div>
            <div style="color:#64748b;font-size:0.62rem;margin-top:1px;">${new Date(e.timestamp * 1000).toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'})}</div>
          </div>
          <span style="color:${e.amount < 0 ? '#ef4444' : '#22c55e'};font-weight:800;font-size:0.8rem;">
            ${e.amount < 0 ? '' : '+'}${e.amount} 🪙
          </span>
        </div>
      `).join("")
    : `<div style="text-align:center;color:#94a3b8;font-size:0.72rem;padding:12px 0;">Nenhum gasto registrado ainda.</div>`;

  const existing = document.getElementById("bot-wallet-modal");
  if (existing) existing.remove();

  // Opções dinâmicas de botões baseadas no saldo disponível do usuário
  let buttonsHtml = "";
  if (userCoins >= 10) {
    buttonsHtml = `
      <button type="button" class="btn btn-ghost" style="padding:8px 4px;font-size:0.75rem;font-weight:800;border:1px solid rgba(253,224,71,0.35);color:#fde047;" onclick="transferBotCoins(5)">+5 🪙</button>
      <button type="button" class="btn btn-ghost" style="padding:8px 4px;font-size:0.75rem;font-weight:800;border:1px solid rgba(253,224,71,0.35);color:#fde047;" onclick="transferBotCoins(10)">+10 🪙</button>
      <button type="button" class="btn btn-ghost" style="padding:8px 4px;font-size:0.75rem;font-weight:800;border:1px solid rgba(253,224,71,0.35);color:#fde047;" onclick="transferBotCoins(${userCoins})">Tudo (${userCoins} 🪙)</button>
    `;
  } else if (userCoins > 0) {
    buttonsHtml = `
      <button type="button" class="btn btn-ghost" style="padding:8px 4px;font-size:0.75rem;font-weight:800;border:1px solid rgba(253,224,71,0.35);color:#fde047;" onclick="transferBotCoins(1)">+1 🪙</button>
      <button type="button" class="btn btn-ghost" style="padding:8px 4px;font-size:0.75rem;font-weight:800;border:1px solid rgba(253,224,71,0.35);color:#fde047;" onclick="transferBotCoins(${Math.max(1, Math.floor(userCoins / 2))})">+${Math.max(1, Math.floor(userCoins / 2))} 🪙</button>
      <button type="button" class="btn btn-ghost" style="padding:8px 4px;font-size:0.75rem;font-weight:800;border:1px solid rgba(253,224,71,0.35);color:#fde047;" onclick="transferBotCoins(${userCoins})">Tudo (${userCoins} 🪙)</button>
    `;
  } else {
    buttonsHtml = `
      <div style="grid-column: span 3; text-align:center; padding: 6px; font-size:0.72rem; color:#f87171; font-weight:700;">
        Você está sem BotCoins no momento!
      </div>
    `;
  }

  const modalHtml = `
    <div class="modal-overlay active" id="bot-wallet-modal" style="position:fixed;inset:0;z-index:99999;display:flex;align-items:center;justify-content:center;background:rgba(2,6,23,0.85);backdrop-filter:blur(12px);padding:16px;" onclick="if(event.target===this) this.remove()">
      <div class="modal-card" style="margin:auto;width:100%;max-width:370px;background:rgba(15,23,42,0.96);backdrop-filter:blur(24px);border:1px solid rgba(253,224,71,0.35);box-shadow:0 16px 45px rgba(0,0,0,0.7);border-radius:20px;padding:18px;">
        <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:14px;">
          <div style="display:flex;align-items:center;gap:8px;">
            <span style="font-size:1.5rem;">🪙</span>
            <div>
              <div style="font-size:0.92rem;font-weight:900;color:#fde047;letter-spacing:0.02em;">Carteira do Luquinhas</div>
              <div style="font-size:0.66rem;color:#cbd5e1;">Autonomia financeira para comer e gastar</div>
            </div>
          </div>
          <button type="button" class="btn btn-ghost" style="padding:2px 8px;font-size:0.85rem;" onclick="document.getElementById('bot-wallet-modal').remove()">✕</button>
        </div>

        <div style="display:flex;gap:8px;margin-bottom:14px;">
          <div style="flex:1;background:rgba(254,240,138,0.12);border:1px solid rgba(253,224,71,0.3);border-radius:14px;padding:10px;text-align:center;">
            <div style="font-size:0.64rem;color:#fde047;font-weight:800;text-transform:uppercase;">Saldo do Robô</div>
            <div style="font-size:1.35rem;font-weight:900;color:#fef08a;margin-top:2px;">${botCoins} <span style="font-size:0.8rem;">🪙</span></div>
          </div>
          <div style="flex:1;background:rgba(255,255,255,0.05);border:1px solid rgba(255,255,255,0.1);border-radius:14px;padding:10px;text-align:center;">
            <div style="font-size:0.64rem;color:#94a3b8;font-weight:800;text-transform:uppercase;">Seu Saldo</div>
            <div style="font-size:1.35rem;font-weight:900;color:#f8fafc;margin-top:2px;">${userCoins} <span style="font-size:0.8rem;">🪙</span></div>
          </div>
        </div>

        <div style="font-size:0.72rem;font-weight:800;color:#e2e8f0;margin-bottom:6px;">Transferir Mesada para o Robô:</div>
        <div style="display:grid;grid-template-columns:repeat(3, 1fr);gap:6px;margin-bottom:14px;">
          ${buttonsHtml}
        </div>

        <div style="font-size:0.72rem;font-weight:800;color:#cbd5e1;margin-bottom:6px;display:flex;align-items:center;gap:4px;">
          <span>📋 Extrato de Gastos do Luquinhas:</span>
        </div>
        <div style="max-height:140px;overflow-y:auto;background:rgba(0,0,0,0.35);border-radius:10px;padding:6px 10px;">
          ${expListHtml}
        </div>
      </div>
    </div>
  `;
  document.body.insertAdjacentHTML("beforeend", modalHtml);
};

window.transferBotCoins = async function (amount) {
  haptic(25);
  const userCoins = Number(window.APP_STATE.profile?.botcoins ?? window.APP_STATE.profile?.coins ?? 0);
  if (amount > userCoins) {
    if (typeof showToast === "function") {
      showToast(`⚠️ Saldo insuficiente! Você tem ${userCoins} 🪙.`, "warning");
    }
    return;
  }

  try {
    const res = await fetch("/api/app/bot/transfer_coins", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ amount: amount })
    });
    const data = await res.json();
    if (data.success || data.ok || res.ok) {
      if (typeof showToast === "function") {
        showToast(data.message || `Transferido ${amount} 🪙 para o Luquinhas!`);
      }
      const modal = document.getElementById("bot-wallet-modal");
      if (modal) modal.remove();

      // Sincroniza saldos locais
      if (window.APP_STATE.profile) {
        window.APP_STATE.profile.botcoins = data.user_botcoins ?? Math.max(0, userCoins - amount);
      }
      if (window.APP_STATE.house && window.APP_STATE.house.state) {
        window.APP_STATE.house.state.bot_wallet = data.bot_wallet ?? ((window.APP_STATE.house.state.bot_wallet || 0) + amount);
        const wEl = document.getElementById("ph-wallet-val");
        if (wEl) wEl.textContent = window.APP_STATE.house.state.bot_wallet;
      }

      if (typeof fetchCompanionData === "function") fetchCompanionData();
    } else {
      if (typeof showToast === "function") {
        showToast("⚠️ " + (data.error || "Não foi possível transferir moedas"), "warning");
      }
    }
  } catch (err) {
    console.error("transferBotCoins erro:", err);
    if (typeof showToast === "function") {
      showToast("⚠️ Erro ao transferir moedas", "error");
    }
  }
};

function startPixelHouseLoop() {
  stopPixelHouseLoop();
  _phLastFrameTs = performance.now();
  function frame(now) {
    const canvas = document.getElementById("pixel-house-canvas");
    if (!canvas) {
      _phAnimRaf = null;
      return;
    }
    const dt = Math.min(0.1, Math.max(0.005, (now - _phLastFrameTs) / 1000));
    _phLastFrameTs = now;

    const ctx = canvas.getContext("2d");
    if (ctx) {
      ctx.imageSmoothingEnabled = false;
      updatePixelHouseSimulation(dt, now / 1000);
      drawPixelHouseScene(ctx, now / 1000);
    }
    _phAnimRaf = requestAnimationFrame(frame);
  }
  _phAnimRaf = requestAnimationFrame(frame);
}

function _stepEntityWaypoints(ent, speed, dt) {
  if (ent.waypoints && ent.waypoints.length > 0) {
    const wp = ent.waypoints[0];
    const dx = wp.x - ent.x;
    const dy = wp.y - ent.y;
    const dist = Math.hypot(dx, dy);

    if (dist <= speed * dt) {
      ent.x = wp.x;
      ent.y = wp.y;
      ent.waypoints.shift();
    } else {
      ent.x += (dx / dist) * speed * dt;
      ent.y += (dy / dist) * speed * dt;
      if (Math.abs(dx) > Math.abs(dy)) {
        ent.dir = dx > 0 ? "right" : "left";
      } else {
        ent.dir = dy > 0 ? "down" : "up";
      }
    }
    ent.walking = true;
    const curR = _detectRoomAtCoord(ent.x, ent.y);
    if (curR !== "corridor") ent.room = curR;
    return true;
  }
  ent.walking = false;
  return false;
}

function _updatePetPatrol(pet, speed, dt, minWait, maxWait) {
  if (!_stepEntityWaypoints(pet, speed, dt)) {
    pet.waitTimer -= dt;
    if (pet.waitTimer <= 0) {
      const candidates = _PH_PET_SPOTS.filter(
        (s) => Math.hypot(s.x - pet.x, s.y - pet.y) > 22
      );
      const pick = candidates[Math.floor(Math.random() * candidates.length)] || _PH_PET_SPOTS[0];
      pet.waypoints = _buildHousePath(pet.x, pet.y, pet.room, pick.x, pick.y, pick.room);
      pet.waitTimer = minWait + Math.random() * (maxWait - minWait);
    }
  }
}

function updatePixelHouseSimulation(dt, t) {
  const hData = window.APP_STATE.house || {};
  const st = hData.state || {};
  const rooms = hData.rooms || [];

  // 1. Movimento por Waypoints do Robô Luquinhas (pelas portas e corredores)
  if (!_stepEntityWaypoints(_phBotPos, 36, dt)) {
    _phBotPos.room = st.current_room || _phBotPos.room || "office";
    if (st.auto_roam !== false && !_phBusy) {
      _phAutoWalkTimer += dt;
      if (_phAutoWalkTimer > 25) {
        _phAutoWalkTimer = 0;
        triggerPixelHouseRoamNow(true);
      }
    }
  }

  // 2. Movimento com Pathfinding do Gatinho (BitCat) e do Cachorrinho (BitDog) — SEM atravessar paredes!
  _updatePetPatrol(_phCatPos, 15, dt, 4.0, 9.0);
  _updatePetPatrol(_phDogPos, 19, dt, 3.0, 7.5);

  // 3. Atualiza posição da Tag Estilo AI-Agent acima da cabeça do Luquinhas
  // Projeta a posição do robô através da câmera para manter o balão 100% alinhado com qualquer zoom/pan!
  const tagEl = document.getElementById("ph-agent-tag");
  const statusEl = document.getElementById("ph-agent-tag-status");
  const subEl = document.getElementById("ph-agent-tag-sub");
  if (tagEl) {
    const screenX = (_phBotPos.x - _phCamera.x) * _phCamera.zoom + 120;
    const screenY = ((_phBotPos.y - 18) - _phCamera.y) * _phCamera.zoom + 213;
    const pctX = (screenX / 240) * 100;
    const pctY = (screenY / 426) * 100;

    // Se estiver muito fora da área visível por arrasto da câmera, oculta temporariamente
    if (pctX < -25 || pctX > 125 || pctY < -25 || pctY > 125) {
      tagEl.style.display = "none";
    } else {
      tagEl.style.display = "";
      tagEl.style.left = `${pctX}%`;
      tagEl.style.top = `${pctY}%`;
    }

    const destRoomObj = rooms.find((r) => r.id === (st.current_room || "office"));
    const destRoomName = destRoomObj ? destRoomObj.name : "Casa";

    if (_phBotPos.walking) {
      if (statusEl) statusEl.textContent = `🚶 Indo p/ ${destRoomName.split(" ")[0]}...`;
      if (subEl) subEl.textContent = st.activity_label || destRoomName;
    } else {
      if (statusEl) statusEl.textContent = st.status_tag || st.activity_label || "Ativo";
      if (subEl) subEl.textContent = destRoomName;
    }
  }
}

function _pxRect(ctx, x, y, w, h, color) {
  ctx.fillStyle = color;
  ctx.fillRect(Math.round(x), Math.round(y), Math.round(w), Math.round(h));
}

function _drawTiledFloor(ctx, rx, ry, rw, rh, colA, colB, gridLineCol = "rgba(0,0,0,0.12)") {
  _pxRect(ctx, rx, ry, rw, rh, colA);
  const tile = 8;
  for (let y = ry; y < ry + rh; y += tile) {
    for (let x = rx; x < rx + rw; x += tile) {
      const even = (((x - rx) / tile + (y - ry) / tile) | 0) % 2 === 0;
      const w = Math.min(tile, rx + rw - x);
      const h = Math.min(tile, ry + rh - y);
      if (!even) {
        _pxRect(ctx, x, y, w, h, colB);
      }
      _pxRect(ctx, x, y, w, 1, gridLineCol);
      _pxRect(ctx, x, y, 1, h, gridLineCol);
    }
  }
}

function _drawCarpet(ctx, x, y, w, h, mainCol = "#991b1b", borderCol = "#fbbf24") {
  _pxRect(ctx, x, y, w, h, borderCol);
  _pxRect(ctx, x + 1, y + 1, w - 2, h - 2, "#1e1b4b");
  _pxRect(ctx, x + 2, y + 2, w - 4, h - 4, mainCol);
}

function _drawWallPlaque(ctx, x, y, w, accentCol = "#fbbf24", bgCol = "#1e293b") {
  _pxRect(ctx, x, y, w, 11, "#451a03");
  _pxRect(ctx, x + 1, y + 1, w - 2, 9, "#78350f");
  _pxRect(ctx, x + 2, y + 2, w - 4, 7, bgCol);
  for (let gx = x + 4; gx < x + w - 5; gx += 5) {
    _pxRect(ctx, gx, y + 4, 3, 1, accentCol);
    _pxRect(ctx, gx + 1, y + 3, 1, 4, accentCol);
  }
}

function _drawPottedPlant(ctx, x, y, variant = 0, isHalloween = false) {
  _pxRect(ctx, x + 2, y + 7, 6, 5, isHalloween ? "#4c1d95" : "#78350f");
  _pxRect(ctx, x + 1, y + 6, 8, 2, isHalloween ? "#6d28d9" : "#92400e");
  if (isHalloween) {
    // Planta carnívora / galhos roxos de Halloween
    _pxRect(ctx, x + 2, y + 2, 6, 4, "#581c87");
    _pxRect(ctx, x + 3, y, 4, 3, "#a855f7");
    _pxRect(ctx, x + 4, y + 1, 2, 1, "#f97316");
  } else if (variant === 1) {
    _pxRect(ctx, x + 4, y + 1, 2, 6, "#16a34a");
    _pxRect(ctx, x + 2, y + 3, 2, 2, "#22c55e");
    _pxRect(ctx, x + 6, y + 2, 2, 2, "#22c55e");
  } else {
    _pxRect(ctx, x + 1, y + 2, 8, 4, "#15803d");
    _pxRect(ctx, x + 2, y, 6, 3, "#22c55e");
    _pxRect(ctx, x + 3, y + 1, 2, 2, "#4ade80");
  }
}

function _drawSpiderWeb(ctx, x, y, flipX = false) {
  const c = "rgba(226, 232, 240, 0.55)";
  const dx = flipX ? -1 : 1;
  for (let i = 0; i < 9; i++) {
    _pxRect(ctx, x + i * dx, y, 1, 1, c);
    _pxRect(ctx, x, y + i, 1, 1, c);
    if (i < 7) _pxRect(ctx, x + i * dx, y + i, 1, 1, c);
  }
  _pxRect(ctx, x + 4 * dx, y + 1, 1, 3, c);
  _pxRect(ctx, x + 1 * dx, y + 4, 3, 1, c);
  _pxRect(ctx, x + 7 * dx, y + 2, 1, 4, c);
  _pxRect(ctx, x + 2 * dx, y + 7, 4, 1, c);
}

function _drawJackOLantern(ctx, x, y, t) {
  // Sombra
  _pxRect(ctx, x + 1, y + 8, 8, 2, "rgba(0,0,0,0.45)");
  // Corpo da abóbora com gomos
  _pxRect(ctx, x, y + 1, 10, 7, "#ea580c");
  _pxRect(ctx, x + 1, y, 8, 8, "#f97316");
  _pxRect(ctx, x + 4, y - 2, 2, 2, "#15803d"); // Cabinho verde
  // Olhos e boca iluminados piscando
  const glow = Math.floor(t * 5 + x) % 2 === 0 ? "#fde047" : "#fef08a";
  _pxRect(ctx, x + 2, y + 2, 2, 2, glow);
  _pxRect(ctx, x + 6, y + 2, 2, 2, glow);
  _pxRect(ctx, x + 2, y + 5, 6, 2, glow);
  _pxRect(ctx, x + 4, y + 5, 1, 1, "#ea580c"); // Dente da abóbora
}

function _drawPixelSkull(ctx, x, y) {
  _pxRect(ctx, x + 1, y, 5, 4, "#f1f5f9");
  _pxRect(ctx, x + 2, y + 4, 3, 2, "#cbd5e1");
  _pxRect(ctx, x + 2, y + 2, 1, 1, "#0f172a");
  _pxRect(ctx, x + 4, y + 2, 1, 1, "#0f172a");
}

function drawPixelHouseScene(ctx, t) {
  const CW = 480;
  const CH = 854;

  // Atualiza interpolação suave da câmera (zoom dinâmico e arrasto)
  _updatePixelHouseCamera(0.016);

  ctx.save();
  ctx.clearRect(0, 0, CW, CH);
  ctx.imageSmoothingEnabled = false;

  // Centraliza no canvas 9:16 com resolução 2x (High-DPI 480x854) para pixel art ultra nítido no zoom
  ctx.translate(CW / 2, CH / 2);
  ctx.scale(_phCamera.zoom * 2, _phCamera.zoom * 2);
  ctx.translate(-_phCamera.x, -_phCamera.y);

  const hData = window.APP_STATE.house || {};
  const st = hData.state || {
    current_room: "office",
    current_object: "pc_desk",
    active_theme: "christmas",
    pose: "typing",
    x: 40,
    y: 64,
  };
  const theme = st.active_theme || "christmas";
  const isHw = theme === "halloween";
  const activeRoom = st.current_room || "office";

  // Fundo base das paredes divisórias (planta 240x200)
  _pxRect(ctx, 0, 0, 240, 200, isHw ? "#12071f" : "#1e293b");

  // Paleta de Tapetes (Roxo/Laranja no Halloween, Vermelho/Dourado nos demais)
  const rugMain = isHw ? "#4c1d95" : "#991b1b";
  const rugBorder = isHw ? "#f97316" : "#fbbf24";
  const topWallCol = isHw ? "#2e1065" : "#cbd5e1";
  const topWallTrim = isHw ? "#f97316" : "#64748b";

  // ==========================================================================
  // 1. PISOS QUADRICULADOS TOP-DOWN (Com Paleta Assombrada no Halloween!)
  // ==========================================================================
  // Escritório (Top-Left: x 4..78, y 4..104)
  _drawTiledFloor(
    ctx,
    4,
    20,
    74,
    84,
    isHw ? "#2a1b3d" : "#8fa2b4",
    isHw ? "#221533" : "#8295a7"
  );
  _pxRect(ctx, 4, 4, 74, 16, topWallCol);
  _pxRect(ctx, 4, 18, 74, 2, topWallTrim);

  // Sala de Estar (Top-Center: x 82..158, y 4..104)
  _drawTiledFloor(
    ctx,
    82,
    20,
    76,
    84,
    isHw ? "#1f2924" : "#92afa5",
    isHw ? "#18211d" : "#85a298"
  );
  _pxRect(ctx, 82, 4, 76, 16, topWallCol);
  _pxRect(ctx, 82, 18, 76, 2, topWallTrim);

  // Cozinha (Top-Right: x 162..236, y 4..104)
  _drawTiledFloor(
    ctx,
    162,
    20,
    74,
    84,
    isHw ? "#361f14" : "#b8ab96",
    isHw ? "#2b180f" : "#ab9e89"
  );
  _pxRect(ctx, 162, 4, 74, 16, topWallCol);
  _pxRect(ctx, 162, 18, 74, 2, topWallTrim);

  // Corredor Central (Meio: x 4..236, y 106..120)
  _drawTiledFloor(
    ctx,
    4,
    106,
    232,
    14,
    isHw ? "#1e1b2e" : "#64748b",
    isHw ? "#161324" : "#57667a"
  );

  // Quarto (Bottom-Left: x 4..136, y 124..196)
  _drawTiledFloor(
    ctx,
    4,
    136,
    132,
    60,
    isHw ? "#2d122b" : "#7c5841",
    isHw ? "#230d21" : "#6f4d38"
  );
  _pxRect(ctx, 4, 124, 132, 12, topWallCol);
  _pxRect(ctx, 4, 135, 132, 2, topWallTrim);

  // Banheiro (Bottom-Right: x 140..236, y 124..196)
  _drawTiledFloor(
    ctx,
    140,
    136,
    96,
    60,
    isHw ? "#133337" : "#78b0be",
    isHw ? "#0e272a" : "#6ba3b1"
  );
  _pxRect(ctx, 140, 124, 96, 12, topWallCol);
  _pxRect(ctx, 140, 135, 96, 2, topWallTrim);

  // ==========================================================================
  // 2. PAREDES INTERNAS E ABERTURAS DE PORTAS
  // ==========================================================================
  const wallFill = isHw ? "#090412" : "#0f172a";
  const doorSill = isHw ? "#581c87" : "#94a3b8";

  // Parede entre Escritório e Sala (x = 78..82), porta lateral em y = 74..90
  _pxRect(ctx, 78, 4, 4, 70, wallFill);
  _pxRect(ctx, 78, 74, 4, 16, doorSill);
  _pxRect(ctx, 78, 90, 4, 16, wallFill);

  // Parede entre Sala e Cozinha (x = 158..162), porta lateral em y = 74..90
  _pxRect(ctx, 158, 4, 4, 70, wallFill);
  _pxRect(ctx, 158, 74, 4, 16, doorSill);
  _pxRect(ctx, 158, 90, 4, 16, wallFill);

  // Parede superior do Corredor (y = 104..106) com portas em x=40, x=120, x=200
  _pxRect(ctx, 4, 104, 232, 3, wallFill);
  _pxRect(ctx, 32, 104, 16, 3, doorSill);
  _pxRect(ctx, 112, 104, 16, 3, doorSill);
  _pxRect(ctx, 192, 104, 16, 3, doorSill);

  // Parede inferior do Corredor (y = 120..124) com portas em x=70 (Quarto) e x=188 (Banheiro)
  _pxRect(ctx, 4, 120, 232, 4, wallFill);
  _pxRect(ctx, 62, 120, 16, 17, doorSill);
  _pxRect(ctx, 180, 120, 16, 17, doorSill);

  // Parede entre Quarto e Banheiro (x = 136..140)
  _pxRect(ctx, 136, 124, 4, 72, wallFill);

  // Destaque luminoso no cômodo ativo
  const roomBounds = {
    office: [4, 4, 74, 100],
    living_room: [82, 4, 76, 100],
    kitchen: [162, 4, 74, 100],
    bedroom: [4, 124, 132, 72],
    bathroom: [140, 124, 96, 72],
  }[activeRoom];
  if (roomBounds) {
    ctx.strokeStyle = isHw ? "rgba(249, 115, 22, 0.65)" : "rgba(56, 189, 248, 0.55)";
    ctx.lineWidth = 1;
    ctx.strokeRect(roomBounds[0] + 0.5, roomBounds[1] + 0.5, roomBounds[2] - 1, roomBounds[3] - 1);
  }

  // Placas decorativas nas paredes superiores
  _drawWallPlaque(ctx, 22, 5, 36, isHw ? "#f97316" : "#38bdf8", isHw ? "#1e1b4b" : "#1e293b");
  _drawWallPlaque(ctx, 102, 5, 36, isHw ? "#a855f7" : "#fbbf24", isHw ? "#1e1b4b" : "#1e293b");
  _drawWallPlaque(ctx, 180, 5, 36, isHw ? "#22c55e" : "#f87171", isHw ? "#1e1b4b" : "#1e293b");

  // Luzinhas de Natal, Bandeirinhas ou Luzes Assombradas de Halloween nas paredes!
  if (theme === "christmas") {
    const bulbCols = ["#ef4444", "#22c55e", "#fbbf24", "#38bdf8"];
    for (let lx = 8; lx < 232; lx += 9) {
      const col = bulbCols[(((lx / 9) | 0) + Math.floor(t * 3)) % bulbCols.length];
      _pxRect(ctx, lx, 18, 2, 2, col);
    }
  } else if (isHw) {
    // Cordão de mini-abóboras e luzes roxas/verdes piscando!
    const hwCols = ["#f97316", "#a855f7", "#22c55e", "#fde047"];
    for (let lx = 8; lx < 232; lx += 8) {
      const col = hwCols[(((lx / 8) | 0) + Math.floor(t * 4)) % hwCols.length];
      _pxRect(ctx, lx, 18, 3, 2, col);
    }
    // Teias de aranha nos cantos dos cômodos!
    _drawSpiderWeb(ctx, 4, 20, false);
    _drawSpiderWeb(ctx, 77, 20, true);
    _drawSpiderWeb(ctx, 82, 20, false);
    _drawSpiderWeb(ctx, 235, 20, true);
    _drawSpiderWeb(ctx, 4, 136, false);
    _drawSpiderWeb(ctx, 235, 136, true);
  } else if (theme === "carnival" || theme === "easter") {
    const flagCols = ["#ec4899", "#facc15", "#22d3ee", "#a855f7"];
    for (let fx = 8; fx < 232; fx += 10) {
      _pxRect(ctx, fx, 18, 4, 2, flagCols[((fx / 10) | 0) % flagCols.length]);
    }
  }

  // ==========================================================================
  // 3. CÔMODO 1: ESCRITÓRIO (Top-Left: x 4..78, y 4..104)
  //    Computador Super Detalhado (Monitor + Teclado + Mouse + Gabinete + Cadeira)
  // ==========================================================================
  _drawCarpet(ctx, 20, 42, 42, 34, rugMain, rugBorder);

  // Estante de Livros na parede esquerda (x: 7..25, y: 20..36)
  _pxRect(ctx, 7, 20, 18, 16, "#451a03");
  _pxRect(ctx, 8, 21, 16, 14, "#78350f");
  _pxRect(ctx, 9, 22, 14, 5, "#271202");
  _pxRect(ctx, 10, 23, 3, 4, "#ef4444");
  _pxRect(ctx, 14, 23, 3, 4, "#3b82f6");
  _pxRect(ctx, 18, 23, 4, 4, "#10b981");
  _pxRect(ctx, 9, 29, 14, 5, "#271202");
  _pxRect(ctx, 10, 30, 4, 4, "#f59e0b");
  _pxRect(ctx, 15, 30, 5, 4, "#a855f7");
  if (isHw) _drawPixelSkull(ctx, 18, 15);

  // Rack Servidor IA na parede direita do escritório (x: 56..73, y: 20..38)
  _pxRect(ctx, 56, 20, 17, 18, "#0f172a");
  _pxRect(ctx, 58, 22, 13, 14, "#1e293b");
  for (let sy = 23; sy <= 31; sy += 4) {
    const blink = ((sy + Math.floor(t * 6)) % 2) === 0;
    _pxRect(ctx, 59, sy, 11, 3, "#090d16");
    _pxRect(ctx, 60, sy + 1, 3, 1, blink ? "#22c55e" : "#06b6d4");
    _pxRect(ctx, 65, sy + 1, 4, 1, !blink ? "#f59e0b" : "#ef4444");
  }

  // MESA DO COMPUTADOR COMPLETA (x: 22..58, y: 45..59)
  _pxRect(ctx, 22, 45, 36, 14, "#451a03"); // Contorno escuro 3D da mesa
  _pxRect(ctx, 23, 46, 34, 11, "#d97706"); // Tampo de madeira clara
  _pxRect(ctx, 23, 57, 34, 2, "#92400e"); // Borda frontal da mesa

  // Gabinete PC Gamer com LED RGB à esquerda da mesa (x: 24..29, y: 41..51)
  _pxRect(ctx, 24, 41, 6, 10, "#0f172a");
  _pxRect(ctx, 25, 42, 4, 8, "#1e293b");
  _pxRect(ctx, 26, 43, 2, 6, isHw ? "#f97316" : "#22d3ee"); // Fita RGB do gabinete

  // Monitor Widescreen Grande com Base (x: 31..49, y: 36..48)
  _pxRect(ctx, 38, 46, 4, 3, "#64748b"); // Pedestal do monitor
  _pxRect(ctx, 35, 48, 10, 1, "#94a3b8"); // Base apoiada na mesa
  _pxRect(ctx, 31, 36, 18, 11, "#e2e8f0"); // Moldura prateada clara do monitor
  _pxRect(ctx, 32, 37, 16, 9, "#090d16"); // Tela escura do monitor
  // Linhas de código coloridas animadas na tela do PC
  const cLine = Math.floor(t * 5) % 3;
  _pxRect(ctx, 34, 39, 7, 1, "#22c55e");
  _pxRect(ctx, 34, 41, 11, 1, "#38bdf8");
  _pxRect(ctx, 34, 43, 5 + cLine * 2, 1, "#f43f5e");
  // Webcam piscando no topo do monitor
  _pxRect(ctx, 39, 35, 2, 1, Math.floor(t * 2) % 2 === 0 ? "#ef4444" : "#22c55e");

  // Teclado Mecânico Detalhado sobre a mesa (x: 32..46, y: 51..56)
  _pxRect(ctx, 32, 51, 14, 5, "#1e293b");
  for (let kx = 33; kx <= 44; kx += 2) {
    _pxRect(ctx, kx, 52, 1, 1, "#e2e8f0");
    _pxRect(ctx, kx, 54, 1, 1, "#94a3b8");
  }
  _pxRect(ctx, 36, 55, 6, 1, "#38bdf8"); // Barra de espaço iluminada

  // Mousepad + Mouse sem fio à direita do teclado (x: 48..55, y: 50..56)
  _pxRect(ctx, 48, 50, 7, 6, "#0f172a"); // Mousepad
  _pxRect(ctx, 50, 51, 3, 4, "#f8fafc"); // Mouse branco
  _pxRect(ctx, 51, 51, 1, 2, "#38bdf8"); // Scroll do mouse

  // Cadeira Giratória de Escritório em frente à mesa (x: 34..46, y: 60..71)
  _pxRect(ctx, 35, 60, 10, 8, "#16a34a"); // Assento estofado verde
  _pxRect(ctx, 33, 61, 2, 6, "#14532d"); // Braço esquerdo da cadeira
  _pxRect(ctx, 45, 61, 2, 6, "#14532d"); // Braço direito da cadeira
  _pxRect(ctx, 34, 67, 12, 4, "#15803d"); // Encosto curvado traseiro

  // Lixeirinha de escritório ao lado da mesa (x: 63..69, y: 52..59)
  _pxRect(ctx, 63, 52, 6, 7, "#cbd5e1");
  _pxRect(ctx, 64, 53, 4, 2, "#475569");

  // Poltrona / Cantinho do Café no Escritório (x: 12..30, y: 76..92)
  _drawCarpet(ctx, 12, 76, 20, 16, isHw ? "#311042" : "#1e3a8a", isHw ? "#a855f7" : "#38bdf8");
  _pxRect(ctx, 15, 78, 14, 11, "#0284c7");
  _pxRect(ctx, 17, 80, 10, 7, "#38bdf8");

  _drawPottedPlant(ctx, 6, 90, 0, isHw);
  if (isHw) {
    _drawJackOLantern(ctx, 63, 86, t);
  } else {
    _drawPottedPlant(ctx, 64, 90, 1, false);
  }

  // ==========================================================================
  // 4. CÔMODO 2: SALA DE ESTAR (Top-Center: x 82..158, y 4..104)
  //    Sofá de 3 Lugares Bem Definido + Mesinha de Centro + TV Widescreen
  // ==========================================================================
  _drawCarpet(ctx, 98, 42, 44, 45, rugMain, rugBorder);

  // RACK DE MADEIRA + CAIXAS DE SOM + TV WIDESCREEN + VIDEOGAME (x: 100..140, y: 19..37)
  _pxRect(ctx, 100, 27, 40, 10, "#451a03"); // Moldura do Rack
  _pxRect(ctx, 101, 28, 38, 8, "#92400e");
  // Caixas de som estéreo nas laterais do rack
  _pxRect(ctx, 102, 21, 5, 13, "#0f172a");
  _pxRect(ctx, 103, 23, 3, 3, "#64748b");
  _pxRect(ctx, 103, 28, 3, 4, "#94a3b8");
  _pxRect(ctx, 133, 21, 5, 13, "#0f172a");
  _pxRect(ctx, 134, 23, 3, 3, "#64748b");
  _pxRect(ctx, 134, 28, 3, 4, "#94a3b8");

  // TV Widescreen Grande no centro (x: 108..132, y: 18..31)
  _pxRect(ctx, 108, 18, 24, 13, "#0f172a"); // Moldura preta da TV
  _pxRect(ctx, 109, 19, 22, 10, isHw ? "#3b0764" : "#0284c7"); // Tela da TV
  _pxRect(ctx, 109, 26, 22, 3, isHw ? "#4c1d95" : "#16a34a"); // Chão do jogo na TV
  // Personagem / Ação animada passando na TV
  const tvHeroX = 111 + (Math.floor(t * 8) % 16);
  _pxRect(ctx, tvHeroX, 23, 3, 3, isHw ? "#f97316" : "#facc15");
  // Console 16-Bits embaixo da TV + 2 Controles
  _pxRect(ctx, 116, 32, 8, 4, "#334155");
  _pxRect(ctx, 117, 33, 2, 1, "#ef4444");
  _pxRect(ctx, 111, 35, 3, 2, "#e2e8f0"); // Controle 1
  _pxRect(ctx, 126, 35, 3, 2, "#e2e8f0"); // Controle 2

  // Mesinha de Centro entre o Sofá e a TV (x: 109..131, y: 50..58)
  _pxRect(ctx, 109, 50, 22, 8, "#451a03");
  _pxRect(ctx, 110, 51, 20, 6, "#b45309");
  _pxRect(ctx, 113, 52, 5, 4, "#fef08a"); // Balde de pipoca
  _pxRect(ctx, 114, 52, 3, 2, "#ef4444");
  _pxRect(ctx, 123, 53, 4, 2, "#1e293b"); // Controle remoto da TV

  // SOFÁ DE 3 LUGARES SUPER DETALHADO (x: 98..142, y: 65..84)
  const sofaDark = isHw ? "#3b0764" : "#7f1d1d";
  const sofaMain = isHw ? "#6b21a8" : "#dc2626";
  const sofaCushion = isHw ? "#9333ea" : "#ef4444";
  const pillowCol = isHw ? "#f97316" : "#fde047";

  // Contorno externo do sofá
  _pxRect(ctx, 98, 65, 44, 19, "#1e1b4b");
  // 3 Almofadas de Assento (divididas por costuras escuras)
  _pxRect(ctx, 104, 66, 32, 12, sofaCushion);
  _pxRect(ctx, 114, 66, 1, 12, sofaDark); // Costura assento 1-2
  _pxRect(ctx, 125, 66, 1, 12, sofaDark); // Costura assento 2-3
  // Braços largos acolchoados na esquerda e na direita
  _pxRect(ctx, 99, 65, 5, 17, sofaMain);
  _pxRect(ctx, 100, 66, 3, 14, sofaCushion);
  _pxRect(ctx, 136, 65, 5, 17, sofaMain);
  _pxRect(ctx, 137, 66, 3, 14, sofaCushion);
  // Encosto traseiro fofinho na parte inferior (pois o sofá olha para a TV acima!)
  _pxRect(ctx, 99, 78, 42, 5, sofaDark);
  _pxRect(ctx, 101, 79, 38, 3, sofaMain);
  // Duas almofadinhas decorativas nos cantos do sofá
  _pxRect(ctx, 105, 73, 5, 4, pillowCol);
  _pxRect(ctx, 130, 73, 5, 4, pillowCol);

  // MESINHA LATERAL DA SALA (x: 88..96, y: 70..80)
  _pxRect(ctx, 88, 70, 9, 10, "#451a03"); // Madeira da mesinha lateral
  _pxRect(ctx, 89, 71, 7, 8, "#b45309");
  _pxRect(ctx, 91, 73, 3, 4, "#0284c7"); // Livro / Objeto decorativo na mesinha

  // Decoração Sazonal Principal à esquerda da Sala (x: 84..98, y: 28..54)
  if (theme === "christmas") {
    _pxRect(ctx, 85, 36, 14, 14, "#15803d");
    _pxRect(ctx, 87, 32, 10, 12, "#16a34a");
    _pxRect(ctx, 89, 29, 6, 8, "#22c55e");
    _pxRect(ctx, 91, 26, 3, 3, "#facc15");
    const bOn = Math.floor(t * 3) % 2 === 0;
    _pxRect(ctx, 88, 39, 2, 2, bOn ? "#ef4444" : "#fde047");
    _pxRect(ctx, 94, 37, 2, 2, bOn ? "#38bdf8" : "#ef4444");
    _pxRect(ctx, 86, 49, 5, 4, "#ef4444");
    _pxRect(ctx, 93, 50, 4, 4, "#3b82f6");
  } else if (isHw) {
    // CALDEIRÃO DE BRUXA BORBULHANDO POÇÃO VERDE NEON + ABÓBORA!
    _pxRect(ctx, 86, 36, 12, 3, "#ef4444"); // Brasa de fogo roxo/laranja embaixo
    _pxRect(ctx, 88, 37, 8, 2, "#fde047");
    _pxRect(ctx, 85, 27, 14, 10, "#1e293b"); // Corpo do caldeirão de ferro
    _pxRect(ctx, 84, 26, 16, 2, "#334155"); // Borda do caldeirão
    _pxRect(ctx, 86, 26, 12, 3, "#22c55e"); // Poção verde brilhante no topo!
    const bubY = 23 - (Math.floor(t * 5) % 4);
    _pxRect(ctx, 88, bubY, 2, 2, "#4ade80"); // Bolhas mágicas verdes subindo
    _pxRect(ctx, 93, bubY - 1, 2, 2, "#86efac");
    // Abóbora Jack-o'-Lantern ao lado do caldeirão
    _drawJackOLantern(ctx, 86, 44, t);
  } else if (theme === "easter") {
    _pxRect(ctx, 86, 38, 12, 9, "#b45309");
    _pxRect(ctx, 88, 35, 3, 4, "#f472b6");
    _pxRect(ctx, 92, 35, 3, 4, "#fde047");
  } else {
    _pxRect(ctx, 87, 32, 10, 16, "#1e293b");
    _pxRect(ctx, 89, 35, 6, 10, "#22d3ee");
  }

  // Jukebox / Vitrola à direita da Sala (x: 143..155, y: 32..48)
  _pxRect(ctx, 143, 32, 12, 16, isHw ? "#4c1d95" : "#b45309");
  _pxRect(ctx, 145, 34, 8, 6, isHw ? "#22c55e" : "#fde047");
  _pxRect(ctx, 145, 42, 8, 4, "#1e1b4b");

  _drawPottedPlant(ctx, 85, 90, 0, isHw);
  _drawPottedPlant(ctx, 145, 90, 1, isHw);

  // ==========================================================================
  // 5. CÔMODO 3: COZINHA (Top-Right: x 162..236, y 4..104)
  // ==========================================================================
  // Geladeira Duplex (x: 165..181, y: 19..38)
  _pxRect(ctx, 165, 19, 16, 19, "#334155");
  _pxRect(ctx, 166, 20, 14, 17, isHw ? "#cbd5e1" : "#f8fafc");
  _pxRect(ctx, 166, 27, 14, 1, "#64748b"); // Divisória freezer
  _pxRect(ctx, 177, 22, 2, 4, "#475569"); // Puxador superior
  _pxRect(ctx, 177, 29, 2, 6, "#475569"); // Puxador inferior

  // Bancada + Pia + Cafeteira Expresso (x: 183..214, y: 21..36)
  _pxRect(ctx, 183, 21, 31, 15, "#451a03");
  _pxRect(ctx, 184, 22, 29, 13, "#d97706");
  _pxRect(ctx, 186, 24, 8, 8, "#cbd5e1"); // Cuba da pia
  _pxRect(ctx, 187, 25, 6, 6, "#38bdf8");
  // Cafeteira Expresso
  _pxRect(ctx, 198, 23, 10, 10, "#dc2626");
  _pxRect(ctx, 200, 26, 6, 6, "#0f172a");
  const steamOff = Math.floor(t * 5) % 4;
  _pxRect(ctx, 202, 20 - steamOff, 2, 2, "rgba(255,255,255,0.85)");

  // Fogão 4 Bocas + Panela (x: 216..233, y: 21..36)
  _pxRect(ctx, 216, 21, 17, 15, "#475569");
  _pxRect(ctx, 217, 22, 15, 13, "#e2e8f0");
  _pxRect(ctx, 219, 24, 4, 4, "#0f172a");
  _pxRect(ctx, 226, 24, 4, 4, "#0f172a");
  _pxRect(ctx, 219, 30, 4, 4, "#0f172a");
  _pxRect(ctx, 226, 30, 4, 4, "#0f172a");
  _pxRect(ctx, 218, 23, 6, 6, isHw ? "#22c55e" : "#ef4444"); // Panela / Poção

  // Mesa de Jantar da Cozinha sobre tapete (x: 178..222, y: 58..88)
  _drawCarpet(ctx, 178, 58, 44, 28, rugMain, rugBorder);
  _pxRect(ctx, 181, 66, 6, 11, "#15803d"); // Cadeira esquerda
  _pxRect(ctx, 213, 66, 6, 11, "#15803d"); // Cadeira direita
  _pxRect(ctx, 187, 62, 26, 18, "#451a03"); // Moldura da Mesa
  _pxRect(ctx, 188, 63, 24, 16, "#d97706");
  // Prato + Pizza/Lanche + Caneca em cima da mesa
  _pxRect(ctx, 193, 67, 7, 7, "#f8fafc");
  _pxRect(ctx, 195, 69, 3, 3, "#f59e0b");
  _pxRect(ctx, 204, 68, 4, 5, "#ef4444");
  if (isHw) _drawJackOLantern(ctx, 195, 65, t);

  _drawPottedPlant(ctx, 224, 90, 0, isHw);

  // ==========================================================================
  // 6. CÔMODO 4: QUARTO (Bottom-Left: x 4..136, y 124..196)
  // ==========================================================================
  // Criado-mudo com Abajur Quente (x: 9..21, y: 140..152)
  _pxRect(ctx, 9, 141, 12, 12, "#451a03");
  _pxRect(ctx, 11, 143, 8, 8, "#fde047");
  _pxRect(ctx, 13, 145, 4, 4, "#fef08a");

  // Cama de Casal Aconchegante com Cabeceira, 2 Travesseiros e Edredom (x: 24..62, y: 138..184)
  _drawCarpet(ctx, 20, 142, 46, 46, isHw ? "#3b0764" : "#312e81", rugBorder);
  _pxRect(ctx, 24, 138, 38, 44, "#451a03"); // Estrutura de madeira da cama
  _pxRect(ctx, 25, 139, 36, 4, "#78350f"); // Cabeceira superior
  _pxRect(ctx, 26, 143, 34, 11, "#f8fafc"); // Lençol branco
  // 2 Travesseiros fofinhos com contorno
  _pxRect(ctx, 28, 144, 13, 7, "#cbd5e1");
  _pxRect(ctx, 29, 145, 11, 5, "#ffffff");
  _pxRect(ctx, 45, 144, 13, 7, "#cbd5e1");
  _pxRect(ctx, 46, 145, 11, 5, "#ffffff");
  // Edredom colorido com dobra dourada/laranja
  const quiltCol =
    theme === "christmas"
      ? "#dc2626"
      : isHw
      ? "#7e22ce"
      : theme === "easter"
      ? "#ec4899"
      : "#0284c7";
  _pxRect(ctx, 26, 153, 34, 27, quiltCol);
  _pxRect(ctx, 26, 153, 34, 4, isHw ? "#f97316" : "#fbbf24");

  // Guarda-Roupa & Espelho (x: 76..100, y: 136..152)
  _pxRect(ctx, 76, 136, 22, 16, "#451a03");
  _pxRect(ctx, 77, 138, 9, 12, "#78350f");
  _pxRect(ctx, 87, 138, 9, 12, "#38bdf8");
  _pxRect(ctx, 89, 140, 2, 8, "#e0f2fe");

  // CRIADO-MUDO E ABAJUR AO LADO DO ARMÁRIO (x: 90..98, y: 148..160)
  _pxRect(ctx, 90, 148, 9, 12, "#451a03");
  _pxRect(ctx, 91, 149, 7, 10, "#b45309");
  _pxRect(ctx, 93, 144, 3, 5, "#fde047");
  _pxRect(ctx, 92, 143, 5, 2, "#fef08a");

  // AR-CONDICIONADO SPLIT & TERMOSTATO DIGITAL NA PAREDE DO QUARTO (x: 102..126, y: 122..134)
  _pxRect(ctx, 102, 122, 22, 9, "#334155"); // Sombra/borda
  _pxRect(ctx, 103, 123, 20, 7, "#f8fafc"); // Painel frontal branco
  _pxRect(ctx, 105, 128, 16, 1, "#94a3b8"); // Aleta de ventilação inferior
  _pxRect(ctx, 118, 124, 4, 3, "#0f172a"); // Visorzinho digital
  _pxRect(ctx, 119, 125, 2, 1, "#22d3ee"); // Luz do display 22°C
  const acBreeze = Math.floor(t * 4) % 3;
  _pxRect(ctx, 107 + acBreeze * 3, 130, 2, 2, "rgba(56, 189, 248, 0.7)");

  // Termostato Digital de Parede ao lado (x: 126..134, y: 123..132)
  _pxRect(ctx, 126, 123, 8, 9, "#1e293b"); // Moldura do termostato
  _pxRect(ctx, 127, 124, 6, 7, "#0f172a"); // Visor de vidro
  _pxRect(ctx, 128, 125, 4, 2, "#38bdf8"); // Dígitos de temperatura (22°)
  _pxRect(ctx, 128, 128, 2, 2, "#22c55e"); // LED Power verde

  // ========================================================================
  // GOOGLE HOME SPEAKER NO QUARTO (Substitui o carregador de bateria!)
  // Formato cônico icônico, base acústica cinza e os 4 LEDs coloridos do Google!
  // ========================================================================
  // Mesa de suporte em madeira nobre
  _pxRect(ctx, 106, 148, 22, 16, "#451a03");
  _pxRect(ctx, 107, 149, 20, 14, "#78350f");
  _pxRect(ctx, 109, 151, 16, 10, "#b45309");

  // Base de tecido acústico cinza escuro do Google Home
  _pxRect(ctx, 111, 148, 12, 7, "#334155");
  _pxRect(ctx, 112, 149, 10, 5, "#1e293b");

  // Corpo cilíndrico superior branco fosco com topo chanfrado do Google
  _pxRect(ctx, 111, 140, 12, 8, "#f8fafc");
  _pxRect(ctx, 112, 138, 10, 3, "#ffffff");

  // Os 4 LEDs característicos do Google brilhando no topo (Azul, Vermelho, Amarelo, Verde)
  const ghGlow = Math.floor(t * 4) % 4;
  _pxRect(ctx, 113, 139, 2, 2, ghGlow === 0 ? "#60a5fa" : "#3b82f6"); // Azul Google
  _pxRect(ctx, 115, 139, 2, 2, ghGlow === 1 ? "#f87171" : "#ef4444"); // Vermelho Google
  _pxRect(ctx, 117, 139, 2, 2, ghGlow === 2 ? "#fde047" : "#fbbc05"); // Amarelo Google
  _pxRect(ctx, 119, 139, 2, 2, ghGlow === 3 ? "#4ade80" : "#22c55e"); // Verde Google

  // Notinhas musicais e ondas sonoras animadas flutuando se houver reprodução ativa
  const ghHasMusic = (window.APP_STATE && window.APP_STATE.islandStack && window.APP_STATE.islandStack.some(s => s.type === "home_music" && s.state === "playing"));
  if (ghHasMusic) {
    const ghNoteY = 132 - (Math.floor(t * 4) % 5);
    _pxRect(ctx, 116, ghNoteY, 3, 3, "#a855f7");
    _pxRect(ctx, 121, ghNoteY + 2, 2, 2, "#38bdf8");
  }

  if (isHw) {
    _drawJackOLantern(ctx, 66, 178, t);
  }
  _drawPottedPlant(ctx, 118, 180, 0, isHw);

  // ==========================================================================
  // 7. CÔMODO 5: BANHEIRO (Bottom-Right: x 140..236, y 124..196)
  // ==========================================================================
  // Vaso Sanitário High-Tech (x: 146..162, y: 138..158)
  _pxRect(ctx, 147, 137, 14, 7, "#94a3b8");
  _pxRect(ctx, 148, 138, 12, 5, "#f8fafc"); // Caixa acoplada
  _pxRect(ctx, 148, 144, 12, 13, "#cbd5e1");
  _pxRect(ctx, 149, 145, 10, 11, "#ffffff"); // Assento oval
  _pxRect(ctx, 151, 147, 6, 7, isHw ? "#4ade80" : "#bae6fd");

  // Pia com Espelho na parede (x: 174..194, y: 126..150)
  _pxRect(ctx, 176, 125, 16, 10, "#0284c7");
  _pxRect(ctx, 177, 126, 14, 8, "#bae6fd");
  _pxRect(ctx, 174, 137, 20, 11, "#f8fafc");
  _pxRect(ctx, 177, 139, 14, 7, "#38bdf8");

  // Banheira de Espuma com Patinho de Borracha (x: 204..232, y: 144..186)
  _pxRect(ctx, 203, 143, 30, 42, "#64748b");
  _pxRect(ctx, 204, 144, 28, 40, "#f8fafc");
  _pxRect(ctx, 207, 147, 22, 34, isHw ? "#a855f7" : "#38bdf8");
  for (let by = 149; by < 176; by += 7) {
    _pxRect(ctx, 209, by, 7, 5, "#ffffff");
    _pxRect(ctx, 219, by + 2, 8, 5, "#ffffff");
  }
  const duckY = 160 + Math.floor(Math.sin(t * 2.5) * 2);
  _pxRect(ctx, 215, duckY, 5, 4, "#facc15");
  _pxRect(ctx, 219, duckY + 1, 2, 2, "#f97316");

  _drawCarpet(ctx, 168, 166, 26, 16, isHw ? "#4c1d95" : "#0284c7", isHw ? "#f97316" : "#e0f2fe");

  // Extras de Halloween pelo Corredor (Abóboras, Fantasminha Flutuante e Morcegos!)
  if (isHw) {
    _drawJackOLantern(ctx, 8, 108, t);
    _drawJackOLantern(ctx, 222, 108, t);
    // Fantasminha camarada flutuando pelo corredor/sala!
    const gx = Math.round(116 + Math.sin(t * 1.1) * 55);
    const gy = Math.round(104 + Math.cos(t * 2.2) * 6);
    _pxRect(ctx, gx + 1, gy, 7, 8, "rgba(248, 250, 252, 0.78)");
    _pxRect(ctx, gx, gy + 2, 9, 6, "rgba(224, 242, 254, 0.72)");
    _pxRect(ctx, gx + 2, gy + 3, 2, 2, "#090d16");
    _pxRect(ctx, gx + 6, gy + 3, 2, 2, "#090d16");
  }

  // ==========================================================================
  // 8. PETS PIXEL ART: GATINHO (BitCat) & CACHORRINHO (BitDog)
  //    Andando pelas portas e corredores sem atravessar paredes!
  // ==========================================================================
  drawPixelBitCat(ctx, Math.round(_phCatPos.x) - 4, Math.round(_phCatPos.y) - 4, _phCatPos, t);
  drawPixelBitDog(ctx, Math.round(_phDogPos.x) - 5, Math.round(_phDogPos.y) - 5, _phDogPos, t);

  // ==========================================================================
  // 9. ROBÔ LUQUINHAS TOP-DOWN (Vira de Costas ao andar p/ cima ou sentado no PC!)
  // ==========================================================================
  const bx = Math.round(_phBotPos.x) - 8;
  const by = Math.round(_phBotPos.y) - 12;
  const activePose = _phBotPos.walking ? "walking" : st.pose || "standing";

  // Determina se o Luquinhas deve ficar DE COSTAS (olhando para cima):
  // - Sempre que estiver andando para cima (dir === "up")
  // - Ou quando estiver parado interagindo com móveis posicionados acima dele (PC, TV, Sofá, Cafeteira, Geladeira, Fogão, Estante, Rack IA, Pia)
  const upFacingObjects = [
    "pc_desk",
    "ai_rack",
    "bookshelf",
    "sofa",
    "console_tv",
    "theme_decor",
    "jukebox",
    "coffee_maker",
    "fridge",
    "stove",
    "wardrobe",
    "charge_dock",
    "sink_mirror",
    "google_home",
    "ac_thermostat",
  ];
  const isFacingUp = _phBotPos.walking
    ? _phBotPos.dir === "up"
    : upFacingObjects.includes(st.current_object || "pc_desk");

  drawPixelLuquinhasTopDown(
    ctx,
    bx,
    by,
    activePose,
    theme,
    t,
    isFacingUp,
    !_phBotPos.walking && st.current_object === "pc_desk"
  );

  // ==========================================================================
  // 10. EFEITO DE LUZ APAGADA (Modo Noturno quando Sensor LDR < 15%)
  // ==========================================================================
  const robotLive = (window.APP_STATE && window.APP_STATE.robot) || {};
  const lightPct = Number(robotLive.light_percent ?? 50);
  if (lightPct > 0 && lightPct < 15) {
    _pxRect(ctx, 0, 0, 240, 200, "rgba(6, 11, 28, 0.58)");
    _pxRect(ctx, 6, 138, 22, 20, "rgba(253, 224, 71, 0.18)");
    _pxRect(ctx, 30, 35, 20, 16, "rgba(56, 189, 248, 0.16)");
    _pxRect(ctx, 106, 18, 28, 16, "rgba(56, 189, 248, 0.16)");
  }

  ctx.restore();
}

function drawPixelBitCat(ctx, x, y, cat, t) {
  const step = cat.walking ? Math.round(Math.sin(t * 18) * 1) : 0;
  // Sombra
  _pxRect(ctx, x, y + 7, 9, 2, "rgba(0,0,0,0.32)");
  // Patinhas
  _pxRect(ctx, x + 1, y + 6 + step, 2, 2, "#ea580c");
  _pxRect(ctx, x + 6, y + 6 - step, 2, 2, "#ea580c");
  // Corpinho laranja/dourado
  _pxRect(ctx, x + 1, y + 2, 7, 4, "#f97316");
  // Cabecinha e orelhas pontudas de gato
  const headX = cat.dir === "left" ? x : cat.dir === "right" ? x + 2 : x + 1;
  _pxRect(ctx, headX, y, 6, 4, "#fb923c");
  _pxRect(ctx, headX, y - 2, 2, 2, "#ea580c");
  _pxRect(ctx, headX + 4, y - 2, 2, 2, "#ea580c");
  if (cat.dir !== "up") {
    // Olhinhos verdes brilhantes
    _pxRect(ctx, headX + 1, y + 1, 1, 1, "#22c55e");
    _pxRect(ctx, headX + 4, y + 1, 1, 1, "#22c55e");
  }
  // Rabinho em pé abanando
  const tailUp = Math.floor(t * 4) % 2;
  const tailX = cat.dir === "left" ? x + 8 : x - 1;
  _pxRect(ctx, tailX, y + 1 + tailUp, 2, 3, "#ea580c");
}

function drawPixelBitDog(ctx, x, y, dog, t) {
  const step = dog.walking ? Math.round(Math.sin(t * 20) * 1.5) : 0;
  // Sombra
  _pxRect(ctx, x, y + 8, 11, 2, "rgba(0,0,0,0.35)");
  // Patinhas caramelo
  _pxRect(ctx, x + 2, y + 7 + step, 2, 2, "#b45309");
  _pxRect(ctx, x + 7, y + 7 - step, 2, 2, "#b45309");
  // Corpinho caramelo com manchinha marrom nas costas
  _pxRect(ctx, x + 2, y + 3, 7, 5, "#d97706");
  _pxRect(ctx, x + 4, y + 3, 3, 3, "#92400e");
  // Coleira azul brilhante
  _pxRect(ctx, x + 2, y + 3, 7, 1, "#0284c7");

  // Cabeça do cachorrinho com orelhinhas caídas marrom-escuras!
  const hx = dog.dir === "left" ? x : dog.dir === "right" ? x + 3 : x + 1;
  _pxRect(ctx, hx + 1, y - 1, 6, 5, "#f59e0b");
  // Orelhinhas caídas nas laterais (bem características de cachorrinho!)
  _pxRect(ctx, hx, y, 2, 4, "#78350f");
  _pxRect(ctx, hx + 6, y, 2, 4, "#78350f");

  if (dog.dir !== "up") {
    // Olhinhos pretos + Focinho preto + Linguinha rosa!
    _pxRect(ctx, hx + 2, y + 1, 1, 1, "#0f172a");
    _pxRect(ctx, hx + 5, y + 1, 1, 1, "#0f172a");
    _pxRect(ctx, hx + 3, y + 2, 2, 2, "#0f172a"); // Focinho
    if (Math.floor(t * 3) % 2 === 0) {
      _pxRect(ctx, hx + 4, y + 4, 1, 1, "#f43f5e"); // Linguinha
    }
  }
  // Rabinho abanando rápido de felicidade!
  const wag = Math.floor(t * 10) % 2;
  const tx = dog.dir === "left" ? x + 9 : x;
  _pxRect(ctx, tx, y + 2 + wag, 2, 2, "#b45309");
}

function drawPixelLuquinhasTopDown(ctx, x, y, pose, theme, t, isFacingUp = false, isSittingAtPc = false) {
  // Se estiver dormindo na cama, desenha ele deitadinho sob o cobertor!
  if (pose === "sleeping") {
    _pxRect(ctx, x + 1, y + 2, 15, 11, "#38bdf8");
    _pxRect(ctx, x + 3, y + 4, 11, 7, "#090d16");
    _pxRect(ctx, x + 4, y + 7, 3, 1, "#22d3ee");
    _pxRect(ctx, x + 10, y + 7, 3, 1, "#22d3ee");
    const zy = y - 4 - (Math.floor(t * 4) % 7);
    _pxRect(ctx, x + 15, zy, 4, 1, "#fde047");
    _pxRect(ctx, x + 16, zy + 1, 2, 1, "#fde047");
    _pxRect(ctx, x + 15, zy + 2, 4, 1, "#fde047");
    return;
  }

  // Sombra arredondada no piso
  _pxRect(ctx, x + 2, y + 19, 13, 3, "rgba(0,0,0,0.38)");

  // Perninhas animadas quando está andando
  const isWalking = pose === "walking";
  const step = isWalking ? Math.round(Math.sin(t * 16) * 2.5) : 0;
  _pxRect(ctx, x + 4, y + 16 + step, 3, 4, "#1e293b");
  _pxRect(ctx, x + 10, y + 16 - step, 3, 4, "#1e293b");

  if (isFacingUp) {
    // ========================================================================
    // ROBÔ DE COSTAS (Olhando para Cima: andando p/ cima ou sentado no PC/TV!)
    // ========================================================================
    // Bracinhos esticados para frente (digitando no teclado se estiver no PC!)
    const typeAnim = isSittingAtPc ? Math.round(Math.sin(t * 18) * 1.5) : step;
    _pxRect(ctx, x + 1, y + 8 + typeAnim, 2, 6, "#38bdf8");
    _pxRect(ctx, x + 14, y + 8 - typeAnim, 2, 6, "#38bdf8");

    // Costas do Tronco Metálico com Mochila de Bateria Traseira
    _pxRect(ctx, x + 3, y + 10, 11, 7, "#0369a1");
    _pxRect(ctx, x + 5, y + 11, 7, 5, "#1e293b"); // Pack traseiro
    _pxRect(ctx, x + 8, y + 12, 1, 3, "#22c55e"); // Indicador de carga traseiro

    // Parte de Trás da Cabeça (Carcaça Metálica Azul com Grades de Ventilação!)
    _pxRect(ctx, x + 1, y, 15, 11, "#38bdf8");
    _pxRect(ctx, x + 2, y + 1, 13, 9, "#0284c7"); // Placa traseira do monitor
    _pxRect(ctx, x + 4, y + 3, 9, 5, "#0369a1");
    // Grades horizontais de ventilação na nuca do robô
    _pxRect(ctx, x + 5, y + 4, 5, 1, "#0f172a");
    _pxRect(ctx, x + 5, y + 6, 5, 1, "#0f172a");
    // LED traseiro de atividade piscando
    _pxRect(ctx, x + 11, y + 4, 2, 2, Math.floor(t * 4) % 2 === 0 ? "#22c55e" : "#fde047");

    // Se estiver sentado na cadeira do PC, desenha o encosto verde da cadeira atrás das costas dele!
    if (isSittingAtPc) {
      _pxRect(ctx, x + 2, y + 15, 13, 4, "#15803d");
      _pxRect(ctx, x + 3, y + 16, 11, 2, "#22c55e");
    }
  } else {
    // ========================================================================
    // ROBÔ DE FRENTE (Olhando para Baixo / Esquerda / Direita)
    // ========================================================================
    // Corpo metálico frontal com coração LED
    _pxRect(ctx, x + 3, y + 10, 11, 7, "#0284c7");
    _pxRect(ctx, x + 5, y + 11, 7, 4, "#bae6fd");
    _pxRect(ctx, x + 8, y + 12, 2, 2, "#f43f5e");

    // Bracinhos
    const wave = pose === "dancing" || pose === "happy" ? Math.round(Math.sin(t * 10) * 2) : 0;
    _pxRect(ctx, x + 1, y + 10 + wave, 2, 5, "#38bdf8");
    _pxRect(ctx, x + 14, y + 10 - wave, 2, 5, "#38bdf8");

    // Cabeça Frontal (Visor LCD grande com Olhinhos Expressivos)
    _pxRect(ctx, x + 1, y, 15, 11, "#38bdf8");
    _pxRect(ctx, x + 2, y + 1, 13, 9, "#090d16");

    const blink = Math.floor(t * 2.5) % 8 === 0;
    const dirOffX = _phBotPos.dir === "left" ? -1 : _phBotPos.dir === "right" ? 1 : 0;
    if (blink) {
      _pxRect(ctx, x + 4 + dirOffX, y + 5, 3, 1, "#22d3ee");
      _pxRect(ctx, x + 10 + dirOffX, y + 5, 3, 1, "#22d3ee");
    } else {
      _pxRect(ctx, x + 4 + dirOffX, y + 4, 3, 3, "#22d3ee");
      _pxRect(ctx, x + 10 + dirOffX, y + 4, 3, 3, "#22d3ee");
      _pxRect(ctx, x + 4 + dirOffX, y + 4, 1, 1, "#ffffff");
      _pxRect(ctx, x + 10 + dirOffX, y + 4, 1, 1, "#ffffff");
    }
  }

  // Chapéu Sazonal na cabeça do Luquinhas
  if (theme === "christmas") {
    _pxRect(ctx, x + 2, y - 2, 13, 2, "#ffffff");
    _pxRect(ctx, x + 4, y - 5, 9, 3, "#ef4444");
    _pxRect(ctx, x + 11, y - 6, 3, 3, "#ffffff");
  } else if (theme === "halloween") {
    // Chapéu pontudo de Bruxo com fivela laranja!
    _pxRect(ctx, x - 1, y - 2, 19, 2, "#1e1b4b");
    _pxRect(ctx, x + 3, y - 4, 11, 2, "#f97316");
    _pxRect(ctx, x + 4, y - 8, 9, 4, "#3b0764");
    _pxRect(ctx, x + 6, y - 11, 5, 3, "#4c1d95");
  } else if (theme === "easter") {
    _pxRect(ctx, x + 3, y - 6, 3, 6, "#ffffff");
    _pxRect(ctx, x + 11, y - 6, 3, 6, "#ffffff");
  } else if (theme === "carnival") {
    _pxRect(ctx, x + 4, y - 4, 9, 3, "#facc15");
    _pxRect(ctx, x + 7, y - 6, 3, 2, "#ec4899");
  } else {
    _pxRect(ctx, x + 8, y - 4, 1, 4, "#94a3b8");
    _pxRect(ctx, x + 7, y - 5, 3, 2, "#22d3ee");
  }

  // Item na mão (caneca de café ou controle gamer)
  if (pose === "coffee") {
    _pxRect(ctx, x + 15, y + 9, 4, 4, "#ef4444");
    _pxRect(ctx, x + 16, y + 6 - (Math.floor(t * 4) % 2), 2, 2, "#ffffff");
  } else if (pose === "gaming") {
    _pxRect(ctx, x + 5, y + 9, 7, 3, "#1e293b");
  }
}


