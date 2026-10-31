// ============================================================================
// Galeria Interativa de Carinhas & Personalidades do Robô (LCD / OLED 60 FPS)
// ============================================================================

let facesDisplayMode = "lcd"; // 'lcd' ou 'oled'
let facesSpeedMultiplier = 1.0;
let facesCurrentFilter = "all"; // 'all', 'sarcastica', 'basica', 'sensivel', 'emocoes'
let facesInitialized = false;
let facesAccTime = 0;
let facesLastStamp = performance.now();

// Definição completa de todas as 27 carinhas e animações do firmware
const FACES_CATALOG = [
  // ================= PERSONALIDADE SARCÁSTICA (7) =================
  {
    id: "sarc_idle",
    category: "sarcastica",
    categoryLabel: "😏 Sarcástica",
    badgeClass: "badge-purple",
    title: "1. Padrão Sarcástica (Idle)",
    subtitle: "Olhar + Piscar",
    desc: "Sobrancelha esq. arqueada, dir. reta com ponta erguida, olhos semicerrados e boca curvada p/ baixo.",
    render: renderSarcasticIdle,
  },
  {
    id: "sarc_roll",
    category: "sarcastica",
    categoryLabel: "😏 Sarcástica",
    badgeClass: "badge-purple",
    title: "2. Revirar os Olhos (Idle 1)",
    subtitle: "Oculta na pálpebra",
    desc: "Pupilas sobem, desaparecem atrás da pálpebra superior (olho vazio no topo) e voltam ao centro.",
    render: renderSarcasticRoll,
  },
  {
    id: "sarc_yawn",
    category: "sarcastica",
    categoryLabel: "😏 Sarcástica",
    badgeClass: "badge-purple",
    title: "3. Tédio / Bocejando (Idle 2)",
    subtitle: "Animação fluida",
    desc: "Boca abre gradualmente em 'O', cabeça sobe, olhos apertam com gotinha no canto e solta sopro '~'.",
    render: renderSarcasticYawn,
  },
  {
    id: "sarc_drop",
    category: "sarcastica",
    categoryLabel: "😏 Sarcástica",
    badgeClass: "badge-purple",
    title: "4. Gota Grande na Cabeça (Idle 3)",
    subtitle: "Suspiro + Gota",
    desc: "Olhos semicerrados com pupilas desconfiadas, suspiro com leve afundar da cabeça, piscadela rápida e gota grande estilo anime escorre no topo.",
    render: renderSarcasticDrop,
  },
  {
    id: "sarc_side_eye",
    category: "sarcastica",
    categoryLabel: "😏 Sarcástica",
    badgeClass: "badge-purple",
    title: "5. Julgamento Silencioso 😒 (Idle 4)",
    subtitle: "Side-Eye + Balanço",
    desc: "Olhar de lado desdenhoso (side-eye), sobrancelha arqueada desaprovando e balanço sarcástico de cabeça.",
    render: renderSarcasticJudging,
  },
  {
    id: "sarc_evil_laugh",
    category: "sarcastica",
    categoryLabel: "😏 Sarcástica",
    badgeClass: "badge-purple",
    title: "6. Risada Maliciosa 😈 (Idle 5)",
    subtitle: "Deboche + Faíscas",
    desc: "Quique ritmado rindo com sorrisinho de canto sarcástico, olhos cerrados zombeteiros e faíscas provocantes.",
    render: renderSarcasticSmirkLaugh,
  },
  {
    id: "sarc_zzz",
    category: "sarcastica",
    categoryLabel: "😏 Sarcástica",
    badgeClass: "badge-purple",
    title: "7. ZZz Sarcástico 🥱 (Idle 6)",
    subtitle: "Desdém + Bolhas 'Z'",
    desc: "Olho fechado com sono e outro entreaberto espionando com preguiça e desinteresse do dono, soltando 'Z's.",
    render: renderSarcasticSnooze,
  },

  // ================= PERSONALIDADE BÁSICA / NORMAL (7) =================
  {
    id: "basic_idle",
    category: "basica",
    categoryLabel: "🤖 Básica",
    badgeClass: "badge-blue",
    title: "8. Padrão Básica (Idle)",
    subtitle: "Piscar Duplo + Olhar",
    desc: "Olhos Cyber Cyan arredondados com pupila, duplo reflexo especular, respiração suave e boca 'w'.",
    render: renderBasicIdle,
  },
  {
    id: "basic_whistle",
    category: "basica",
    categoryLabel: "🤖 Básica",
    badgeClass: "badge-blue",
    title: "9. Assobiando no Ritmo 🎵 (Idle 1)",
    subtitle: "Arcos ^ ^ + Bop Musical",
    desc: "Olhos fecham em arcos felizes curtindo a melodia, sobrancelhas no ritmo, balanço de cabeça e notas flutuando.",
    render: renderBasicWhistle,
  },
  {
    id: "basic_wink",
    category: "basica",
    categoryLabel: "🤖 Básica",
    badgeClass: "badge-blue",
    title: "10. Piscadela Charmosa 😉 (Idle 2)",
    subtitle: "Wink '>' + Estrela ✦",
    desc: "Olho esquerdo pisca em '>' com sobrancelha direita arqueada, sorriso de canto e estrela dourada piscando.",
    render: renderBasicWink,
  },
  {
    id: "basic_laugh",
    category: "basica",
    categoryLabel: "🤖 Básica",
    badgeClass: "badge-blue",
    title: "11. Risadinha ('Hehehe') 😄 (Idle 3)",
    subtitle: "Quique + Boca 'D' c/ Língua",
    desc: "Quique rápido de risada com olhos em arcos dourados, bochechas rosadas e boca aberta mostrando a linguinha.",
    render: renderBasicLaugh,
  },
  {
    id: "basic_curious",
    category: "basica",
    categoryLabel: "🤖 Básica",
    badgeClass: "badge-blue",
    title: "12. Curioso / Lupa 🧐 (Idle 4)",
    subtitle: "Zoom no Olho Direito",
    desc: "Olho esquerdo semicerrado focado enquanto o olho direito dá um zoom gigante de lupa examinando os lados.",
    render: renderBasicCurious,
  },
  {
    id: "basic_shades",
    category: "basica",
    categoryLabel: "🤖 Básica",
    badgeClass: "badge-blue",
    title: "13. Descolado (Óculos) 😎 (Idle 5)",
    subtitle: "Moldura Dourada + Reflexo",
    desc: "Óculos escuros Wayfarer com armação dourada descem do topo, fazem aceno de cabeça e brilham nas lentes.",
    render: renderBasicCoolShades,
  },
  {
    id: "basic_eureka",
    category: "basica",
    categoryLabel: "🤖 Básica",
    badgeClass: "badge-blue",
    title: "14. Ideia ('Eureka!') 💡 (Idle 6)",
    subtitle: "Pensativo ... → Lâmpada",
    desc: "Olha para cima pensativo com '...' e de repente dá um pulinho acendendo uma lâmpada dourada no topo!",
    render: renderBasicEureka,
  },

  // ================= PERSONALIDADE SENSÍVEL / CARENTE (7) =================
  {
    id: "sens_idle",
    category: "sensivel",
    categoryLabel: "💖 Sensível",
    badgeClass: "badge-pink",
    title: "15. Padrão Sensível (Idle)",
    subtitle: "Olhos Grandes + Blush",
    desc: "Olhos maiores e super arredondados em ciano celeste, bochechas rosadas fofas permanentes e boca 'w'.",
    render: renderSensitiveIdle,
  },
  {
    id: "sens_puppy",
    category: "sensivel",
    categoryLabel: "💖 Sensível",
    badgeClass: "badge-pink",
    title: "16. Olhinhos Pidão 🥺 (Idle 1)",
    subtitle: "Gato de Botas",
    desc: "Pupilas dilatadas gigantes com 3 brilhos trêmulos, sobrancelhas pidonas arqueadas (/ \\) e boquinha encolhida.",
    render: renderSensitivePuppyEyes,
  },
  {
    id: "sens_shy",
    category: "sensivel",
    categoryLabel: "💖 Sensível",
    badgeClass: "badge-pink",
    title: "17. Tímido / Corado 😳 (Idle 2)",
    subtitle: "Olhos > < + Rubor ///",
    desc: "Olhos apertados (> <), bochechas pulsantes com tracinhos de vergonha (///), boca ondulada e balanço tímido.",
    render: renderSensitiveShyBlush,
  },
  {
    id: "sens_wink_kiss",
    category: "sensivel",
    categoryLabel: "💖 Sensível",
    badgeClass: "badge-pink",
    title: "18. Piscadela + Beijo 😘 (Idle 3)",
    subtitle: "Biquinho '3' + Coração",
    desc: "Pisca um olho só em arco (^), faz biquinho '3' e sopra um coração grande que cresce e voa em onda.",
    render: renderSensitiveWinkKiss,
  },
  {
    id: "sens_teary",
    category: "sensivel",
    categoryLabel: "💖 Sensível",
    badgeClass: "badge-pink",
    title: "19. Carente / Dengoso 🥹 (Idle 4)",
    subtitle: "Olhos Marejados",
    desc: "Água brilhando e balançando na base dos olhos, sobrancelhas caídas, biquinho trêmulo e duas fungadinhas.",
    render: renderSensitiveClingyTeary,
  },
  {
    id: "sens_inlove",
    category: "sensivel",
    categoryLabel: "💖 Sensível",
    badgeClass: "badge-pink",
    title: "20. Apaixonado 😍 (Idle 5)",
    subtitle: "Corações Lub-Dub",
    desc: "Olhos de coração pulsantes (Lub-Dub) balançando suavemente nas nuvens com sorriso aberto e corações subindo.",
    render: renderSensitiveHeartEyes,
  },
  {
    id: "sens_starry",
    category: "sensivel",
    categoryLabel: "💖 Sensível",
    badgeClass: "badge-pink",
    title: "21. Maravilhado ✨ (Idle 6)",
    subtitle: "Olhos Estrelados ✦",
    desc: "Estrelas douradas de 4 pontas (✦) pulsando dentro dos olhos, pulinho alegre, faisquinhas e sorriso radiante.",
    render: renderSensitiveStarryEyes,
  },

  // ================= EMOÇÕES, SENSORES E AÇÕES GERAIS (13) =================
  {
    id: "emo_eating",
    category: "emocoes",
    categoryLabel: "🍕 Ação / RFID",
    badgeClass: "badge-amber",
    title: "22. Comendo (Cartão Comida) 😋",
    subtitle: "Nham Nham + Lambida",
    desc: "Abre um bocão faminto, mastiga com as bochechas inflando de lado, solta farelinhos e passa a linguinha rosa no final!",
    render: renderEmotionEating,
  },
  {
    id: "emo_playing",
    category: "emocoes",
    categoryLabel: "🎮 Ação / Touch",
    badgeClass: "badge-amber",
    title: "23. Brincando / Carinho 🎉",
    subtitle: "Dancinha + Olhos > <",
    desc: "Dança comemorativa pulando de um lado para o outro, alternando olhos alegres com > <, boca aberta e chuva de estrelas/corações.",
    render: renderEmotionPlaying,
  },
  {
    id: "emo_healing",
    category: "emocoes",
    categoryLabel: "💊 Ação / RFID",
    badgeClass: "badge-green",
    title: "24. Curando (Cartão Remédio) 💊💚",
    subtitle: "Gulp! → Cura Esmeralda",
    desc: "Engole a pílula apertando os olhos (> <) e depois revitaliza em verde-esmeralda com estrelas de cura e cruzes médicas.",
    render: renderEmotionHealing,
  },
  {
    id: "emo_angry",
    category: "emocoes",
    categoryLabel: "🔥 Emoção",
    badgeClass: "badge-red",
    title: "25. Zangado / Bravo",
    subtitle: "Respiração Ofegante",
    desc: "Olhos vermelhos flamejantes, pálpebras e sobrancelhas grossas inclinadas (\\ /), respiração rápida e piscar.",
    render: renderEmotionAngry,
  },
  {
    id: "emo_crying",
    category: "emocoes",
    categoryLabel: "💧 Emoção",
    badgeClass: "badge-blue",
    title: "26. Triste / Chorando",
    subtitle: "Lágrimas Caindo",
    desc: "Olhos azuis oceânicos caídos com corte reto, sobrancelhas tristes (/ \\), boca caída e lágrimas jorrando.",
    render: renderEmotionCrying,
  },
  {
    id: "emo_surprised",
    category: "emocoes",
    categoryLabel: "⚡ Emoção",
    badgeClass: "badge-amber",
    title: "27. Surpreso / Susto",
    subtitle: "Olhos Dilatados",
    desc: "Olhos estreitos e super altos em amarelo choque com pupila contraída e boca aberta em 'O'.",
    render: renderEmotionSurprised,
  },
  {
    id: "emo_dizzy",
    category: "emocoes",
    categoryLabel: "💫 Sensor Choque",
    badgeClass: "badge-amber",
    title: "28. Tonto / Chacoalhado",
    subtitle: "Estrelas 3D + Cruzes",
    desc: "Olhos com cruzes giratórias, 3 estrelas douradas orbitando a cabeça em elipse 3D e boca em zigue-zague.",
    render: renderEmotionDizzy,
  },
  {
    id: "emo_cold",
    category: "emocoes",
    categoryLabel: "❄️ Sensor Temp",
    badgeClass: "badge-blue",
    title: "29. Com Frio (Temp Baixa)",
    subtitle: "Batendo os Dentes",
    desc: "Olhos encolhidos em azul gélido tremendo sem parar e boca batendo os dentes em zigue-zague ciano.",
    render: renderEmotionCold,
  },
  {
    id: "emo_hot",
    category: "emocoes",
    categoryLabel: "🥵 Sensor Temp",
    badgeClass: "badge-red",
    title: "30. Com Calor / Constrangido",
    subtitle: "Rubor + Suor",
    desc: "Olhos coral ruborizados, bochechas vermelhas quentes e gotas de suor azul-celeste escorrendo.",
    render: renderEmotionHot,
  },
  {
    id: "emo_sleeping",
    category: "emocoes",
    categoryLabel: "🌙 Sensor Luz",
    badgeClass: "badge-purple",
    title: "31. Dormindo (Ambiente Escuro)",
    subtitle: "Sono + Partículas 'Z'",
    desc: "Pálpebras fechadas em arcos serenos lavanda, respiração lenta profunda e letras 'Z' subindo.",
    render: renderEmotionSleeping,
  },
  {
    id: "emo_listening_hud",
    category: "emocoes",
    categoryLabel: "🎙️ Voz & HUD",
    badgeClass: "badge-green",
    title: "32. Ouvindo + Balão HUD",
    subtitle: "Ondas + Fome/Jogo/Saúde",
    desc: "Orelhas de ondas ciano ativas nas laterais e balão HUD no topo (Ossinho, Controle de Videogame e Remédio).",
    render: renderEmotionListeningHud,
  },
  {
    id: "emo_alarm",
    category: "emocoes",
    categoryLabel: "⏰ Despertador",
    badgeClass: "badge-red",
    title: "33. Alarme Despertador Tocando",
    subtitle: "Vibração + Sinos",
    desc: "Relógio despertador vermelho vibrando intensamente com sinos dourados, ondas sonoras e martelo batendo.",
    render: renderEmotionAlarmClock,
  },
  {
    id: "egg_hatch",
    category: "emocoes",
    categoryLabel: "🥚 Incubação LCD",
    badgeClass: "badge-purple",
    title: "34. Ovo Cósmico Chocando 🥚⚡",
    subtitle: "Casca Viva + Rachaduras",
    desc: "Ovo degradê azul/dourado com pulso de respiração vital, aura luminosa, rachaduras elétricas progressivas e HUD digital.",
    render: renderCosmicEgg,
  },
];

const facesCanvasMap = {};

function initFacesPreviewGallery() {
  const grid = document.getElementById("faces-preview-grid");
  if (!grid) return;

  if (!facesInitialized) {
    facesInitialized = true;
    renderFacesCards();
    facesLastStamp = performance.now();
    requestAnimationFrame(animateAllFacesLoop);
  }
}

function renderFacesCards() {
  const grid = document.getElementById("faces-preview-grid");
  if (!grid) return;
  grid.innerHTML = "";

  const filtered = FACES_CATALOG.filter(
    (item) => facesCurrentFilter === "all" || item.category === facesCurrentFilter
  );

  filtered.forEach((item) => {
    const card = document.createElement("div");
    card.className = "face-preview-card";
    card.innerHTML = `
      <div class="face-card-top">
        <span class="face-card-title">${item.title}</span>
        <span class="badge ${item.badgeClass}">${item.categoryLabel}</span>
      </div>
      <div class="face-canvas-wrap">
        <canvas id="canvas-${item.id}" width="256" height="128" class="face-canvas"></canvas>
      </div>
      <div class="face-card-meta">
        <span class="face-card-sub">${item.subtitle}</span>
      </div>
      <p class="face-card-desc">${item.desc}</p>
    `;
    grid.appendChild(card);

    const canvas = card.querySelector("canvas");
    if (canvas) {
      facesCanvasMap[item.id] = canvas.getContext("2d");
    }
  });
}

function setFacesCategoryFilter(category) {
  facesCurrentFilter = category;
  document.querySelectorAll(".faces-filter-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.getAttribute("data-filter") === category);
  });
  renderFacesCards();
}

function setFacesDisplayMode(mode) {
  facesDisplayMode = mode;
  const btnLcd = document.getElementById("btn-faces-lcd");
  const btnOled = document.getElementById("btn-faces-oled");
  if (btnLcd && btnOled) {
    btnLcd.classList.toggle("active", mode === "lcd");
    btnOled.classList.toggle("active", mode === "oled");
  }
}

function toggleFacesSlowMo() {
  facesSpeedMultiplier = facesSpeedMultiplier === 1.0 ? 0.35 : 1.0;
  const btn = document.getElementById("btn-faces-speed");
  if (btn) {
    btn.textContent =
      facesSpeedMultiplier === 1.0 ? "⚡ Velocidade: 1.0x" : "🐢 Câmera Lenta: 0.35x";
    btn.classList.toggle("active", facesSpeedMultiplier !== 1.0);
  }
}

// ============================================================================
// PRIMITIVAS DE DESENHO (ESPELHANDO FIELMENTE O LCD_DISPLAY.CC)
// ============================================================================

function isOled() {
  return facesDisplayMode === "oled";
}

function cHex(lcdColor, oledColor = "#FFFFFF") {
  return isOled() ? oledColor : lcdColor;
}

function fillRoundRect(ctx, x, y, w, h, r, color) {
  if (h < 1 || w < 1) return;
  const rad = typeof r === "number" ? Math.min(r, w / 2, h / 2) : r;
  ctx.fillStyle = color;
  ctx.beginPath();
  ctx.roundRect(x, y, w, h, rad);
  ctx.fill();
}

function strokeRoundRect(ctx, x, y, w, h, r, color, lineWidth) {
  if (h < 1 || w < 1) return;
  const rad = typeof r === "number" ? Math.min(r, w / 2, h / 2) : r;
  ctx.strokeStyle = color;
  ctx.lineWidth = lineWidth;
  ctx.beginPath();
  ctx.roundRect(x, y, w, h, rad);
  ctx.stroke();
}

function drawStandardEye(
  ctx,
  cx,
  cy,
  w,
  h,
  r,
  primaryColor,
  auraColor,
  withHighlights = true,
  lookDx = 0,
  lookDy = 0
) {
  if (h < 2 || w < 2) return;
  const x = cx - w / 2;
  const y = cy - h / 2;
  const rad = Math.min(r, w / 2, h / 2);

  if (!isOled() && h > 12 && auraColor) {
    strokeRoundRect(ctx, x - 2, y - 2, w + 4, h + 4, rad + 2, auraColor, 2);
  }

  fillRoundRect(ctx, x, y, w, h, rad, cHex(primaryColor));

  if (h >= 16 && w >= 12) {
    const pw = w * 0.55;
    const ph = h * 0.6;
    const pr = rad * 0.55;
    const px = cx - pw / 2 + lookDx * 0.4;
    const py = cy - ph / 2 + lookDy * 0.4;
    fillRoundRect(ctx, px, py, pw, ph, pr, "#000000");
  }

  if (withHighlights && h >= 10 && w >= 8) {
    const h1Size = Math.max(2, w / 5);
    const h1X = cx + w / 5 + lookDx * 0.25;
    const h1Y = cy - h / 4 + lookDy * 0.25;
    ctx.fillStyle = "#FFFFFF";
    ctx.beginPath();
    ctx.arc(h1X, h1Y, h1Size, 0, Math.PI * 2);
    ctx.fill();

    if (h >= 18) {
      const h2Size = Math.max(1.2, w / 9);
      const h2X = cx - w / 4 + lookDx * 0.15;
      const h2Y = cy + h / 5 + lookDy * 0.15;
      ctx.beginPath();
      ctx.arc(h2X, h2Y, h2Size, 0, Math.PI * 2);
      ctx.fill();
    }
  }
}

function drawHappyArcEye(ctx, cx, cy, w, h, progress, primaryColor, auraColor) {
  const p = Math.max(0, Math.min(1, progress));
  const arcRadius = w / 2;
  const offsetY = (h / 4) * p;

  ctx.lineCap = "round";
  if (!isOled() && auraColor) {
    ctx.strokeStyle = auraColor;
    ctx.lineWidth = 7;
    ctx.beginPath();
    ctx.arc(cx, cy + offsetY, arcRadius + 1, Math.PI, Math.PI * 2, false);
    ctx.stroke();
  }

  ctx.strokeStyle = cHex(primaryColor);
  ctx.lineWidth = 5;
  ctx.beginPath();
  ctx.arc(cx, cy + offsetY, arcRadius, Math.PI, Math.PI * 2, false);
  ctx.stroke();

  if (!isOled()) {
    ctx.fillStyle = "#FFFFFF";
    ctx.beginPath();
    ctx.arc(cx - arcRadius, cy + offsetY, 2, 0, Math.PI * 2);
    ctx.arc(cx + arcRadius, cy + offsetY, 2, 0, Math.PI * 2);
    ctx.fill();
  }
}

function drawCheekBlush(ctx, cx, cy, rx, ry, color, withLines = false) {
  if (isOled()) return;
  fillRoundRect(ctx, cx - rx, cy - ry / 2, rx * 2, ry, ry / 2, color);
  if (withLines) {
    ctx.strokeStyle = "#FF1744";
    ctx.lineWidth = 1.8;
    ctx.lineCap = "round";
    for (let i = -1; i <= 1; i++) {
      ctx.beginPath();
      ctx.moveTo(cx + i * 5 - 2, cy + 3);
      ctx.lineTo(cx + i * 5 + 2, cy - 3);
      ctx.stroke();
    }
  }
}

function drawCatMouthW(ctx, mx, my, color = "#FFFFFF") {
  ctx.strokeStyle = cHex(color);
  ctx.lineWidth = 3;
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  ctx.beginPath();
  ctx.moveTo(mx - 8, my - 2);
  ctx.lineTo(mx - 4, my + 2);
  ctx.lineTo(mx, my - 2);
  ctx.lineTo(mx + 4, my + 2);
  ctx.lineTo(mx + 8, my - 2);
  ctx.stroke();
}

function drawOpenSmile(ctx, mx, my, color = "#FFFFFF") {
  ctx.strokeStyle = cHex(color);
  ctx.lineWidth = 4;
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  ctx.beginPath();
  ctx.moveTo(mx - 12, my - 2);
  ctx.lineTo(mx, my + 8);
  ctx.lineTo(mx + 12, my - 2);
  ctx.stroke();
}

function drawSarcasticEyebrows(ctx, lx, ly, rx, ry, leftLift = 0, rightLift = 0) {
  ctx.strokeStyle = cHex("#B388FF");
  ctx.lineWidth = 3.5;
  ctx.lineCap = "round";
  ctx.lineJoin = "round";

  const lbY = ly - 20 + leftLift;
  ctx.beginPath();
  ctx.moveTo(lx - 18, lbY + 5);
  ctx.quadraticCurveTo(lx, lbY - 7, lx + 16, lbY + 4);
  ctx.stroke();

  const rbY = ry - 17 + rightLift;
  ctx.beginPath();
  ctx.moveTo(rx - 16, rbY + 1);
  ctx.lineTo(rx + 6, rbY + 1);
  ctx.quadraticCurveTo(rx + 16, rbY + 1, rx + 21, rbY - 11);
  ctx.stroke();
}

function drawSarcasticHalfClosedEye(
  ctx,
  cx,
  cy,
  w,
  h,
  r,
  pupilOffsetX,
  pupilOffsetY,
  showPupil = true
) {
  const x = cx - w / 2;
  const y = cy - h / 2;
  const primary = cHex("#B388FF");
  const aura = cHex("#651FFF");

  if (!isOled() && h > 8) {
    strokeRoundRect(ctx, x - 2, y - 2, w + 4, h + 4, [2, 2, r + 2, r + 2], aura, 2);
  }

  ctx.save();
  ctx.beginPath();
  ctx.roundRect(x, y, w, h, [2, 2, r, r]);
  ctx.clip();

  ctx.fillStyle = primary;
  ctx.fillRect(x, y, w, h);

  if (showPupil && h >= 10) {
    const pw = w * 0.5;
    const ph = Math.max(12, h * 0.62);
    const px = cx + pupilOffsetX - pw / 2;
    const py = cy + pupilOffsetY - ph / 2;

    fillRoundRect(ctx, px, py, pw, ph, 4, "#000000");

    ctx.fillStyle = "#FFFFFF";
    ctx.beginPath();
    ctx.arc(cx + pupilOffsetX - pw * 0.22, cy + pupilOffsetY - ph * 0.15, 2.3, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();

  ctx.strokeStyle = isOled() ? "#FFFFFF" : aura;
  ctx.lineWidth = 4;
  ctx.lineCap = "round";
  ctx.beginPath();
  ctx.moveTo(x - 3, y + 1);
  ctx.lineTo(x + w + 3, y + 1);
  ctx.stroke();
}

function drawSarcasticMouth(ctx, mx, my) {
  ctx.strokeStyle = cHex("#EDE7F6");
  ctx.lineWidth = 3.5;
  ctx.lineCap = "round";
  ctx.beginPath();
  ctx.moveTo(mx - 12, my + 4);
  ctx.quadraticCurveTo(mx, my - 4, mx + 12, my + 4);
  ctx.stroke();
}

function drawLargeHeartEye(ctx, cx, cy, small) {
  const size = small ? 7.5 : 10.5;
  const col = cHex("#FF1493");
  const aura = "#880E4F";

  ctx.save();
  ctx.translate(cx, cy);
  if (!isOled()) {
    ctx.strokeStyle = aura;
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.moveTo(0, size * 1.4);
    ctx.bezierCurveTo(-size * 2.2, size * 0.2, -size * 1.4, -size * 1.4, 0, -size * 0.4);
    ctx.bezierCurveTo(size * 1.4, -size * 1.4, size * 2.2, size * 0.2, 0, size * 1.4);
    ctx.stroke();
  }

  ctx.fillStyle = col;
  ctx.beginPath();
  ctx.moveTo(0, size * 1.4);
  ctx.bezierCurveTo(-size * 2.2, size * 0.2, -size * 1.4, -size * 1.4, 0, -size * 0.4);
  ctx.bezierCurveTo(size * 1.4, -size * 1.4, size * 2.2, size * 0.2, 0, size * 1.4);
  ctx.fill();

  ctx.fillStyle = isOled() ? "#000000" : "#FFFFFF";
  ctx.beginPath();
  ctx.arc(-size * 0.55, -size * 0.35, 2.2, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();
}

function drawSmallHeartParticle(ctx, x, y, color = "#FF1493", scale = 1.0) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(scale, scale);
  ctx.fillStyle = cHex(color);
  ctx.beginPath();
  ctx.arc(-2.5, -2, 2.8, 0, Math.PI * 2);
  ctx.arc(2.5, -2, 2.8, 0, Math.PI * 2);
  ctx.moveTo(-5.2, -1);
  ctx.lineTo(5.2, -1);
  ctx.lineTo(0, 5.5);
  ctx.closePath();
  ctx.fill();
  ctx.restore();
}

function drawFourPointStar(ctx, cx, cy, r, color = "#FFD700") {
  if (r < 0.8) return;
  ctx.fillStyle = cHex(color);
  ctx.beginPath();
  ctx.moveTo(cx, cy - r);
  ctx.quadraticCurveTo(cx, cy, cx + r, cy);
  ctx.quadraticCurveTo(cx, cy, cx, cy + r);
  ctx.quadraticCurveTo(cx, cy, cx - r, cy);
  ctx.quadraticCurveTo(cx, cy, cx, cy - r);
  ctx.closePath();
  ctx.fill();
}

function drawMusicNoteParticle(ctx, x, y) {
  const col = cHex("#FFD600");
  ctx.fillStyle = col;
  ctx.strokeStyle = col;
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.arc(x, y, 3.5, 0, Math.PI * 2);
  ctx.fill();
  ctx.beginPath();
  ctx.moveTo(x + 2.5, y);
  ctx.lineTo(x + 2.5, y - 9);
  ctx.lineTo(x + 7.5, y - 6);
  ctx.stroke();
}

// ============================================================================
// RENDERIZADORES DAS 27 CENAS
// ============================================================================

function getNaturalIdleMotion(t, allowDoubleBlink = false) {
  const breathY = -Math.sin(t * 2.1) * 3.0;
  const breathH = Math.sin(t * 2.1) * 2.5;
  const breathW = Math.sin(t * 2.1) * 1.2;

  const lookPhase = (t * 0.4) % 4;
  let lookX = 0;
  let lookY = 0;
  if (lookPhase < 1) {
    lookX = Math.sin(lookPhase * Math.PI) * -9;
  } else if (lookPhase >= 2 && lookPhase < 3) {
    lookX = Math.sin((lookPhase - 2) * Math.PI) * 9;
    lookY = -2;
  }

  const blinkCycle = t % 3.4;
  let blinkFactor = 0;
  if (allowDoubleBlink && Math.floor(t / 3.4) % 2 === 1) {
    if (blinkCycle > 2.95 && blinkCycle < 3.15) {
      blinkFactor = Math.sin(((blinkCycle - 2.95) / 0.2) * Math.PI);
    } else if (blinkCycle >= 3.18 && blinkCycle < 3.38) {
      blinkFactor = Math.sin(((blinkCycle - 3.18) / 0.2) * Math.PI);
    }
  } else if (blinkCycle > 3.12) {
    blinkFactor = Math.sin(((blinkCycle - 3.12) / 0.28) * Math.PI);
  }

  return { breathY, breathH, breathW, lookX, lookY, blinkFactor };
}

// 1. Padrão Sarcástica
function renderSarcasticIdle(ctx, t) {
  ctx.clearRect(0, 0, 256, 128);
  const { breathY, breathH, lookX, lookY, blinkFactor } = getNaturalIdleMotion(t);
  const lx = 88 + lookX;
  const rx = 168 + lookX;
  const cy = 78 + breathY + lookY;
  const baseW = 32;
  const baseH = (26 + breathH) * (1 - blinkFactor);

  drawSarcasticEyebrows(ctx, lx, 74 + breathY, rx, 74 + breathY);

  if (blinkFactor > 0.85) {
    ctx.strokeStyle = cHex("#B388FF");
    ctx.lineWidth = 3.5;
    ctx.beginPath();
    ctx.moveTo(lx - 18, cy);
    ctx.lineTo(lx + 18, cy);
    ctx.moveTo(rx - 18, cy);
    ctx.lineTo(rx + 18, cy);
    ctx.stroke();
  } else {
    drawSarcasticHalfClosedEye(ctx, lx, cy, baseW, baseH, 8, lookX * 0.25, 0, true);
    drawSarcasticHalfClosedEye(ctx, rx, cy, baseW, baseH, 8, lookX * 0.25, 0, true);
  }

  drawSarcasticMouth(ctx, 128 + lookX * 0.7, 106 + breathY * 0.7);
}

// 2. Sarcástica: Revirar os Olhos
function renderSarcasticRoll(ctx, t) {
  ctx.clearRect(0, 0, 256, 128);
  const cycle = t % 2.6;
  let pupilX = 0;
  let pupilY = 0;
  let browLift = 0;

  if (cycle < 2.0) {
    const p = cycle / 2.0;
    const angle = Math.PI * 0.5 + p * Math.PI * 2.0;
    pupilX = Math.cos(angle) * 11;
    if (Math.sin(angle) < 0) {
      pupilY = Math.sin(angle) * 23;
    } else {
      pupilY = (Math.sin(angle) - 0.5) * 6;
    }
    browLift = -Math.sin(p * Math.PI) * 3.5;
  }

  drawSarcasticEyebrows(ctx, 88, 74, 168, 74, browLift * 0.5, browLift);
  drawSarcasticHalfClosedEye(ctx, 88, 78, 32, 26, 8, pupilX, pupilY, true);
  drawSarcasticHalfClosedEye(ctx, 168, 78, 32, 26, 8, pupilX, pupilY, true);
  drawSarcasticMouth(ctx, 128 + pupilX * 0.25, 106);
}

// 3. Sarcástica: Tédio / Bocejo
function renderSarcasticYawn(ctx, t) {
  ctx.clearRect(0, 0, 256, 128);
  const cycle = (t % 3.0) / 3.0;
  let yawnP = 0;
  let shakeX = 0;
  if (cycle < 0.35) {
    const u = cycle / 0.35;
    yawnP = u * u * (3 - 2 * u);
  } else if (cycle < 0.72) {
    yawnP = 1.0;
    shakeX = Math.sin(t * 35) * 1.2;
  } else {
    const u = (cycle - 0.72) / 0.28;
    yawnP = 1.0 - u * u * (3 - 2 * u);
  }

  const headLiftY = -yawnP * 5.0;
  const lx = 88 + shakeX;
  const rx = 168 + shakeX;
  const cy = 78 + headLiftY;

  drawSarcasticEyebrows(ctx, lx, 74 + headLiftY, rx, 74 + headLiftY, -yawnP * 4, -yawnP * 2);

  if (yawnP < 0.65) {
    const openFactor = 1.0 - (yawnP / 0.65) * 0.8;
    const curH = 26 * openFactor;
    drawSarcasticHalfClosedEye(ctx, lx, cy, 32, curH, 8, 0, 0, curH > 14);
    drawSarcasticHalfClosedEye(ctx, rx, cy, 32, curH, 8, 0, 0, curH > 14);
  } else {
    ctx.strokeStyle = cHex("#B388FF");
    ctx.lineWidth = 4;
    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.moveTo(lx - 16, cy + 2);
    ctx.quadraticCurveTo(lx, cy - 6, lx + 16, cy + 2);
    ctx.moveTo(rx - 16, cy + 2);
    ctx.quadraticCurveTo(rx, cy - 6, rx + 16, cy + 2);
    ctx.stroke();

    ctx.fillStyle = cHex("#00E5FF");
    ctx.beginPath();
    ctx.arc(rx + 19, cy + 3, 2.5, 0, Math.PI * 2);
    ctx.fill();
  }

  const mx = 128 + shakeX;
  const my = 104 + headLiftY * 0.5;
  if (yawnP < 0.12) {
    drawSarcasticMouth(ctx, mx, my);
  } else {
    const mw = 8 + yawnP * 14;
    const mh = 4 + yawnP * 16;
    ctx.fillStyle = cHex("#EDE7F6");
    ctx.beginPath();
    ctx.ellipse(mx, my, mw / 2, mh / 2, 0, 0, Math.PI * 2);
    ctx.fill();

    if (mh > 8) {
      ctx.fillStyle = "#000000";
      ctx.beginPath();
      ctx.ellipse(mx, my, Math.max(2, mw / 2 - 3), Math.max(2, mh / 2 - 3), 0, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  if (cycle > 0.5 && cycle < 0.92) {
    const pWave = (cycle - 0.5) / 0.42;
    const wx = 152 + pWave * 16;
    const wy = 96 - pWave * 18;
    ctx.strokeStyle = cHex("#B388FF");
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(wx - 6, wy);
    ctx.quadraticCurveTo(wx - 3, wy - 4, wx, wy);
    ctx.quadraticCurveTo(wx + 3, wy + 4, wx + 6, wy);
    ctx.stroke();
  }
}

// 4. Sarcástica: Gota Grande na Cabeça
function renderSarcasticDrop(ctx, t) {
  ctx.clearRect(0, 0, 256, 128);
  const cycle = (t % 2.8) / 2.8;
  let sinkY = 0;
  if (cycle < 0.25) {
    sinkY = (cycle / 0.25) * 4.0;
  } else if (cycle < 0.75) {
    sinkY = 4.0 + Math.sin((cycle - 0.25) * Math.PI * 4) * 0.8;
  } else {
    sinkY = (1.0 - (cycle - 0.75) / 0.25) * 4.0;
  }

  const lx = 88;
  const rx = 168;
  const cy = 78 + sinkY;

  drawSarcasticEyebrows(ctx, lx, 74 + sinkY, rx, 74 + sinkY, 2, 2);

  const sarH = 26;
  let blinkH = sarH;
  let isBlinking = false;
  if (cycle >= 0.44 && cycle <= 0.56) {
    const bp = (cycle - 0.44) / 0.12;
    const bFactor = Math.sin(bp * Math.PI);
    blinkH = Math.max(3, sarH * (1.0 - bFactor));
    if (bFactor > 0.85) isBlinking = true;
  }

  if (!isBlinking) {
    drawSarcasticHalfClosedEye(ctx, lx, cy, 32, blinkH, 8, -3, 0, blinkH >= 10);
    drawSarcasticHalfClosedEye(ctx, rx, cy, 32, blinkH, 8, -3, 0, blinkH >= 10);
  } else {
    ctx.strokeStyle = cHex("#B388FF");
    ctx.lineWidth = 4;
    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.moveTo(lx - 17, cy);
    ctx.lineTo(lx + 17, cy);
    ctx.moveTo(rx - 17, cy);
    ctx.lineTo(rx + 17, cy);
    ctx.stroke();
  }

  drawSarcasticMouth(ctx, 128, 105 + sinkY);

  if (cycle > 0.10 && cycle < 0.90) {
    const dp = (cycle - 0.10) / 0.80;
    const scale = dp < 0.20 ? dp / 0.20 : dp > 0.85 ? (1.0 - dp) / 0.15 : 1.0;
    const slideOffset = Math.min(1.0, dp * 1.5) * 16.0;
    const dropX = 206;
    const dropY = 14 + slideOffset;
    const r = 10.0 * scale;

    if (r > 1.0) {
      ctx.save();
      ctx.beginPath();
      ctx.moveTo(dropX, dropY - r * 1.9);
      ctx.quadraticCurveTo(dropX + r * 1.15, dropY - r * 0.4, dropX + r, dropY + r * 0.2);
      ctx.arc(dropX, dropY + r * 0.2, r, 0, Math.PI, false);
      ctx.quadraticCurveTo(dropX - r * 1.15, dropY - r * 0.4, dropX, dropY - r * 1.9);
      ctx.closePath();

      ctx.fillStyle = cHex("#00E5FF");
      ctx.fill();
      ctx.lineWidth = 2;
      ctx.strokeStyle = cHex("#0091EA");
      ctx.stroke();

      ctx.fillStyle = isOled() ? "#000000" : "#FFFFFF";
      ctx.beginPath();
      ctx.ellipse(
        dropX - r * 0.35,
        dropY + r * 0.15,
        Math.max(1, r * 0.22),
        Math.max(1.5, r * 0.38),
        -0.3,
        0,
        Math.PI * 2
      );
      ctx.fill();
      ctx.restore();
    }
  }
}

// 5. Sarcástica: Julgamento Silencioso 😒 (Idle 4) - VÍVIDO
function renderSarcasticJudging(ctx, t) {
  ctx.clearRect(0, 0, 256, 128);
  const dur = 3.4;
  const cycle = (t % dur) / dur;

  let lookSideP = 0;
  let headShake = 0;
  let headTilt = 0;
  let browRightLift = 0;
  let browLeftDrop = 0;

  if (cycle < 0.20) {
    lookSideP = 0;
  } else if (cycle < 0.40) {
    const p = (cycle - 0.20) / 0.20;
    lookSideP = p * p * (3 - 2 * p);
    browRightLift = lookSideP * 6;
    browLeftDrop = lookSideP * 2;
    headTilt = lookSideP * 2.5;
  } else if (cycle < 0.80) {
    lookSideP = 1.0;
    browRightLift = 6;
    browLeftDrop = 2;
    headTilt = 2.5;
    const shakePhase = (cycle - 0.40) / 0.40;
    headShake = Math.sin(shakePhase * Math.PI * 6) * 3.8;
  } else {
    const p = (cycle - 0.80) / 0.20;
    lookSideP = 1 - (p * p * (3 - 2 * p));
    browRightLift = lookSideP * 6;
    browLeftDrop = lookSideP * 2;
    headTilt = lookSideP * 2.5;
  }

  const lx = 88 + headShake;
  const rx = 168 + headShake;
  const cy = 76 + headTilt;

  // Sobrancelha esquerda franzida e direita arqueada lá no alto
  ctx.strokeStyle = cHex("#B388FF");
  ctx.lineWidth = 3.5;
  ctx.lineCap = "round";

  const lbY = cy - 20 + browLeftDrop;
  ctx.beginPath();
  ctx.moveTo(lx - 18, lbY + 5);
  ctx.quadraticCurveTo(lx, lbY - 4, lx + 16, lbY + 7);
  ctx.stroke();

  const rbY = cy - 18 - browRightLift;
  ctx.beginPath();
  ctx.moveTo(rx - 16, rbY + 2);
  ctx.lineTo(rx + 6, rbY + 2);
  ctx.quadraticCurveTo(rx + 16, rbY + 2, rx + 22, rbY - 12);
  ctx.stroke();

  [lx, rx].forEach((ex, idx) => {
    strokeRoundRect(ctx, ex - 18, cy - 12, 36, 24, [3, 3, 8, 8], cHex("#651FFF"), 2);
    fillRoundRect(ctx, ex - 16, cy - 10, 32, 20, [2, 2, 6, 6], cHex("#B388FF"));

    // Pupila preta clássica deslizando com destaque especular branco
    const pupX = ex - 6 + lookSideP * 8;
    const pupY = cy - 8 - lookSideP * 1.5;
    fillRoundRect(ctx, pupX, pupY, 13, 16, 4, cHex("#000000", "#000000"));

    ctx.fillStyle = "#FFFFFF";
    ctx.beginPath();
    ctx.arc(pupX + 3, pupY + 4, 2.2, 0, Math.PI * 2);
    ctx.fill();

    ctx.strokeStyle = cHex("#651FFF");
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.moveTo(ex - 19, cy - 9);
    ctx.lineTo(ex + 19, cy - 8 + (idx === 0 ? 1 : -1));
    ctx.stroke();
  });

  const mx = 128 + headShake * 0.7;
  const my = 105;
  const smirkLift = lookSideP * 3;
  ctx.strokeStyle = cHex("#EDE7F6");
  ctx.lineWidth = 3.5;
  ctx.lineCap = "round";
  ctx.beginPath();
  ctx.moveTo(mx - 12, my + 3);
  ctx.quadraticCurveTo(mx, my - 1, mx + 14, my - smirkLift);
  ctx.stroke();

  if (lookSideP > 0.5) {
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    ctx.moveTo(mx + 14, my - smirkLift);
    ctx.lineTo(mx + 16, my - smirkLift - 3);
    ctx.stroke();
  }

  // Reticências "..." de julgamento no ar
  if (cycle > 0.35 && cycle < 0.85) {
    const dotP = (cycle - 0.35) / 0.50;
    const dotAlpha = dotP < 0.2 ? dotP / 0.2 : dotP > 0.8 ? (1 - dotP) / 0.2 : 1.0;
    ctx.fillStyle = isOled() ? "#FFFFFF" : `rgba(179, 136, 255, ${dotAlpha * 0.85})`;
    for (let i = 0; i < 3; i++) {
      const dx = 194 + i * 8 + headShake;
      const dy = 50 - dotP * 12;
      ctx.beginPath();
      ctx.arc(dx, dy, 2.2, 0, Math.PI * 2);
      ctx.fill();
    }
  }
}

// 6. Sarcástica: Risada Maliciosa / Deboche 😈 (Idle 5) - VÍVIDO
function renderSarcasticSmirkLaugh(ctx, t) {
  ctx.clearRect(0, 0, 256, 128);
  const dur = 2.8;
  const cycle = (t % dur) / dur;

  let bounceY = 0;
  let laughClimax = 0;
  let hornScale = 0;

  if (cycle < 0.25) {
    const p = cycle / 0.25;
    bounceY = -Math.abs(Math.sin(p * Math.PI * 4)) * 2.0;
    laughClimax = 0;
  } else if (cycle < 0.75) {
    const p = (cycle - 0.25) / 0.50;
    bounceY = -Math.abs(Math.sin(p * Math.PI * 8)) * 4.5;
    laughClimax = 1.0;
    hornScale = Math.min(1.0, p * 4);
  } else {
    const p = (cycle - 0.75) / 0.25;
    bounceY = -(1 - p) * 1.5;
    laughClimax = 1 - p;
    hornScale = 1 - p;
  }

  const lx = 88, rx = 168;
  const cy = 76 + bounceY;

  // Chifrinhos néon de diabinho travesso brotando na cabeça
  if (hornScale > 0.05 && !isOled()) {
    const hornH = 12 * hornScale;
    ctx.fillStyle = "#D500F9";
    ctx.shadowColor = "#EA80FC";
    ctx.shadowBlur = 8;
    ctx.beginPath();
    ctx.moveTo(lx - 12, cy - 28);
    ctx.lineTo(lx - 20, cy - 28 - hornH);
    ctx.lineTo(lx - 4, cy - 28 - hornH * 0.4);
    ctx.closePath();
    ctx.fill();

    ctx.beginPath();
    ctx.moveTo(rx + 12, cy - 28);
    ctx.lineTo(rx + 20, cy - 28 - hornH);
    ctx.lineTo(rx + 4, cy - 28 - hornH * 0.4);
    ctx.closePath();
    ctx.fill();
    ctx.shadowBlur = 0;
  }

  ctx.strokeStyle = cHex("#B388FF");
  ctx.lineWidth = 3.5;
  ctx.lineCap = "round";
  const browY = cy - 18;
  ctx.beginPath();
  ctx.moveTo(lx - 16, browY + 3);
  ctx.lineTo(lx + 14, browY - 2);
  ctx.moveTo(rx - 14, browY - 2);
  ctx.lineTo(rx + 16, browY + 3);
  ctx.stroke();

  if (laughClimax > 0.4) {
    ctx.strokeStyle = cHex("#B388FF");
    ctx.lineWidth = 4.5;
    ctx.lineJoin = "round";
    ctx.beginPath();
    ctx.moveTo(lx - 16, cy - 7);
    ctx.lineTo(lx + 13, cy);
    ctx.lineTo(lx - 16, cy + 7);

    ctx.moveTo(rx + 16, cy - 7);
    ctx.lineTo(rx - 13, cy);
    ctx.lineTo(rx + 16, cy + 7);
    ctx.stroke();
  } else {
    // Olhos semicerrados zombeteiros com pupila preta e brilho branco
    [lx, rx].forEach((ex) => {
      strokeRoundRect(ctx, ex - 16, cy - 8, 32, 16, 5, cHex("#651FFF"), 2);
      fillRoundRect(ctx, ex - 14, cy - 6, 28, 12, 4, cHex("#B388FF"));
      fillRoundRect(ctx, ex - 2, cy - 5, 10, 10, 3, cHex("#000000", "#000000"));
      ctx.fillStyle = "#FFFFFF";
      ctx.beginPath();
      ctx.arc(ex + 1, cy - 2, 1.2, 0, Math.PI * 2);
      ctx.fill();
    });
  }

  // Smirk largo com dentinho de deboche afiado
  const mx = 128;
  const my = 104 + bounceY * 0.6;
  ctx.strokeStyle = cHex("#EDE7F6");
  ctx.lineWidth = 3.5;
  ctx.beginPath();
  ctx.moveTo(mx - 12, my + 2);
  ctx.quadraticCurveTo(mx + 2, my + 7, mx + 18, my - 6);
  ctx.stroke();

  if (laughClimax > 0.3) {
    ctx.fillStyle = "#FFFFFF";
    ctx.beginPath();
    ctx.moveTo(mx + 11, my - 1);
    ctx.lineTo(mx + 15, my - 4);
    ctx.lineTo(mx + 12, my + 3);
    ctx.closePath();
    ctx.fill();
  }

  for (let i = 0; i < 3; i++) {
    const p = (t * 1.1 + i * 0.33) % 1.0;
    const sx = 138 + Math.sin(p * 6 + i) * 22 + i * 14;
    const sy = 96 - p * 58;
    drawFourPointStar(ctx, sx, sy, 5 * (1 - p * 0.5), cHex("#EA80FC"));
  }
}

// 7. Sarcástica: ZZz Sarcástico / Dormindo 🥱 (Idle 6) - VÍVIDO
function renderSarcasticSnooze(ctx, t) {
  ctx.clearRect(0, 0, 256, 128);
  const dur = 3.8;
  const cycle = (t % dur) / dur;

  let headDrop = 0;
  let bubbleSize = 0;
  let popTrigger = false;
  let eyeRightOpenP = 0;

  if (cycle < 0.55) {
    const p = cycle / 0.55;
    headDrop = Math.sin(p * Math.PI * 0.5) * 5.0;
    bubbleSize = Math.sin(p * Math.PI) * 10.0;
    eyeRightOpenP = 0.2 * (1 - p);
  } else if (cycle < 0.62) {
    headDrop = 5.0 - (cycle - 0.55) * 20;
    popTrigger = true;
    bubbleSize = 0;
    eyeRightOpenP = 0.7;
  } else if (cycle < 0.85) {
    headDrop = 2.0;
    eyeRightOpenP = 0.5;
  } else {
    const p = (cycle - 0.85) / 0.15;
    headDrop = 2.0 * (1 - p);
    eyeRightOpenP = 0.5 * (1 - p);
  }

  const cy = 76 + headDrop;
  const lx = 88, rx = 168;

  // Olho esquerdo completamente fechado em linha reta preguiçosa
  ctx.strokeStyle = cHex("#B388FF");
  ctx.lineWidth = 4;
  ctx.lineCap = "round";
  ctx.beginPath();
  ctx.moveTo(lx - 16, cy);
  ctx.lineTo(lx + 16, cy);
  ctx.stroke();

  ctx.strokeStyle = cHex("#651FFF");
  ctx.lineWidth = 3.5;
  ctx.beginPath();
  ctx.moveTo(lx - 16, cy - 14);
  ctx.lineTo(lx + 14, cy - 17);
  ctx.stroke();

  // Olho direito entreaberto dinâmico espionando
  const rH = Math.max(3, 14 * eyeRightOpenP);
  strokeRoundRect(ctx, rx - 16, cy - rH / 2, 32, rH, 4, cHex("#651FFF"), 2);
  fillRoundRect(ctx, rx - 14, cy - rH / 2 + 1, 28, Math.max(2, rH - 2), 3, cHex("#B388FF"));
  if (rH > 5) {
    // Pupila preta com brilho branco
    fillRoundRect(ctx, rx - 4, cy - rH / 2 + 1, 10, rH - 2, 2, cHex("#000000", "#000000"));
    ctx.fillStyle = "#FFFFFF";
    ctx.beginPath();
    ctx.arc(rx - 1, cy - rH / 2 + 3, 1.2, 0, Math.PI * 2);
    ctx.fill();
  }

  ctx.strokeStyle = cHex("#651FFF");
  ctx.lineWidth = 3.5;
  ctx.beginPath();
  ctx.moveTo(rx - 14, cy - 17);
  ctx.quadraticCurveTo(rx, cy - 22, rx + 16, cy - 15);
  ctx.stroke();

  const mx = 128;
  const my = 104 + headDrop * 0.7;
  ctx.strokeStyle = cHex("#EDE7F6");
  ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.moveTo(mx - 8, my);
  ctx.lineTo(mx + 8, my - 1);
  ctx.stroke();

  // Bolha de sono translúcida 🫧
  const bx = mx + 12;
  const by = my - 3;
  if (bubbleSize > 1.5 && !popTrigger && !isOled()) {
    ctx.save();
    ctx.fillStyle = "rgba(128, 216, 255, 0.45)";
    ctx.strokeStyle = "#80D8FF";
    ctx.lineWidth = 1.8;
    ctx.beginPath();
    ctx.arc(bx + bubbleSize * 0.6, by - bubbleSize * 0.6, bubbleSize, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = "#FFFFFF";
    ctx.beginPath();
    ctx.arc(bx + bubbleSize * 0.35, by - bubbleSize * 0.95, Math.max(1, bubbleSize * 0.28), 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }

  if (popTrigger) {
    for (let i = 0; i < 4; i++) {
      const ang = (i * Math.PI) / 2 + 0.4;
      ctx.fillStyle = cHex("#80D8FF");
      ctx.beginPath();
      ctx.arc(bx + 6 + Math.cos(ang) * 12, by - 6 + Math.sin(ang) * 12, 2, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  for (let i = 0; i < 3; i++) {
    const p = (t * 0.4 + i * 0.33) % 1.0;
    const zx = 144 + p * 36 + Math.sin(p * 5 + i) * 6;
    const zy = 94 - p * 60;
    const zAlpha = p < 0.2 ? p / 0.2 : p > 0.8 ? (1 - p) / 0.2 : 1.0;
    ctx.strokeStyle = isOled() ? "#FFFFFF" : `rgba(179, 136, 255, ${zAlpha})`;
    ctx.lineWidth = 2.2;
    ctx.beginPath();
    ctx.moveTo(zx - 4, zy - 4);
    ctx.lineTo(zx + 4, zy - 4);
    ctx.lineTo(zx - 4, zy + 4);
    ctx.lineTo(zx + 4, zy + 4);
    ctx.stroke();
  }
}

// 8. Padrão Básica (Idle)
function renderBasicIdle(ctx, t) {
  ctx.clearRect(0, 0, 256, 128);
  const { breathY, breathH, breathW, lookX, lookY, blinkFactor } = getNaturalIdleMotion(t, true);
  const w = 24 + breathW * 2 + (blinkFactor > 0.85 ? 3 : 0);
  const h = Math.max(3, (48 + breathH * 2) * (1 - blinkFactor));
  const cy = 74 + breathY + lookY;

  drawStandardEye(ctx, 88 + lookX, cy, w, h, 12, "#00E5FF", "#0077B6", h > 16, lookX, lookY);
  drawStandardEye(ctx, 168 + lookX, cy, w, h, 12, "#00E5FF", "#0077B6", h > 16, lookX, lookY);
  drawCatMouthW(ctx, 128 + lookX * 0.8, 104 + breathY * 0.8, "#FFFFFF");
}

// 6. Básica Idle 1: Assobiando no Ritmo 🎵
function renderBasicWhistle(ctx, t) {
  ctx.clearRect(0, 0, 256, 128);
  const beat = t * 5.0;
  const swayX = Math.sin(beat * 0.5) * 6.0;
  const bopY = Math.abs(Math.sin(beat)) * 4.0;
  const lx = 88 + swayX;
  const rx = 168 + swayX;
  const cy = 72 + bopY;

  if (!isOled()) {
    ctx.strokeStyle = "#0077B6";
    ctx.lineWidth = 7;
    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.arc(lx, cy + 6, 13, Math.PI, Math.PI * 2);
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(rx, cy + 6, 13, Math.PI, Math.PI * 2);
    ctx.stroke();
  }

  ctx.strokeStyle = cHex("#00E5FF");
  ctx.lineWidth = 4.5;
  ctx.lineCap = "round";
  ctx.beginPath();
  ctx.arc(lx, cy + 6, 13, Math.PI, Math.PI * 2);
  ctx.stroke();
  ctx.beginPath();
  ctx.arc(rx, cy + 6, 13, Math.PI, Math.PI * 2);
  ctx.stroke();

  const browLift = Math.sin(beat) * 2.5;
  ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.moveTo(lx - 12, cy - 16 + browLift);
  ctx.quadraticCurveTo(lx, cy - 22 + browLift, lx + 12, cy - 16 + browLift);
  ctx.moveTo(rx - 12, cy - 16 - browLift);
  ctx.quadraticCurveTo(rx, cy - 22 - browLift, rx + 12, cy - 16 - browLift);
  ctx.stroke();

  const mouthR = 4.5 + Math.sin(beat * 2) * 1.2;
  const mx = 132 + swayX * 0.8;
  const my = 102 + bopY * 0.7;
  ctx.fillStyle = "#FFFFFF";
  ctx.beginPath();
  ctx.arc(mx, my, mouthR, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = "#000000";
  ctx.beginPath();
  ctx.arc(mx, my, Math.max(1.5, mouthR - 2.5), 0, Math.PI * 2);
  ctx.fill();

  for (let i = 0; i < 3; i++) {
    const p = (t * 0.75 + i * 0.33) % 1.0;
    const nx = mx + 8 + p * 42 + Math.sin(p * 7 + i) * 5;
    const ny = my - 4 - p * 62;
    drawMusicNoteParticle(ctx, nx, ny);
  }
}

// 7. Básica Idle 2: Piscadela Charmosa 😉
function renderBasicWink(ctx, t) {
  ctx.clearRect(0, 0, 256, 128);
  const cycle = (t % 2.6) / 2.6;
  const isWinking = cycle > 0.15 && cycle < 0.82;
  const tiltY = isWinking ? -3 : 0;
  const lx = 88;
  const rx = 168;
  const cy = 74 + tiltY;

  if (isWinking) {
    ctx.strokeStyle = cHex("#00E5FF");
    ctx.lineWidth = 4.5;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.beginPath();
    ctx.moveTo(lx - 14, cy - 9);
    ctx.lineTo(lx + 12, cy + 1);
    ctx.lineTo(lx - 14, cy + 10);
    ctx.stroke();

    ctx.lineWidth = 3.5;
    ctx.beginPath();
    ctx.moveTo(lx - 14, cy - 22);
    ctx.lineTo(lx + 12, cy - 18);
    ctx.moveTo(rx - 14, cy - 30);
    ctx.quadraticCurveTo(rx, cy - 38, rx + 15, cy - 28);
    ctx.stroke();

    const spkP = (cycle - 0.15) / 0.67;
    const starR = Math.sin(spkP * Math.PI) * 9;
    drawFourPointStar(ctx, rx + 26, cy - 18, starR, "#FFD700");
    if (!isOled()) {
      drawFourPointStar(ctx, rx + 26, cy - 18, starR * 0.45, "#FFFFFF");
    }
  } else {
    drawStandardEye(ctx, lx, cy, 24, 48, 12, "#00E5FF", "#0077B6", true, 0, 0);
  }

  drawStandardEye(ctx, rx, cy, 25, 50, 12, "#00E5FF", "#0077B6", true, isWinking ? -3 : 0, 0);

  const mx = 128,
    my = 104 + tiltY * 0.6;
  ctx.strokeStyle = "#FFFFFF";
  ctx.lineWidth = 3.5;
  ctx.lineCap = "round";
  ctx.beginPath();
  if (isWinking) {
    ctx.moveTo(mx - 10, my + 2);
    ctx.quadraticCurveTo(mx + 2, my + 4, mx + 13, my - 5);
    ctx.stroke();
  } else {
    drawCatMouthW(ctx, mx, my, "#FFFFFF");
  }
}

// 8. Básica Idle 3: Risadinha ("Hehehe") 😄
function renderBasicLaugh(ctx, t) {
  ctx.clearRect(0, 0, 256, 128);
  const laughBounce = -Math.abs(Math.sin(t * 14)) * 6.5;
  const lx = 88;
  const rx = 168;
  const cy = 74 + laughBounce;

  [lx, rx].forEach((ex) => {
    if (!isOled()) {
      ctx.strokeStyle = "#FF8F00";
      ctx.lineWidth = 7;
      ctx.lineCap = "round";
      ctx.beginPath();
      ctx.arc(ex, cy + 6, 14, Math.PI, Math.PI * 2);
      ctx.stroke();
    }

    ctx.strokeStyle = cHex("#FFD600");
    ctx.lineWidth = 4.5;
    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.arc(ex, cy + 6, 14, Math.PI, Math.PI * 2);
    ctx.stroke();
  });

  drawCheekBlush(ctx, lx - 6, cy + 18, 10, 5, "#FF4081");
  drawCheekBlush(ctx, rx + 6, cy + 18, 10, 5, "#FF4081");

  const mx = 128;
  const my = 98 + laughBounce * 0.8;
  const mouthOpenH = 11 + Math.abs(Math.sin(t * 14)) * 5;

  if (!isOled()) {
    ctx.save();
    ctx.beginPath();
    ctx.moveTo(mx - 14, my);
    ctx.lineTo(mx + 14, my);
    ctx.quadraticCurveTo(mx, my + mouthOpenH * 1.6, mx - 14, my);
    ctx.closePath();
    ctx.fillStyle = "#4A0E17";
    ctx.fill();
    ctx.clip();

    ctx.fillStyle = "#FF5252";
    ctx.beginPath();
    ctx.arc(mx, my + mouthOpenH * 0.95, 9, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }

  ctx.strokeStyle = "#FFFFFF";
  ctx.lineWidth = 3;
  ctx.lineJoin = "round";
  ctx.beginPath();
  ctx.moveTo(mx - 14, my);
  ctx.lineTo(mx + 14, my);
  ctx.quadraticCurveTo(mx, my + mouthOpenH * 1.6, mx - 14, my);
  ctx.stroke();
}

// 9. Básica Idle 4: Curioso / Lupa Investigativa 🧐
function renderBasicCurious(ctx, t) {
  ctx.clearRect(0, 0, 256, 128);
  const cycle = (t % 3.0) / 3.0;
  let lookX = 0;
  if (cycle < 0.45) {
    lookX = Math.sin((cycle / 0.45) * Math.PI) * -10;
  } else if (cycle < 0.9) {
    lookX = Math.sin(((cycle - 0.45) / 0.45) * Math.PI) * 10;
  }

  const lx = 88 + lookX;
  const rx = 168 + lookX;
  const cy = 74;

  drawStandardEye(ctx, lx, cy + 2, 22, 32, 8, "#00E5FF", "#0077B6", true, lookX * 0.6, 0);
  ctx.strokeStyle = cHex("#00E5FF");
  ctx.lineWidth = 3.5;
  ctx.lineCap = "round";
  ctx.beginPath();
  ctx.moveTo(lx - 13, cy - 18);
  ctx.lineTo(lx + 13, cy - 16);
  ctx.stroke();

  drawStandardEye(ctx, rx, cy - 2, 34, 58, 17, "#00E5FF", "#0077B6", true, lookX * 0.8, 0);
  ctx.strokeStyle = cHex("#00E5FF");
  ctx.lineWidth = 3.5;
  ctx.beginPath();
  ctx.moveTo(rx - 16, cy - 34);
  ctx.quadraticCurveTo(rx, cy - 44, rx + 16, cy - 34);
  ctx.stroke();

  const mx = 128 + lookX * 0.7;
  const my = 105;
  fillRoundRect(ctx, mx - 4, my - 4, 8, 9, 4, "#FFFFFF");
  fillRoundRect(ctx, mx - 2, my - 2, 4, 5, 2, "#000000");
}

// 10. Básica Idle 5: Descolado / Óculos Escuros ("Deal With It") 😎
function renderBasicCoolShades(ctx, t) {
  ctx.clearRect(0, 0, 256, 128);
  const cycle = (t % 3.2) / 3.2;
  let nodY = 0;
  if (cycle >= 0.22 && cycle < 0.34) {
    nodY = Math.sin(((cycle - 0.22) / 0.12) * Math.PI) * 4.5;
  }

  const lx = 88,
    rx = 168,
    cy = 74 + nodY;

  drawStandardEye(ctx, lx, cy, 24, 48, 12, "#00E5FF", "#0077B6", true, 0, 0);
  drawStandardEye(ctx, rx, cy, 24, 48, 12, "#00E5FF", "#0077B6", true, 0, 0);

  let shadesY = cy - 3;
  if (cycle < 0.22) {
    const p = cycle / 0.22;
    const ease = 1 - Math.pow(1 - p, 2);
    shadesY = -32 + ease * (cy - 3 + 32);
  } else if (cycle > 0.86) {
    const p = (cycle - 0.86) / 0.14;
    shadesY = cy - 3 - p * (cy - 3 + 34);
  }

  const lensW = 54,
    lensH = 32;
  const leftLensX = lx - lensW / 2;
  const rightLensX = rx - lensW / 2;
  const lensTopY = shadesY - lensH / 2;

  ctx.strokeStyle = cHex("#FFD600");
  ctx.lineWidth = 4.5;
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  ctx.beginPath();
  ctx.moveTo(leftLensX - 14, lensTopY + 6);
  ctx.lineTo(leftLensX - 9, lensTopY + 2);
  ctx.lineTo(leftLensX + 2, lensTopY + 3);
  ctx.moveTo(leftLensX + lensW - 2, lensTopY + 4);
  ctx.quadraticCurveTo(128, lensTopY + 1, rightLensX + 2, lensTopY + 4);
  ctx.moveTo(rightLensX + lensW - 2, lensTopY + 3);
  ctx.lineTo(rightLensX + lensW + 9, lensTopY + 2);
  ctx.lineTo(rightLensX + lensW + 14, lensTopY + 6);
  ctx.stroke();

  [leftLensX, rightLensX].forEach((x) => {
    const y = lensTopY;

    fillRoundRect(ctx, x, y, lensW, lensH, [4, 4, 13, 13], isOled() ? "#000000" : "#131B2E");

    if (!isOled()) {
      ctx.strokeStyle = "#263554";
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.moveTo(x + 10, y + lensH - 5);
      ctx.lineTo(x + 24, y + 5);
      ctx.stroke();
    }

    if (cycle >= 0.25 && cycle <= 0.78) {
      const shineP = (cycle - 0.25) / 0.36;
      if (shineP >= 0 && shineP <= 1.0) {
        ctx.save();
        ctx.beginPath();
        ctx.roundRect(x + 2, y + 2, lensW - 4, lensH - 4, [3, 3, 11, 11]);
        ctx.clip();
        const sx = x - 16 + shineP * (lensW + 32);
        ctx.strokeStyle = "#FFFFFF";
        ctx.lineWidth = 6;
        ctx.beginPath();
        ctx.moveTo(sx, y - 4);
        ctx.lineTo(sx - 14, y + lensH + 4);
        ctx.stroke();
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(sx + 9, y - 4);
        ctx.lineTo(sx - 5, y + lensH + 4);
        ctx.stroke();
        ctx.restore();
      }
    }

    strokeRoundRect(ctx, x, y, lensW, lensH, [4, 4, 13, 13], cHex("#FFD600"), 3.5);
    fillRoundRect(ctx, x - 3, y - 2, lensW + 6, 5, 2.5, cHex("#FFD600"));
    fillRoundRect(ctx, x + 2, y, 5, 2.5, 1, "#FFFFFF");
    fillRoundRect(ctx, x + lensW - 7, y, 5, 2.5, 1, "#FFFFFF");
  });

  if (cycle > 0.5 && cycle < 0.8) {
    const spk = Math.sin(((cycle - 0.5) / 0.3) * Math.PI);
    drawFourPointStar(ctx, rightLensX + lensW - 4, lensTopY + 3, 8 * spk, "#FFFFFF");
  }

  const mx = 128,
    my = 105 + nodY * 0.6;
  ctx.strokeStyle = "#FFFFFF";
  ctx.lineWidth = 3.5;
  ctx.lineCap = "round";
  ctx.beginPath();
  if (cycle >= 0.22 && cycle <= 0.86) {
    ctx.moveTo(mx - 10, my + 2);
    ctx.quadraticCurveTo(mx + 2, my + 4, mx + 14, my - 5);
  } else {
    ctx.moveTo(mx - 8, my);
    ctx.lineTo(mx + 8, my);
  }
  ctx.stroke();
}

// 11. Básica Idle 6: Pensativo -> Ideia Brilhante ("Eureka!") 💡
function renderBasicEureka(ctx, t) {
  ctx.clearRect(0, 0, 256, 128);
  const cycle = (t % 3.0) / 3.0;
  const isEureka = cycle >= 0.48;

  if (!isEureka) {
    const lx = 88,
      rx = 168,
      cy = 72;
    drawStandardEye(ctx, lx, cy, 24, 46, 12, "#00E5FF", "#0077B6", true, 4, -10);
    drawStandardEye(ctx, rx, cy, 24, 46, 12, "#00E5FF", "#0077B6", true, 4, -10);

    ctx.strokeStyle = "#FFFFFF";
    ctx.lineWidth = 3.5;
    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.moveTo(120, 104);
    ctx.lineTo(134, 101);
    ctx.stroke();

    const dots = Math.floor((cycle / 0.48) * 4);
    ctx.fillStyle = cHex("#00E5FF");
    for (let d = 0; d < Math.min(3, dots); d++) {
      ctx.beginPath();
      ctx.arc(114 + d * 14, 22, 3.5, 0, Math.PI * 2);
      ctx.fill();
    }
  } else {
    const ep = (cycle - 0.48) / 0.52;
    const jumpY = ep < 0.25 ? -Math.sin((ep / 0.25) * Math.PI) * 8 : 0;
    const lx = 88,
      rx = 168,
      cy = 76 + jumpY;

    drawStandardEye(ctx, lx, cy, 26, 50, 13, "#00E5FF", "#0077B6", true, 0, 0);
    drawStandardEye(ctx, rx, cy, 26, 50, 13, "#00E5FF", "#0077B6", true, 0, 0);

    ctx.strokeStyle = "#FFFFFF";
    ctx.lineWidth = 3.5;
    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.moveTo(116, 102 + jumpY);
    ctx.quadraticCurveTo(128, 112 + jumpY, 140, 102 + jumpY);
    ctx.stroke();

    const bx = 128,
      by = 22 + jumpY * 0.5;
    ctx.fillStyle = cHex("#FFD600");
    ctx.beginPath();
    ctx.arc(bx, by, 10, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillRect(bx - 5, by + 7, 10, 5);
    ctx.fillStyle = cHex("#B0BEC5");
    ctx.fillRect(bx - 4, by + 12, 8, 4);
    if (!isOled()) {
      ctx.fillStyle = "#FFFFFF";
      ctx.beginPath();
      ctx.arc(bx - 3, by - 3, 3, 0, Math.PI * 2);
      ctx.fill();
    }

    const rayLen = 4 + Math.sin(t * 25) * 2;
    ctx.strokeStyle = cHex("#FFFF00");
    ctx.lineWidth = 2.5;
    const angles = [-Math.PI * 0.85, -Math.PI * 0.5, -Math.PI * 0.15, -Math.PI, 0];
    angles.forEach((a) => {
      ctx.beginPath();
      ctx.moveTo(bx + Math.cos(a) * 13, by + Math.sin(a) * 13);
      ctx.lineTo(bx + Math.cos(a) * (13 + rayLen), by + Math.sin(a) * (13 + rayLen));
      ctx.stroke();
    });
  }
}

// 12. Padrão Sensível (Idle)
function renderSensitiveIdle(ctx, t) {
  ctx.clearRect(0, 0, 256, 128);
  const { breathY, breathH, breathW, lookX, lookY, blinkFactor } = getNaturalIdleMotion(t, true);
  const w = 28 + breathW * 2 + (blinkFactor > 0.85 ? 3 : 0);
  const h = Math.max(3, (52 + breathH * 2) * (1 - blinkFactor));
  const cy = 74 + breathY + lookY;

  drawStandardEye(ctx, 88 + lookX, cy, w, h, 20, "#00E5FF", "#0091EA", h > 16, lookX, lookY);
  drawStandardEye(ctx, 168 + lookX, cy, w, h, 20, "#00E5FF", "#0091EA", h > 16, lookX, lookY);
  drawCheekBlush(ctx, 82 + lookX, cy + 26, 10, 5, "#FF6B8B");
  drawCheekBlush(ctx, 174 + lookX, cy + 26, 10, 5, "#FF6B8B");
  drawCatMouthW(ctx, 128 + lookX * 0.8, 104 + breathY * 0.8, "#FFFFFF");
}

// 10. Sensível Idle 1: Olhinhos Pidão ("Gato de Botas" / Puppy Eyes 🥺)
function renderSensitivePuppyEyes(ctx, t) {
  ctx.clearRect(0, 0, 256, 128);
  const swayX = Math.sin(t * 2.2) * 2.5;
  const shimX = Math.sin(t * 28) * 1.1;
  const shimY = Math.cos(t * 32) * 1.1;
  const lx = 88 + swayX;
  const rx = 168 + swayX;
  const cy = 72;
  const w = 34,
    h = 54,
    r = 17;

  [lx, rx].forEach((ex) => {
    if (!isOled()) {
      strokeRoundRect(ctx, ex - w / 2 - 2, cy - h / 2 - 2, w + 4, h + 4, r + 2, "#0091EA", 2);
    }
    fillRoundRect(ctx, ex - w / 2, cy - h / 2, w, h, r, cHex("#00E5FF"));
    fillRoundRect(ctx, ex - 12, cy - 18, 24, 36, 12, "#000000");
    ctx.fillStyle = "#FFFFFF";
    ctx.beginPath();
    ctx.arc(ex + 5 + shimX, cy - 8 + shimY, 5.2, 0, Math.PI * 2);
    ctx.arc(ex - 6 - shimX, cy + 7 - shimY, 3.0, 0, Math.PI * 2);
    ctx.arc(ex + 5, cy + 9 + shimY, 1.8, 0, Math.PI * 2);
    ctx.fill();
  });

  ctx.strokeStyle = cHex("#00E5FF");
  ctx.lineWidth = 3.5;
  ctx.lineCap = "round";
  ctx.beginPath();
  ctx.moveTo(lx - 15, cy - 28);
  ctx.quadraticCurveTo(lx, cy - 33, lx + 14, cy - 35);
  ctx.moveTo(rx - 14, cy - 35);
  ctx.quadraticCurveTo(rx, cy - 33, rx + 15, cy - 28);
  ctx.stroke();

  drawCheekBlush(ctx, lx - 6, cy + 28, 11, 6, "#FF6B8B");
  drawCheekBlush(ctx, rx + 6, cy + 28, 11, 6, "#FF6B8B");

  const mx = 128 + swayX * 0.8;
  const my = 105;
  ctx.strokeStyle = cHex("#FFFFFF");
  ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.moveTo(mx - 6, my + 2);
  ctx.quadraticCurveTo(mx, my - 3, mx + 6, my + 2);
  ctx.stroke();
}

// 11. Sensível Idle 2: Tímido / Vergonha Fofa (Shy Blush > < 😳)
function renderSensitiveShyBlush(ctx, t) {
  ctx.clearRect(0, 0, 256, 128);
  const shyWiggleX = Math.sin(t * 4.5) * 4.5;
  const sinkY = 5 + Math.sin(t * 2.2) * 1.5;
  const lx = 88 + shyWiggleX;
  const rx = 168 + shyWiggleX;
  const cy = 72 + sinkY;

  ctx.strokeStyle = cHex("#FF69B4");
  ctx.lineWidth = 4.5;
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  ctx.beginPath();
  ctx.moveTo(lx - 14, cy - 11);
  ctx.lineTo(lx + 12, cy);
  ctx.lineTo(lx - 14, cy + 11);
  ctx.moveTo(rx + 14, cy - 11);
  ctx.lineTo(rx - 12, cy);
  ctx.lineTo(rx + 14, cy + 11);
  ctx.stroke();

  const pulse = 1 + Math.sin(t * 6) * 0.12;
  drawCheekBlush(ctx, lx - 6, cy + 18, 14 * pulse, 7 * pulse, "#FF4081", true);
  drawCheekBlush(ctx, rx + 6, cy + 18, 14 * pulse, 7 * pulse, "#FF4081", true);

  const mx = 128 + shyWiggleX * 0.7;
  const my = 102 + sinkY;
  ctx.strokeStyle = cHex("#FF80AB");
  ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.moveTo(mx - 12, my);
  ctx.quadraticCurveTo(mx - 8, my + 4, mx - 4, my);
  ctx.quadraticCurveTo(mx, my - 4, mx + 4, my);
  ctx.quadraticCurveTo(mx + 8, my + 4, mx + 12, my);
  ctx.stroke();
}

// 12. Sensível Idle 3: Piscadela + Beijo Voador (Wink + Flying Kiss 😘)
function renderSensitiveWinkKiss(ctx, t) {
  ctx.clearRect(0, 0, 256, 128);
  const cycle = (t % 2.8) / 2.8;
  const isWinking = cycle > 0.12 && cycle < 0.85;
  const headTiltY = isWinking ? -3 : 0;
  const lx = 88;
  const rx = 168;
  const cy = 74 + headTiltY;

  drawStandardEye(ctx, lx, cy, 28, 52, 14, "#00E5FF", "#0091EA", true, 0, 0);

  if (isWinking) {
    ctx.strokeStyle = cHex("#FF69B4");
    ctx.lineWidth = 5;
    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.moveTo(rx - 15, cy + 4);
    ctx.quadraticCurveTo(rx, cy - 14, rx + 15, cy + 4);
    ctx.stroke();
  } else {
    drawStandardEye(ctx, rx, cy, 28, 52, 14, "#00E5FF", "#0091EA", true, 0, 0);
  }

  drawCheekBlush(ctx, lx - 6, cy + 25, 10, 5, "#FF6B8B");
  drawCheekBlush(ctx, rx + 6, cy + 25, 10, 5, "#FF6B8B");

  const mx = 128;
  const my = 102 + headTiltY;
  if (isWinking) {
    ctx.strokeStyle = cHex("#FF69B4");
    ctx.lineWidth = 3.5;
    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.arc(mx + 2, my - 3, 3.5, -Math.PI * 0.6, Math.PI * 0.5);
    ctx.arc(mx + 2, my + 3, 3.5, -Math.PI * 0.5, Math.PI * 0.6);
    ctx.stroke();
  } else {
    drawCatMouthW(ctx, mx, my, "#FFFFFF");
  }

  if (cycle > 0.22 && cycle < 0.92) {
    const kp = (cycle - 0.22) / 0.7;
    const hx = mx + 8 + kp * 55;
    const hy = my - kp * 45 + Math.sin(kp * Math.PI * 3) * 6;
    const scale = kp < 0.25 ? 0.4 + (kp / 0.25) * 1.1 : 1.5 - (kp - 0.25) * 0.7;
    drawSmallHeartParticle(ctx, hx, hy, "#FF1493", scale);
  }
}

// 13. Sensível Idle 4: Carente / Dengoso (Olhos Marejados + Fungadinha 🥹)
function renderSensitiveClingyTeary(ctx, t) {
  ctx.clearRect(0, 0, 256, 128);
  const cycle = (t % 3.0) / 3.0;
  let sniffY = 0;
  if (cycle > 0.45 && cycle < 0.55) sniffY = -4;
  else if (cycle > 0.6 && cycle < 0.7) sniffY = -5;

  const lx = 88,
    rx = 168;
  const cy = 76 + sniffY;
  const w = 30,
    h = 46,
    r = 14;

  [lx, rx].forEach((ex, idx) => {
    ctx.save();
    ctx.beginPath();
    ctx.roundRect(ex - w / 2, cy - h / 2, w, h, r);
    ctx.clip();

    ctx.fillStyle = cHex("#00E5FF");
    ctx.fillRect(ex - w / 2, cy - h / 2, w, h);

    fillRoundRect(ctx, ex - 9, cy - 12, 18, 24, 8, "#000000");

    const wavePhase = t * 8 + idx;
    ctx.fillStyle = cHex("#80D8FF");
    ctx.beginPath();
    ctx.moveTo(ex - w / 2, cy + 8 + Math.sin(wavePhase) * 2.5);
    ctx.quadraticCurveTo(
      ex,
      cy + 3 + Math.cos(wavePhase) * 2.5,
      ex + w / 2,
      cy + 8 - Math.sin(wavePhase) * 2.5
    );
    ctx.lineTo(ex + w / 2, cy + h / 2);
    ctx.lineTo(ex - w / 2, cy + h / 2);
    ctx.closePath();
    ctx.fill();

    ctx.fillStyle = "#FFFFFF";
    ctx.beginPath();
    ctx.arc(ex + 5, cy - 6, 4.0, 0, Math.PI * 2);
    ctx.arc(ex - 6, cy + 12, 2.2, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  });

  ctx.strokeStyle = cHex("#00B0FF");
  ctx.lineWidth = 4;
  ctx.lineCap = "round";
  ctx.beginPath();
  ctx.moveTo(lx - 16, cy - 22);
  ctx.lineTo(lx + 12, cy - 30);
  ctx.moveTo(rx - 12, cy - 30);
  ctx.lineTo(rx + 16, cy - 22);
  ctx.stroke();

  drawCheekBlush(ctx, lx - 6, cy + 25, 10, 5, "#FF6B8B");
  drawCheekBlush(ctx, rx + 6, cy + 25, 10, 5, "#FF6B8B");

  const mx = 128 + Math.sin(t * 25) * 0.8;
  const my = 105 + sniffY;
  ctx.strokeStyle = cHex("#80D8FF");
  ctx.lineWidth = 3.5;
  ctx.beginPath();
  ctx.moveTo(mx - 10, my + 4);
  ctx.quadraticCurveTo(mx, my - 4, mx + 10, my + 4);
  ctx.stroke();
}

// 14. Sensível Idle 5: Apaixonado nas Nuvens (Olhos de Coração Pulsantes 😍)
function renderSensitiveHeartEyes(ctx, t) {
  ctx.clearRect(0, 0, 256, 128);
  const pulseTime = t % 1.0;
  const lubDub = pulseTime < 0.18 || (pulseTime > 0.28 && pulseTime < 0.44);
  const swayX = Math.sin(t * 2.8) * 5;
  const swayY = Math.cos(t * 5.6) * 2.5;
  const lx = 88 + swayX;
  const rx = 168 + swayX;
  const cy = 72 + swayY;

  drawLargeHeartEye(ctx, lx, cy, lubDub);
  drawLargeHeartEye(ctx, rx, cy, lubDub);
  drawCheekBlush(ctx, lx - 6, cy + 25, 11, 5.5, "#FF69B4");
  drawCheekBlush(ctx, rx + 6, cy + 25, 11, 5.5, "#FF69B4");

  const mx = 128 + swayX * 0.8;
  const my = 102 + swayY * 0.8;
  ctx.strokeStyle = cHex("#FF69B4");
  ctx.lineWidth = 3.5;
  ctx.lineCap = "round";
  ctx.beginPath();
  ctx.arc(mx, my - 2, 9, 0.15 * Math.PI, 0.85 * Math.PI);
  ctx.stroke();

  for (let i = 0; i < 3; i++) {
    const p = (t * 0.65 + i * 0.33) % 1.0;
    drawSmallHeartParticle(ctx, 96 + i * 32 + Math.sin(p * 6 + i) * 6, 92 - p * 70, "#FF1493", 0.85);
  }
}

// 15. Sensível Idle 6: Maravilhado / Olhos Estrelados (Sparkle Eyes ✦ ✦ ✨)
function renderSensitiveStarryEyes(ctx, t) {
  ctx.clearRect(0, 0, 256, 128);
  const bounceY = -Math.abs(Math.sin(t * 5.5)) * 4;
  const lx = 88,
    rx = 168;
  const cy = 72 + bounceY;
  const w = 32,
    h = 52,
    r = 16;
  const starScale = 11 + Math.sin(t * 14) * 3.0;

  [lx, rx].forEach((ex) => {
    if (!isOled()) {
      strokeRoundRect(ctx, ex - w / 2 - 2, cy - h / 2 - 2, w + 4, h + 4, r + 2, "#0091EA", 2);
    }
    fillRoundRect(ctx, ex - w / 2, cy - h / 2, w, h, r, cHex("#00E5FF"));
    fillRoundRect(ctx, ex - 11, cy - 16, 22, 32, 10, isOled() ? "#000000" : "#01579B");
    drawFourPointStar(ctx, ex, cy, starScale, "#FFD700");
    drawFourPointStar(ctx, ex, cy, starScale * 0.45, "#FFFFFF");
  });

  const spk = Math.abs(Math.sin(t * 8));
  drawFourPointStar(ctx, 56, 46, 5 * spk, "#FFD700");
  drawFourPointStar(ctx, 200, 44, 6 * (1 - spk), "#FF80AB");

  drawCheekBlush(ctx, lx - 6, cy + 26, 11, 5.5, "#FF6B8B");
  drawCheekBlush(ctx, rx + 6, cy + 26, 11, 5.5, "#FF6B8B");

  const mx = 128;
  const my = 102 + bounceY * 0.7;
  ctx.fillStyle = cHex("#FF4081");
  ctx.beginPath();
  ctx.moveTo(mx - 8, my - 3);
  ctx.lineTo(mx + 8, my - 3);
  ctx.quadraticCurveTo(mx, my + 10, mx - 8, my - 3);
  ctx.closePath();
  ctx.fill();
}

// 19. Comendo (Nham Nham + Bochechas Infladas + Lambidinha 😋)
function renderEmotionEating(ctx, t) {
  ctx.clearRect(0, 0, 256, 128);
  const cycle = (t % 3.0) / 3.0;
  const isLicking = cycle >= 0.72;

  const chewPhase = Math.sin(t * 16);
  const biteOpen = !isLicking && chewPhase > 0.15;
  const chewBounceY = isLicking ? -2 : (biteOpen ? -3.5 : 3.0);

  const lx = 88, rx = 168, cy = 72 + chewBounceY;
  const arcR = biteOpen ? 13 : 16;

  [lx, rx].forEach((ex) => {
    if (!isOled()) {
      ctx.strokeStyle = "#FF6D00";
      ctx.lineWidth = 7;
      ctx.lineCap = "round";
      ctx.beginPath();
      ctx.arc(ex, cy + 6, arcR + 1, Math.PI, Math.PI * 2);
      ctx.stroke();
    }

    ctx.strokeStyle = cHex("#FFD600");
    ctx.lineWidth = 5;
    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.arc(ex, cy + 6, arcR, Math.PI, Math.PI * 2);
    ctx.stroke();
  });

  const cheekSide = Math.sin(t * 8) > 0 ? 1 : -1;
  const leftPuff = !isLicking && !biteOpen && cheekSide < 0 ? 1.45 : 1.0;
  const rightPuff = !isLicking && !biteOpen && cheekSide > 0 ? 1.45 : 1.0;
  drawCheekBlush(ctx, lx - 7, cy + 18, 11 * leftPuff, 5.5 * leftPuff, "#FF4081");
  drawCheekBlush(ctx, rx + 7, cy + 18, 11 * rightPuff, 5.5 * rightPuff, "#FF4081");

  const mx = 128, my = 100 + chewBounceY * 0.6;

  if (isLicking) {
    const lickP = (cycle - 0.72) / 0.28;
    const tongueAng = Math.sin(lickP * Math.PI) * 6;

    ctx.fillStyle = cHex("#FF5252");
    ctx.beginPath();
    ctx.ellipse(mx + 10, my + 3 - tongueAng * 0.4, 6, 4.5, -0.35, 0, Math.PI * 2);
    ctx.fill();

    ctx.strokeStyle = cHex("#FFD600");
    ctx.lineWidth = 3.5;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.beginPath();
    ctx.moveTo(mx - 12, my - 2);
    ctx.lineTo(mx - 6, my + 4);
    ctx.lineTo(mx, my - 1);
    ctx.lineTo(mx + 6, my + 4);
    ctx.lineTo(mx + 12, my - 2);
    ctx.stroke();

    drawFourPointStar(ctx, rx + 26, cy - 12, Math.sin(lickP * Math.PI) * 8, "#FFD700");
  } else if (biteOpen) {
    fillRoundRect(ctx, mx - 13, my - 6, 26, 16, 8, isOled() ? "#000000" : "#4A0E17");
    fillRoundRect(ctx, mx - 8, my + 2, 16, 7, 3.5, cHex("#FF5252"));
    strokeRoundRect(ctx, mx - 13, my - 6, 26, 16, 8, cHex("#FFD600"), 3);
  } else {
    ctx.strokeStyle = cHex("#FFD600");
    ctx.lineWidth = 4;
    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.moveTo(mx - 11, my + 1);
    ctx.quadraticCurveTo(mx - 5, my - 4, mx, my + 1);
    ctx.quadraticCurveTo(mx + 5, my + 6, mx + 11, my + 1);
    ctx.stroke();
  }

  if (!isLicking) {
    for (let i = 0; i < 4; i++) {
      const p = (t * 1.6 + i * 0.25) % 1.0;
      const dir = i % 2 === 0 ? -1 : 1;
      const fx = mx + dir * (10 + p * 24);
      const fy = my - 2 + p * 20 - Math.sin(p * Math.PI) * 8;
      ctx.fillStyle = cHex(i % 2 === 0 ? "#FFD700" : "#FFA000");
      ctx.beginPath();
      ctx.arc(fx, fy, 2.2, 0, Math.PI * 2);
      ctx.fill();
    }
  }
}

// 20. Brincando / Carinho (Festa & Pulinho Lateral 🎮🎉)
function renderEmotionPlaying(ctx, t) {
  ctx.clearRect(0, 0, 256, 128);
  const cycle = (t % 2.8) / 2.8;
  const hopPhase = t * 7.5;
  const swayX = Math.sin(hopPhase * 0.5) * 9.0;
  const bounceY = -Math.abs(Math.sin(hopPhase)) * 7.5;

  const lx = 88 + swayX;
  const rx = 168 + swayX;
  const cy = 74 + bounceY;

  const isExcitedSquint = cycle > 0.3 && cycle < 0.65;

  if (isExcitedSquint) {
    if (!isOled()) {
      ctx.strokeStyle = "#FF8F00";
      ctx.lineWidth = 7;
      ctx.lineCap = "round";
      ctx.lineJoin = "round";
      ctx.beginPath();
      ctx.moveTo(lx - 14, cy - 10);
      ctx.lineTo(lx + 11, cy);
      ctx.lineTo(lx - 14, cy + 10);
      ctx.moveTo(rx + 14, cy - 10);
      ctx.lineTo(rx - 11, cy);
      ctx.lineTo(rx + 14, cy + 10);
      ctx.stroke();
    }

    ctx.strokeStyle = cHex("#FFD600");
    ctx.lineWidth = 4.5;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.beginPath();
    ctx.moveTo(lx - 14, cy - 10);
    ctx.lineTo(lx + 11, cy);
    ctx.lineTo(lx - 14, cy + 10);
    ctx.moveTo(rx + 14, cy - 10);
    ctx.lineTo(rx - 11, cy);
    ctx.lineTo(rx + 14, cy + 10);
    ctx.stroke();
  } else {
    [lx, rx].forEach((ex) => {
      if (!isOled()) {
        ctx.strokeStyle = "#FF8F00";
        ctx.lineWidth = 7;
        ctx.lineCap = "round";
        ctx.beginPath();
        ctx.arc(ex, cy + 5, 14, Math.PI, Math.PI * 2);
        ctx.stroke();
      }

      ctx.strokeStyle = cHex("#FFD600");
      ctx.lineWidth = 4.5;
      ctx.lineCap = "round";
      ctx.beginPath();
      ctx.arc(ex, cy + 5, 14, Math.PI, Math.PI * 2);
      ctx.stroke();
    });
  }

  ctx.strokeStyle = cHex("#FFD600");
  ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.moveTo(lx - 12, cy - 18);
  ctx.quadraticCurveTo(lx, cy - 25, lx + 12, cy - 18);
  ctx.moveTo(rx - 12, cy - 18);
  ctx.quadraticCurveTo(rx, cy - 25, rx + 12, cy - 18);
  ctx.stroke();

  drawCheekBlush(ctx, lx - 5, cy + 18, 11, 5.5, "#FF4081");
  drawCheekBlush(ctx, rx + 5, cy + 18, 11, 5.5, "#FF4081");

  const mx = 128 + swayX * 0.85;
  const my = 100 + bounceY * 0.75;
  ctx.fillStyle = cHex("#FF4081");
  ctx.beginPath();
  ctx.moveTo(mx - 12, my - 2);
  ctx.lineTo(mx - 5, my + 2);
  ctx.lineTo(mx, my - 2);
  ctx.lineTo(mx + 5, my + 2);
  ctx.lineTo(mx + 12, my - 2);
  ctx.quadraticCurveTo(mx, my + 15, mx - 12, my - 2);
  ctx.closePath();
  ctx.fill();

  ctx.strokeStyle = "#FFFFFF";
  ctx.lineWidth = 3;
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  ctx.beginPath();
  ctx.moveTo(mx - 12, my - 2);
  ctx.lineTo(mx - 5, my + 2);
  ctx.lineTo(mx, my - 2);
  ctx.lineTo(mx + 5, my + 2);
  ctx.lineTo(mx + 12, my - 2);
  ctx.stroke();

  for (let i = 0; i < 4; i++) {
    const p = (t * 0.8 + i * 0.25) % 1.0;
    const px = 54 + i * 48 + Math.sin(p * 6 + i) * 6;
    const py = 92 - p * 74;
    if (i % 2 === 0) {
      drawSmallHeartParticle(ctx, px, py, "#FF1493", 0.95);
    } else {
      drawFourPointStar(ctx, px, py, 6.5 * (1 - p * 0.3), "#00E5FF");
    }
  }
}

// 21. Curando (Gulp! -> Revitalização Esmeralda 💊💚✨)
function renderEmotionHealing(ctx, t) {
  ctx.clearRect(0, 0, 256, 128);
  const cycle = (t % 3.0) / 3.0;
  const isTakingPill = cycle < 0.26;

  if (isTakingPill) {
    const p = cycle / 0.26;
    const gulpY = Math.sin(p * Math.PI) * 4;
    const lx = 88, rx = 168, cy = 76 + gulpY;

    ctx.strokeStyle = cHex("#00E676");
    ctx.lineWidth = 4.5;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.beginPath();
    ctx.moveTo(lx - 13, cy - 9);
    ctx.lineTo(lx + 11, cy);
    ctx.lineTo(lx - 13, cy + 9);
    ctx.moveTo(rx + 13, cy - 9);
    ctx.lineTo(rx - 11, cy);
    ctx.lineTo(rx + 13, cy + 9);
    ctx.stroke();

    if (p < 0.75) {
      const pillY = 76 + (p / 0.75) * 24;
      fillRoundRect(ctx, 120, pillY - 4, 8, 8, [4, 0, 0, 4], cHex("#FF1744"));
      fillRoundRect(ctx, 128, pillY - 4, 8, 8, [0, 4, 4, 0], "#FFFFFF");
      fillRoundRect(ctx, 122, 98, 12, 10, 5, "#FFFFFF");
    } else {
      ctx.strokeStyle = "#FFFFFF";
      ctx.lineWidth = 3.5;
      ctx.beginPath();
      ctx.moveTo(120, 104 + gulpY);
      ctx.lineTo(136, 104 + gulpY);
      ctx.stroke();
    }
  } else {
    const hp = (cycle - 0.26) / 0.74;
    const floatY = -Math.sin(hp * Math.PI) * 5;
    const lx = 88, rx = 168, cy = 74 + floatY;
    const w = 26, h = 50, r = 13;

    [lx, rx].forEach((ex) => {
      if (!isOled()) {
        strokeRoundRect(ctx, ex - w / 2 - 2, cy - h / 2 - 2, w + 4, h + 4, r + 2, "#00B0FF", 2);
      }
      fillRoundRect(ctx, ex - w / 2, cy - h / 2, w, h, r, cHex("#00E676"));
      fillRoundRect(ctx, ex - 7, cy - 14, 14, 28, 7, isOled() ? "#000000" : "#00331A");

      drawFourPointStar(ctx, ex + 5, cy - 10, 6.5 + Math.sin(t * 18) * 1.5, "#FFFFFF");
      ctx.fillStyle = "#FFFFFF";
      ctx.beginPath();
      ctx.arc(ex - 5, cy + 9, 2.5, 0, Math.PI * 2);
      ctx.fill();
    });

    drawCheekBlush(ctx, lx - 6, cy + 26, 10, 5, "#FF6B8B");
    drawCheekBlush(ctx, rx + 6, cy + 26, 10, 5, "#FF6B8B");

    ctx.strokeStyle = "#FFFFFF";
    ctx.lineWidth = 3.5;
    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.moveTo(116, 101 + floatY);
    ctx.quadraticCurveTo(128, 111 + floatY, 140, 101 + floatY);
    ctx.stroke();

    for (let i = 0; i < 5; i++) {
      const p = (hp * 1.3 + i * 0.2) % 1.0;
      const px = 48 + i * 40 + Math.sin(p * 5 + i) * 5;
      const py = 108 - p * 86;
      ctx.strokeStyle = cHex(i % 2 === 0 ? "#00E676" : "#69F0AE");
      ctx.lineWidth = 3.5;
      ctx.lineCap = "round";
      ctx.beginPath();
      ctx.moveTo(px, py - 5);
      ctx.lineTo(px, py + 5);
      ctx.moveTo(px - 5, py);
      ctx.lineTo(px + 5, py);
      ctx.stroke();
    }
  }
}

// 19. Zangado / Bravo
function renderEmotionAngry(ctx, t) {
  ctx.clearRect(0, 0, 256, 128);
  const breathFactor = Math.sin(t * 3.2);
  const breathY = -breathFactor * 4.5;
  const breathH = breathFactor * 4.5;

  const blinkCycle = t % 3.0;
  const blinkFactor = blinkCycle > 2.75 ? Math.sin(((blinkCycle - 2.75) / 0.25) * Math.PI) : 0;

  const cy = 80 + breathY;
  const w = 24;
  const h = Math.max(3, (32 + breathH) * (1 - blinkFactor));

  drawStandardEye(ctx, 88, cy, w, h, 6, "#FF1744", "#D50000", blinkFactor < 0.6, 0, 0);
  drawStandardEye(ctx, 168, cy, w, h, 6, "#FF1744", "#D50000", blinkFactor < 0.6, 0, 0);

  const topY = cy - h / 2;
  ctx.strokeStyle = cHex("#FF5722");
  ctx.lineWidth = 5;
  ctx.lineCap = "round";
  ctx.beginPath();
  if (blinkFactor < 0.85) {
    ctx.moveTo(88 - 15, topY - 3);
    ctx.lineTo(88 + 15, topY + 3);
    ctx.moveTo(168 - 15, topY + 3);
    ctx.lineTo(168 + 15, topY - 3);
  } else {
    ctx.moveTo(88 - 15, cy);
    ctx.lineTo(88 + 15, cy);
    ctx.moveTo(168 - 15, cy);
    ctx.lineTo(168 + 15, cy);
  }
  ctx.stroke();

  ctx.strokeStyle = cHex("#FF0000");
  ctx.lineWidth = 5;
  ctx.beginPath();
  ctx.moveTo(68, 46 + breathY);
  ctx.lineTo(104, 58 + breathY);
  ctx.moveTo(152, 58 + breathY);
  ctx.lineTo(188, 46 + breathY);
  ctx.stroke();

  ctx.strokeStyle = cHex("#FF1744");
  ctx.lineWidth = 4;
  ctx.beginPath();
  ctx.moveTo(116, 104 + breathY * 0.7);
  ctx.lineTo(140, 104 + breathY * 0.7);
  ctx.stroke();
}

// 20. Triste / Chorando
function renderEmotionCrying(ctx, t) {
  ctx.clearRect(0, 0, 256, 128);
  const breathY = -Math.sin(t * 2.0) * 2.5;
  const cy = 80 + breathY;
  const w = 24;
  const h = 30;

  drawStandardEye(ctx, 88, cy, w, h, 6, "#00B0FF", "#01579B", true, 0, 0);
  drawStandardEye(ctx, 168, cy, w, h, 6, "#00B0FF", "#01579B", true, 0, 0);

  const topY = cy - h / 2;
  ctx.strokeStyle = cHex("#01579B");
  ctx.lineWidth = 4;
  ctx.beginPath();
  ctx.moveTo(88 - 15, topY);
  ctx.lineTo(88 + 15, topY);
  ctx.moveTo(168 - 15, topY);
  ctx.lineTo(168 + 15, topY);
  ctx.stroke();

  ctx.strokeStyle = cHex("#0080FF");
  ctx.lineWidth = 4;
  ctx.lineCap = "round";
  ctx.beginPath();
  ctx.moveTo(72, 58 + breathY);
  ctx.lineTo(104, 46 + breathY);
  ctx.moveTo(152, 46 + breathY);
  ctx.lineTo(184, 58 + breathY);
  ctx.stroke();

  ctx.strokeStyle = cHex("#80D8FF");
  ctx.lineWidth = 4;
  ctx.beginPath();
  ctx.moveTo(116, 108 + breathY * 0.7);
  ctx.lineTo(128, 102 + breathY * 0.7);
  ctx.lineTo(140, 108 + breathY * 0.7);
  ctx.stroke();

  for (let i = 0; i < 2; i++) {
    const pL = (t * 0.9 + i * 0.5) % 1.0;
    const pR = (t * 0.9 + i * 0.5 + 0.25) % 1.0;
    const drawTear = (tx, ty) => {
      ctx.fillStyle = cHex("#00B0FF");
      ctx.beginPath();
      ctx.arc(tx, ty, 3.8, 0, Math.PI * 2);
      ctx.moveTo(tx - 3, ty);
      ctx.lineTo(tx + 3, ty);
      ctx.lineTo(tx, ty - 6);
      ctx.closePath();
      ctx.fill();
    };
    drawTear(72 - pL * 4, 86 + pL * 36);
    drawTear(184 + pR * 4, 86 + pR * 36);
  }
}

// 21. Surpreso / Susto
function renderEmotionSurprised(ctx, t) {
  ctx.clearRect(0, 0, 256, 128);
  const jitter = Math.sin(t * 25) * 0.8;
  const cy = 70;

  drawStandardEye(ctx, 88 + jitter, cy, 32, 64, 20, "#FFFF00", "#FFD600", true, 0, 0);
  drawStandardEye(ctx, 168 + jitter, cy, 32, 64, 20, "#FFFF00", "#FFD600", true, 0, 0);
  fillRoundRect(ctx, 124 + jitter, 98, 8, 12, 4, cHex("#FFFF00"));
}

// 22. Tonto / Chacoalhado
function renderEmotionDizzy(ctx, t) {
  ctx.clearRect(0, 0, 256, 128);
  const tremorX = Math.sin(t * 50) * 3;
  const tremorY = Math.cos(t * 40) * 2;
  const rotAngle = t * 6.5;

  const drawDizzyCross = (cx, cy, angle) => {
    const r = 18;
    const dx1 = r * Math.cos(angle);
    const dy1 = r * Math.sin(angle);
    const dx2 = -r * Math.sin(angle);
    const dy2 = r * Math.cos(angle);

    ctx.strokeStyle = cHex("#FFEA00");
    ctx.lineWidth = 5;
    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.moveTo(cx - dx1, cy - dy1);
    ctx.lineTo(cx + dx1, cy + dy1);
    ctx.moveTo(cx - dx2, cy - dy2);
    ctx.lineTo(cx + dx2, cy + dy2);
    ctx.stroke();

    ctx.fillStyle = "#FFFFFF";
    ctx.beginPath();
    ctx.arc(cx, cy, 3, 0, Math.PI * 2);
    ctx.fill();
  };

  drawDizzyCross(88 + tremorX, 74 + tremorY, rotAngle);
  drawDizzyCross(168 + tremorX, 74 + tremorY, -rotAngle);

  const starAngle = t * 3.8;
  for (let s = 0; s < 3; s++) {
    const a = starAngle + (s * (Math.PI * 2)) / 3;
    const sx = 128 + Math.cos(a) * 40;
    const sy = 20 + Math.sin(a) * 10;
    const sr = 5 + Math.sin(a) * 1.6;
    const col = cHex(Math.sin(a) > 0 ? "#FFD700" : "#FFA000");

    ctx.strokeStyle = col;
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    ctx.moveTo(sx, sy - sr);
    ctx.lineTo(sx, sy + sr);
    ctx.moveTo(sx - sr, sy);
    ctx.lineTo(sx + sr, sy);
    ctx.stroke();
  }

  const my = 104 + tremorY;
  ctx.strokeStyle = cHex("#FFEA00");
  ctx.lineWidth = 4;
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  ctx.beginPath();
  ctx.moveTo(116 + tremorX, my);
  ctx.lineTo(124 + tremorX, my + 8);
  ctx.lineTo(132 + tremorX, my - 6);
  ctx.lineTo(140 + tremorX, my);
  ctx.stroke();
}

// 23. Com Frio
function renderEmotionCold(ctx, t) {
  ctx.clearRect(0, 0, 256, 128);
  const shiverX = (Math.floor(t * 28) % 2 === 0 ? 1 : -1) * 2.5;
  const cy = 74;

  drawStandardEye(ctx, 88 + shiverX, cy, 28, 40, 8, "#80D8FF", "#00B0FF", true, 0, 0);
  drawStandardEye(ctx, 168 + shiverX, cy, 28, 40, 8, "#80D8FF", "#00B0FF", true, 0, 0);

  const tm = Math.floor(t * 20) % 2 === 0 ? 3.5 : -3.5;
  const my = 104;
  ctx.strokeStyle = cHex("#00FFFF");
  ctx.lineWidth = 3.5;
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  ctx.beginPath();
  ctx.moveTo(108 + shiverX, my + tm);
  ctx.lineTo(120 + shiverX, my - tm);
  ctx.lineTo(132 + shiverX, my + tm);
  ctx.lineTo(144 + shiverX, my - tm);
  ctx.stroke();
}

// 24. Com Calor / Constrangido
function renderEmotionHot(ctx, t) {
  ctx.clearRect(0, 0, 256, 128);
  const breathY = -Math.sin(t * 3.0) * 3;
  const cy = 74 + breathY;

  drawStandardEye(ctx, 88, cy, 24, 48, 12, "#FF5252", "#D50000", true, 0, 0);
  drawStandardEye(ctx, 168, cy, 24, 48, 12, "#FF5252", "#D50000", true, 0, 0);
  drawCheekBlush(ctx, 82, cy + 26, 11, 6, "#FF1744");
  drawCheekBlush(ctx, 174, cy + 26, 11, 6, "#FF1744");
  drawCatMouthW(ctx, 128, 104 + breathY * 0.8, "#FF5252");

  for (let i = 0; i < 2; i++) {
    const p = (t * 0.8 + i * 0.5) % 1.0;
    const sx = i === 0 ? 32 : 224;
    const sy = 14 + p * 85;
    ctx.fillStyle = cHex("#80D8FF");
    ctx.beginPath();
    ctx.arc(sx, sy, 3.5, 0, Math.PI * 2);
    ctx.moveTo(sx - 3, sy);
    ctx.lineTo(sx + 3, sy);
    ctx.lineTo(sx, sy - 6);
    ctx.closePath();
    ctx.fill();
  }
}

// 25. Dormindo
function renderEmotionSleeping(ctx, t) {
  ctx.clearRect(0, 0, 256, 128);
  const breathY = -Math.sin(t * 1.5) * 4.0;
  const cy = 74 + breathY;

  ctx.strokeStyle = cHex("#7C4DFF");
  ctx.lineWidth = 4;
  ctx.lineCap = "round";
  ctx.beginPath();
  ctx.arc(88, cy - 2, 16, 0, Math.PI, false);
  ctx.stroke();
  ctx.beginPath();
  ctx.arc(168, cy - 2, 16, 0, Math.PI, false);
  ctx.stroke();

  fillRoundRect(ctx, 124, 100 + breathY * 0.8, 8, 8, 3, cHex("#B388FF"));

  for (let i = 0; i < 3; i++) {
    const p = (t * 0.45 + i * 0.33) % 1.0;
    const zx = 136 + p * 35 + Math.sin(p * 5 + i) * 4;
    const zy = 94 - p * 70;
    ctx.strokeStyle = cHex("#B388FF");
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(zx - 4, zy - 4);
    ctx.lineTo(zx + 4, zy - 4);
    ctx.lineTo(zx - 4, zy + 4);
    ctx.lineTo(zx + 4, zy + 4);
    ctx.stroke();
  }
}

// 26. Ouvindo Comando de Voz (Apenas Ondinhas Laterais de Áudio - sem caixas sob o relógio)
function renderListeningSoundWavesOnly(ctx, t) {
  const wavePhase = Math.floor(t / 0.18) % 3;
  const earCol = cHex("#00FFFF");
  ctx.save();
  ctx.strokeStyle = earCol;
  ctx.lineCap = "round";

  const drawEarSide = (ex, isLeft) => {
    const startDeg = isLeft ? Math.PI * 0.5 : -Math.PI * 0.5;
    const endDeg = isLeft ? Math.PI * 1.5 : Math.PI * 0.5;
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.arc(ex, 74, 10, startDeg, endDeg, false);
    ctx.stroke();
    ctx.lineWidth = 1.8;
    ctx.beginPath();
    ctx.arc(ex, 74, 5, startDeg, endDeg, false);
    ctx.stroke();

    for (let w = 0; w <= wavePhase; w++) {
      ctx.beginPath();
      ctx.arc(ex, 74, 15 + w * 6, startDeg + 0.3, endDeg - 0.3, false);
      ctx.stroke();
    }
  };
  drawEarSide(36, true);
  drawEarSide(220, false);
  ctx.restore();
}

function renderEmotionListeningHud(ctx, t) {
  if (typeof renderSarcasticIdle === "function") {
    renderSarcasticIdle(ctx, t);
  } else {
    renderBasicIdle(ctx, t);
  }
  renderListeningSoundWavesOnly(ctx, t);
}

// 27. Alarme Despertador Tocando
function renderEmotionAlarmClock(ctx, t) {
  ctx.clearRect(0, 0, 256, 128);
  const ms = Math.floor(t * 1000);
  const cx = 128;
  const cy = 62;
  const vibX = ms % 80 < 40 ? -3 : 3;
  const vibY = ms % 60 < 30 ? -2 : 2;
  const hammerX = ms % 60 < 30 ? -6 : 6;

  ctx.strokeStyle = cHex("#9E9E9E");
  ctx.lineWidth = 5;
  ctx.lineCap = "round";
  ctx.beginPath();
  ctx.moveTo(cx - 24 + vibX, cy + 30 + vibY);
  ctx.lineTo(cx - 38 + vibX, cy + 48 + vibY);
  ctx.moveTo(cx + 24 + vibX, cy + 30 + vibY);
  ctx.lineTo(cx + 38 + vibX, cy + 48 + vibY);
  ctx.stroke();

  ctx.strokeStyle = cHex("#757575");
  ctx.lineWidth = 4;
  ctx.beginPath();
  ctx.moveTo(cx + vibX, cy - 34 + vibY);
  ctx.lineTo(cx + hammerX + vibX, cy - 46 + vibY);
  ctx.stroke();

  ctx.fillStyle = cHex("#FBC02D");
  ctx.beginPath();
  ctx.arc(cx - 32 + vibX, cy - 30 + vibY, 14, 0, Math.PI * 2);
  ctx.arc(cx + 32 + vibX, cy - 30 + vibY, 14, 0, Math.PI * 2);
  ctx.fill();

  ctx.strokeStyle = cHex("#FFEB3B");
  ctx.lineWidth = 2.5;
  ctx.beginPath();
  ctx.arc(cx - 42 + vibX, cy - 32 + vibY, 16, Math.PI * 0.7, Math.PI * 1.4);
  ctx.stroke();
  ctx.beginPath();
  ctx.arc(cx + 42 + vibX, cy - 32 + vibY, 16, -Math.PI * 0.4, Math.PI * 0.3);
  ctx.stroke();

  ctx.fillStyle = cHex("#E53935");
  ctx.beginPath();
  ctx.arc(cx + vibX, cy + vibY, 37, 0, Math.PI * 2);
  ctx.fill();

  ctx.fillStyle = isOled() ? "#000000" : "#FFFFFF";
  ctx.beginPath();
  ctx.arc(cx + vibX, cy + vibY, 30, 0, Math.PI * 2);
  ctx.fill();

  const handCol = isOled() ? "#FFFFFF" : "#212121";
  ctx.strokeStyle = handCol;
  ctx.lineWidth = 3.5;
  ctx.beginPath();
  ctx.moveTo(cx + vibX, cy + vibY);
  ctx.lineTo(cx - 10 + vibX, cy - 12 + vibY);
  ctx.moveTo(cx + vibX, cy + vibY);
  ctx.lineTo(cx + 14 + vibX, cy - 14 + vibY);
  ctx.stroke();

  const sAngle = ((ms % 1500) / 1500) * Math.PI * 2;
  ctx.strokeStyle = cHex("#E53935");
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(cx + vibX, cy + vibY);
  ctx.lineTo(cx + vibX + Math.sin(sAngle) * 21, cy + vibY - Math.cos(sAngle) * 21);
  ctx.stroke();
}

// 34. Ovo Cósmico Chocando / Incubação 🥚⚡
function renderCosmicEgg(ctx, t) {
  ctx.clearRect(0, 0, 256, 128);
  const cycle = (t % 3.6) / 3.6;
  const stage = cycle < 0.25 ? 0 : cycle < 0.55 ? 1 : cycle < 0.85 ? 2 : 3;

  const pulse = 1.0 + Math.sin(t * 3.5) * 0.05;
  const wobble =
    stage === 3
      ? Math.random() < 0.4
        ? (Math.random() - 0.5) * 5
        : 0
      : stage === 2
      ? Math.random() < 0.25
        ? (Math.random() - 0.5) * 2.5
        : 0
      : 0;

  const cx = 128 + wobble;
  const cy = 48;
  const ew = 24 * pulse;
  const eh = 30 * pulse;

  if (!isOled()) {
    const glowGrad = ctx.createRadialGradient(cx, cy, 10, cx, cy, 45);
    glowGrad.addColorStop(0, "rgba(0, 229, 255, 0.28)");
    glowGrad.addColorStop(0.6, "rgba(179, 136, 255, 0.12)");
    glowGrad.addColorStop(1, "rgba(0, 0, 0, 0)");
    ctx.fillStyle = glowGrad;
    ctx.beginPath();
    ctx.arc(cx, cy, 45, 0, Math.PI * 2);
    ctx.fill();
  }

  ctx.save();
  ctx.beginPath();
  ctx.moveTo(cx, cy - eh);
  ctx.bezierCurveTo(cx + ew * 1.05, cy - eh * 0.7, cx + ew * 1.35, cy + eh * 0.7, cx, cy + eh * 0.95);
  ctx.bezierCurveTo(cx - ew * 1.35, cy + eh * 0.7, cx - ew * 1.05, cy - eh * 0.7, cx, cy - eh);
  ctx.closePath();

  if (isOled()) {
    ctx.fillStyle = "#FFFFFF";
    ctx.fill();
  } else {
    const eggGrad = ctx.createLinearGradient(cx - ew, cy - eh, cx + ew, cy + eh);
    eggGrad.addColorStop(0, "#E0F7FA");
    eggGrad.addColorStop(0.35, "#80DEEA");
    eggGrad.addColorStop(0.75, "#0097A7");
    eggGrad.addColorStop(1, "#006064");
    ctx.fillStyle = eggGrad;
    ctx.fill();

    ctx.strokeStyle = "#00E5FF";
    ctx.lineWidth = 2.5;
    ctx.stroke();
  }

  ctx.strokeStyle = isOled() ? "#000000" : "rgba(255, 255, 255, 0.65)";
  ctx.lineWidth = 2.5;
  ctx.beginPath();
  ctx.arc(cx - ew * 0.45, cy - eh * 0.35, ew * 0.45, Math.PI * 0.9, Math.PI * 1.6);
  ctx.stroke();

  if (stage >= 1) {
    ctx.strokeStyle = cHex("#FFFF00", "#000000");
    ctx.lineWidth = 2.2;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.beginPath();
    ctx.moveTo(cx - 3, cy - eh + 8);
    ctx.lineTo(cx + 4, cy - eh + 16);
    ctx.lineTo(cx - 2, cy - eh + 24);
    ctx.lineTo(cx + 5, cy - eh + 32);
    ctx.stroke();
  }
  if (stage >= 2) {
    ctx.strokeStyle = cHex("#00FFFF", "#000000");
    ctx.lineWidth = 2.2;
    ctx.beginPath();
    ctx.moveTo(cx - 2, cy - eh + 24);
    ctx.lineTo(cx - 12, cy - eh + 28);
    ctx.lineTo(cx - 9, cy - eh + 38);
    ctx.moveTo(cx + 5, cy - eh + 32);
    ctx.lineTo(cx - 4, cy - eh + 42);
    ctx.lineTo(cx + 2, cy - eh + 50);
    ctx.stroke();
  }
  if (stage >= 3) {
    ctx.strokeStyle = cHex("#FFFFFF", "#000000");
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    ctx.moveTo(cx + 4, cy - eh + 16);
    ctx.lineTo(cx + 14, cy - eh + 20);
    ctx.lineTo(cx + 10, cy - eh + 28);
    ctx.moveTo(cx - 4, cy - eh + 42);
    ctx.lineTo(cx - 16, cy - eh + 45);
    ctx.stroke();

    for (let i = 0; i < 4; i++) {
      const spkP = (t * 2.2 + i * 0.25) % 1.0;
      const sx = cx + (i % 2 === 0 ? -1 : 1) * (8 + spkP * 28);
      const sy = cy + (i > 1 ? -1 : 1) * (10 + spkP * 24);
      drawFourPointStar(ctx, sx, sy, 4.5 * (1 - spkP), cHex("#FFD600", "#FFFFFF"));
    }
  }
  ctx.restore();

  ctx.fillStyle = cHex("#FFFFFF");
  ctx.font = "bold 11px system-ui, sans-serif";
  ctx.textAlign = "center";
  const statusText =
    stage === 0 ? "OVO MISTERIOSO" : stage === 3 ? "QUASE NASCENDO!" : "CHOCANDO...";
  ctx.fillText(statusText, 128, 92);

  const bx = 48,
    by = 98,
    bw = 160,
    bh = 7;
  fillRoundRect(ctx, bx, by, bw, bh, 3.5, cHex("#151926", "#000000"));
  strokeRoundRect(ctx, bx, by, bw, bh, 3.5, cHex("#283048", "#FFFFFF"), 1.5);

  const progP = cycle;
  const fillW = Math.max(6, bw * progP);
  if (isOled()) {
    fillRoundRect(ctx, bx + 1, by + 1, fillW - 2, bh - 2, 2.5, "#FFFFFF");
  } else {
    const barGrad = ctx.createLinearGradient(bx, by, bx + fillW, by);
    barGrad.addColorStop(0, "#00E5FF");
    barGrad.addColorStop(1, "#FFD600");
    fillRoundRect(ctx, bx + 1, by + 1, fillW - 2, bh - 2, 2.5, barGrad);
  }

  const secRem = Math.max(0, Math.floor((1.0 - cycle) * 180));
  const m = Math.floor(secRem / 60);
  const s = secRem % 60;
  const timeStr = `${m < 10 ? "0" : ""}${m}:${s < 10 ? "0" : ""}${s}`;
  ctx.fillStyle = cHex("#94A3B8", "#FFFFFF");
  ctx.font = "10px monospace";
  ctx.fillText(`TEMPO: ${timeStr}`, 128, 120);
}

// ============================================================================
// LOOP PRINCIPAL DE ANIMAÇÃO (60 FPS)
// ============================================================================

function animateAllFacesLoop(now) {
  const dt = (now - facesLastStamp) / 1000;
  facesLastStamp = now;

  const pane = document.getElementById("tab-faces");
  if (pane && pane.style.display !== "none") {
    facesAccTime += dt * facesSpeedMultiplier;

    FACES_CATALOG.forEach((item) => {
      if (facesCurrentFilter === "all" || item.category === facesCurrentFilter) {
        const ctx = facesCanvasMap[item.id];
        if (ctx) {
          try {
            item.render(ctx, facesAccTime);
          } catch (err) {
            console.error(`Erro ao renderizar carinha ${item.id}:`, err);
          }
        }
      }
    });
  }

  requestAnimationFrame(animateAllFacesLoop);
}

// Aliases para compatibilidade global
if (typeof renderSensitiveStarry === "undefined" && typeof renderSensitiveStarryEyes === "function") {
  window.renderSensitiveStarry = renderSensitiveStarryEyes;
}
if (typeof renderSensitiveCurious === "undefined" && typeof renderSensitivePuppyEyes === "function") {
  window.renderSensitiveCurious = renderSensitivePuppyEyes;
}
if (typeof renderSensitiveWarmLove === "undefined" && typeof renderSensitiveWinkKiss === "function") {
  window.renderSensitiveWarmLove = renderSensitiveWinkKiss;
}
if (typeof renderSensitiveSleepyGentle === "undefined" && typeof renderSensitiveShyBlush === "function") {
  window.renderSensitiveSleepyGentle = renderSensitiveShyBlush;
}
if (typeof renderBasicBlinkHeart === "undefined" && typeof renderBasicWink === "function") {
  window.renderBasicBlinkHeart = renderBasicWink;
}
if (typeof renderBasicLookingSide === "undefined" && typeof renderBasicCurious === "function") {
  window.renderBasicLookingSide = renderBasicCurious;
}
if (typeof renderBasicHappy === "undefined" && typeof renderBasicLaugh === "function") {
  window.renderBasicHappy = renderBasicLaugh;
}
if (typeof renderBasicTalking === "undefined" && typeof renderBasicWhistle === "function") {
  window.renderBasicTalking = renderBasicWhistle;
}
if (typeof renderEmotionAlarm === "undefined" && typeof renderEmotionAlarmClock === "function") {
  window.renderEmotionAlarm = renderEmotionAlarmClock;
}
