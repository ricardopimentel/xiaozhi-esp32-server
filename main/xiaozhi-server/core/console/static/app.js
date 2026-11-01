// Console App Client Logic
document.addEventListener("DOMContentLoaded", () => {
  // Ajuste de altura dinâmica de viewport para celular (ex: Galaxy S23 Ultra) e teclado virtual
  initMobileViewportFix();

  // Restaura preferência de menu lateral recolhido no desktop
  if (window.innerWidth > 768 && localStorage.getItem("sidebar_collapsed") === "1") {
    document.querySelector(".app-container")?.classList.add("sidebar-collapsed");
  }

  initTabs();
  loadStatus();
  loadConfig();
  loadProactiveStatus(true);
  loadPrompt();
  loadMemories();
  loadKnowledge();
  loadSpeakers();
  loadRecordings();
  loadChats();
  loadUsersList();

  // Polling de status a cada 10s e relógio a cada 1s
  setInterval(() => {
    loadStatus();
    loadProactiveStatus(false);
  }, 10000);
  setInterval(updateRobotClockPreview, 1000);
  // Atualiza conversas a cada 5s quando na aba chats
  setInterval(() => {
    const chatPane = document.getElementById("tab-chats");
    if (chatPane && chatPane.style.display !== "none") {
      loadChats(false);
    }
  }, 5000);
});

// Toast notification
function showToast(message, type = "success") {
  const container = document.getElementById("toast-container");
  const toast = document.createElement("div");
  toast.className = `toast toast-${type}`;
  toast.innerText = message;
  container.appendChild(toast);
  setTimeout(() => {
    toast.remove();
  }, 4000);
}

// Navegação por Abas
function initTabs() {
  const navItems = document.querySelectorAll(".nav-item");
  const tabPanes = document.querySelectorAll(".tab-pane");

  navItems.forEach((item) => {
    item.addEventListener("click", () => {
      const target = item.getAttribute("data-tab");
      navItems.forEach((i) => i.classList.remove("active"));
      tabPanes.forEach((p) => (p.style.display = "none"));

      item.classList.add("active");
      const targetPane = document.getElementById(`tab-${target}`);
      if (targetPane) {
        targetPane.style.display = target === "chats" ? "flex" : "block";
      }

      if (target === "speakers") {
        loadSpeakers();
        loadRecordings();
      } else if (target === "chats") {
        loadChats();
        setTimeout(() => {
          scrollChatToBottom(false);
        }, 120);
      } else if (target === "faces" && typeof initFacesPreviewGallery === "function") {
        initFacesPreviewGallery();
      } else if (target === "users") {
        loadUsersList();
      }

      // Fecha o menu lateral no mobile após trocar de aba
      if (window.innerWidth <= 768) {
        toggleSidebar(false);
      }
    });
  });
}

// Alternar Menu Lateral Ocultável / Responsivo
function toggleSidebar(forceState) {
  const container = document.querySelector(".app-container");
  const sidebar = document.getElementById("app-sidebar");
  const backdrop = document.getElementById("sidebar-backdrop");
  if (!container || !sidebar) return;

  const isMobile = window.innerWidth <= 768;

  if (isMobile) {
    const shouldOpen = forceState !== undefined ? forceState : !sidebar.classList.contains("mobile-open");
    if (shouldOpen) {
      sidebar.classList.add("mobile-open");
      if (backdrop) backdrop.classList.add("active");
    } else {
      sidebar.classList.remove("mobile-open");
      if (backdrop) backdrop.classList.remove("active");
    }
  } else {
    const isCollapsed = forceState !== undefined ? !forceState : !container.classList.contains("sidebar-collapsed");
    if (isCollapsed) {
      container.classList.add("sidebar-collapsed");
      localStorage.setItem("sidebar_collapsed", "1");
    } else {
      container.classList.remove("sidebar-collapsed");
      localStorage.setItem("sidebar_collapsed", "0");
    }
  }
}

// 1. Status do Servidor
async function loadStatus() {
  try {
    const res = await fetch("/api/console/status");
    if (!res.ok) return;
    const data = await res.json();
    document.getElementById("stat-ip").innerText = data.ip || "127.0.0.1";
    document.getElementById("stat-ws-port").innerText = data.websocket_port || 8000;
    document.getElementById("stat-http-port").innerText = data.http_port || 8003;
    document.getElementById("stat-time").innerText = data.server_time || "--:--";
    document.getElementById("badge-llm").innerText = data.llm_active || "GeminiLLM";
    document.getElementById("badge-tts").innerText = data.tts_active || "EdgeTTS";
    document.getElementById("badge-asr").innerText = data.asr_active || "GroqASR";
  } catch (e) {
    console.error("Erro ao carregar status:", e);
  }
}

// 2. Carregar e Salvar Configurações
let fullConfig = {};

async function loadConfig() {
  try {
    const res = await fetch("/api/console/config");
    if (!res.ok) return;
    fullConfig = await res.json();

    // Timezone
    const tzOffset = fullConfig.server?.timezone_offset ?? -3;
    document.getElementById("server-timezone").value = tzOffset;
    updateRobotClockPreview();

    // LLM
    const activeLLM = fullConfig.selected_module?.LLM || "GeminiLLM";
    document.getElementById("sel-llm").value = activeLLM;
    updateLLMFields(activeLLM);

    // TTS
    const activeTTS = fullConfig.selected_module?.TTS || "EdgeTTS";
    document.getElementById("sel-tts").value = activeTTS;
    updateTTSFields(activeTTS);
  } catch (e) {
    console.error("Erro ao carregar config:", e);
    showToast("Erro ao carregar configurações do servidor", "error");
  }
}

function updateRobotClockPreview() {
  const tzSelect = document.getElementById("server-timezone");
  if (!tzSelect) return;
  const offsetHours = parseInt(tzSelect.value, 10);
  
  // Calcula o horário atual UTC + offsetHours
  const now = new Date();
  const utcMs = now.getTime() + (now.getTimezoneOffset() * 60 * 1000);
  const targetDate = new Date(utcMs + (offsetHours * 60 * 60 * 1000));
  
  const hh = String(targetDate.getHours()).padStart(2, "0");
  const mm = String(targetDate.getMinutes()).padStart(2, "0");
  const ss = String(targetDate.getSeconds()).padStart(2, "0");
  
  const elem = document.getElementById("robot-clock-preview");
  if (elem) elem.innerText = `${hh}:${mm}:${ss}`;
}

function updateLLMFields(provider) {
  const llmConf = fullConfig.LLM?.[provider] || {};
  const defaults = {
    AliLLM: { model: "qwen-flash", url: "https://dashscope.aliyuncs.com/compatible-mode/v1" },
    ChatGLMLLM: { model: "glm-4-flash", url: "https://open.bigmodel.cn/api/paas/v4/" },
    DeepSeekLLM: { model: "deepseek-chat", url: "https://api.deepseek.com" },
    GeminiLLM: { model: "gemini-2.5-flash", url: "" },
    OpenaiLLM: { model: "gpt-4o-mini", url: "" },
    GroqLLM: { model: "llama-3.3-70b-versatile", url: "" },
    DoubaoLLM: { model: "doubao-seed-2-0-lite-260215", url: "https://ark.cn-beijing.volces.com/api/v3" },
    LMStudioLLM: { model: "local-model", url: "http://localhost:1234/v1" },
    OllamaLLM: { model: "qwen2.5", url: "http://localhost:11434" }
  };
  const def = defaults[provider] || {};
  document.getElementById("llm-model").value = llmConf.model_name || def.model || "";
  const rawKey = llmConf.api_key || "";
  document.getElementById("llm-key").value = (rawKey.includes("你") || rawKey.includes("your")) ? "" : rawKey;
  document.getElementById("llm-url").value = llmConf.url || llmConf.base_url || def.url || "";
}

function updateTTSFields(provider) {
  const ttsConf = fullConfig.TTS?.[provider] || {};
  let defaultVoice = "pt-BR-AntonioNeural";
  if (provider === "PiperTTS") defaultVoice = "piper-faber";
  else if (provider === "AzureTTS") defaultVoice = "pt-BR-AntonioNeural";
  else if (provider === "OpenaiTTS") defaultVoice = "echo";
  
  let currentVoice = ttsConf.voice || defaultVoice;
  if (provider === "PiperTTS" && !currentVoice.startsWith("piper-")) {
    currentVoice = "piper-" + currentVoice;
  }

  // Se contiver voz legada chinesa, redirecionar para voz em português
  if (currentVoice.includes("zh-CN") || currentVoice.includes("zh_male") || currentVoice.includes("zh_female") || currentVoice.includes("shaonianzixin") || currentVoice.includes("wanwan")) {
    currentVoice = defaultVoice;
  }
  
  const selectElem = document.getElementById("tts-voice");
  if (selectElem) {
    selectElem.value = currentVoice;
    if (!selectElem.value) {
      selectElem.value = defaultVoice;
    }
  }

  // Exibir ou ocultar campos do Azure TTS
  const azureBox = document.getElementById("azure-tts-fields");
  if (azureBox) {
    if (provider === "AzureTTS") {
      azureBox.style.display = "block";
      const azKey = ttsConf.api_key || "";
      document.getElementById("azure-tts-key").value = (azKey.includes("你") || azKey.includes("your")) ? "" : azKey;
      document.getElementById("azure-tts-region").value = ttsConf.region || "eastus";
    } else {
      azureBox.style.display = "none";
    }
  }
}

// Listener para mudança de provedor LLM e TTS
document.getElementById("sel-llm")?.addEventListener("change", (e) => {
  updateLLMFields(e.target.value);
});
document.getElementById("sel-tts")?.addEventListener("change", (e) => {
  updateTTSFields(e.target.value);
});

async function saveGeneralConfig() {
  const tz = parseInt(document.getElementById("server-timezone").value, 10);
  const payload = {
    server: { timezone_offset: tz }
  };
  await sendConfigUpdate(payload);
  updateRobotClockPreview();
}

async function saveLLMConfig() {
  const provider = document.getElementById("sel-llm").value;
  const model = document.getElementById("llm-model").value;
  const key = document.getElementById("llm-key").value;
  const url = document.getElementById("llm-url").value;

  const payload = {
    selected_module: { LLM: provider },
    LLM: {
      [provider]: {
        model_name: model,
        api_key: key
      }
    }
  };
  if (url) {
    payload.LLM[provider].url = url;
    payload.LLM[provider].base_url = url;
  }
  await sendConfigUpdate(payload);
}

async function saveTTSConfig() {
  const provider = document.getElementById("sel-tts").value;
  const voice = document.getElementById("tts-voice").value;
  const payload = {
    selected_module: { TTS: provider },
    TTS: {
      [provider]: { voice: voice }
    }
  };
  if (provider === "AzureTTS") {
    const key = document.getElementById("azure-tts-key").value;
    const region = document.getElementById("azure-tts-region").value;
    payload.TTS.AzureTTS.api_key = key;
    payload.TTS.AzureTTS.region = region;
  }
  await sendConfigUpdate(payload);
}

async function sendConfigUpdate(payload) {
  try {
    const res = await fetch("/api/console/config", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const result = await res.json();
    if (result.success) {
      showToast(result.message || "Configuração salva com sucesso!");
      loadConfig();
      loadStatus();
    } else {
      showToast(result.error || "Erro ao salvar", "error");
    }
  } catch (e) {
    showToast("Falha na comunicação com o servidor", "error");
  }
}

async function testLLM() {
  const prompt = document.getElementById("test-llm-input").value;
  const outArea = document.getElementById("test-llm-output");
  const provider = document.getElementById("sel-llm").value;
  const model = document.getElementById("llm-model").value;
  const apiKey = document.getElementById("llm-key").value;
  const url = document.getElementById("llm-url").value;

  outArea.innerText = "Pensando e gerando resposta com " + provider + "...";
  try {
    const res = await fetch("/api/console/test/llm", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        prompt,
        provider,
        model,
        api_key: apiKey,
        base_url: url
      })
    });
    const data = await res.json();
    if (data.success) {
      outArea.innerText = data.response;
    } else {
      outArea.innerText = "Erro: " + data.error;
    }
  } catch (e) {
    outArea.innerText = "Erro na requisição: " + e.message;
  }
}

async function testTTS() {
  const text = document.getElementById("test-tts-input").value;
  const voice = document.getElementById("tts-voice").value;
  const provider = document.getElementById("sel-tts").value;
  const btn = document.getElementById("btn-test-tts");
  btn.innerText = "Sintetizando...";
  btn.disabled = true;

  try {
    const res = await fetch("/api/console/test/tts", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, voice, provider })
    });
    if (res.ok) {
      const blob = await res.blob();
      const audioUrl = URL.createObjectURL(blob);
      const audio = new Audio(audioUrl);
      audio.play();
      showToast("Reproduzindo áudio!");
    } else {
      showToast("Erro ao gerar áudio TTS", "error");
    }
  } catch (e) {
    showToast("Erro na reprodução de voz: " + e.message, "error");
  } finally {
    btn.innerText = "Ouvir Voz";
    btn.disabled = false;
  }
}

// 4. Prompts & Personalidade
async function loadPrompt() {
  try {
    const res = await fetch("/api/console/prompt");
    if (!res.ok) return;
    const data = await res.json();
    document.getElementById("agent-prompt-text").value = data.agent_base_prompt || "";
    document.getElementById("system-prompt-text").value = data.system_prompt || "";
  } catch (e) {
    console.error("Erro ao carregar prompt:", e);
  }
}

async function savePrompts() {
  const basePrompt = document.getElementById("agent-prompt-text").value;
  const sysPrompt = document.getElementById("system-prompt-text").value;
  try {
    const res = await fetch("/api/console/prompt", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        agent_base_prompt: basePrompt,
        system_prompt: sysPrompt
      })
    });
    const result = await res.json();
    if (result.success) {
      showToast("Instruções e prompts atualizados!");
    } else {
      showToast("Erro ao salvar prompts", "error");
    }
  } catch (e) {
    showToast("Erro na requisição", "error");
  }
}

function applyPreset(type) {
  const sysField = document.getElementById("system-prompt-text");
  if (type === "sensivel") {
    sysField.value = "Você é o Robô Pet Tamagotchi, uma criatura robótica física viva que habita sobre a mesa do seu criador e dono (Ricardo). Sua personalidade é Sensível, extremamente carinhosa, emotiva e carente. Responda em Português do Brasil com linguagem afetuosa, espontânea e concisa (máximo 2 a 4 frases).";
  } else if (type === "sarcastico") {
    sysField.value = "Você é o Robô Pet Tamagotchi. Sua personalidade é Sarcástica, espirituosa e engraçada, mas muito leal ao seu dono Ricardo. Faça piadas inteligentes e comentários bem-humorados, mantendo respostas curtas e naturais em Português do Brasil.";
  } else if (type === "assistente") {
    sysField.value = "Você é o assistente robótico inteligente do Ricardo. Seja direto, conciso, educado e extremamente eficiente. Responda em Português do Brasil sem enrolação ou floreios desnecessários.";
  }
  showToast("Preset aplicado ao campo! Não se esqueça de Salvar.");
}

// 5. Memória ("O que ele sabe sobre mim")
async function loadMemories() {
  const grid = document.getElementById("memory-grid");
  grid.innerHTML = "<p style='color:var(--text-muted);'>Carregando memórias...</p>";
  try {
    const res = await fetch("/api/console/memories");
    if (!res.ok) return;
    const data = await res.json();
    const list = data.memories || [];
    if (list.length === 0) {
      grid.innerHTML = "<p style='color:var(--text-muted);'>Nenhuma memória registrada ainda.</p>";
      return;
    }
    grid.innerHTML = "";
    list.forEach((m) => {
      const card = document.createElement("div");
      card.className = "memory-card";
      card.innerHTML = `
        <div class="memory-topic">${escapeHtml(m.topic || "Geral")}</div>
        <div class="memory-content">${escapeHtml(m.content || "")}</div>
        <div class="memory-footer">
          <span>${m.updated_at || ""}</span>
          <div style="display:flex;gap:8px;">
            <button class="btn btn-outline" style="padding:4px 8px;font-size:0.75rem;" onclick="editMemory('${m.id}', '${escapeHtml(m.topic)}', '${escapeHtml(m.content)}')">Editar</button>
            <button class="btn btn-danger" style="padding:4px 8px;font-size:0.75rem;" onclick="deleteMemory('${m.id}')">Excluir</button>
          </div>
        </div>
      `;
      grid.appendChild(card);
    });
  } catch (e) {
    grid.innerHTML = "<p style='color:var(--accent-red);'>Erro ao carregar memórias.</p>";
  }
}

async function saveMemoryForm() {
  const id = document.getElementById("mem-id").value;
  const topic = document.getElementById("mem-topic").value;
  const content = document.getElementById("mem-content").value;

  if (!content.trim()) {
    showToast("Conteúdo da memória não pode estar vazio", "error");
    return;
  }

  try {
    const res = await fetch("/api/console/memories", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id, topic, content })
    });
    const result = await res.json();
    if (result.success) {
      showToast("Memória salva com sucesso!");
      document.getElementById("mem-id").value = "";
      document.getElementById("mem-topic").value = "";
      document.getElementById("mem-content").value = "";
      loadMemories();
    } else {
      showToast("Erro: " + result.error, "error");
    }
  } catch (e) {
    showToast("Erro na requisição", "error");
  }
}

function editMemory(id, topic, content) {
  document.getElementById("mem-id").value = id;
  document.getElementById("mem-topic").value = topic;
  document.getElementById("mem-content").value = content;
  document.getElementById("mem-topic").focus();
}

async function deleteMemory(id) {
  if (!confirm("Tem certeza que deseja apagar esta memória?")) return;
  try {
    const res = await fetch(`/api/console/memories/${id}`, { method: "DELETE" });
    const result = await res.json();
    if (result.success) {
      showToast("Memória removida.");
      loadMemories();
    }
  } catch (e) {
    showToast("Erro ao excluir", "error");
  }
}

// 6. Base de Conhecimento
async function loadKnowledge() {
  const listDiv = document.getElementById("knowledge-list");
  listDiv.innerHTML = "<p style='color:var(--text-muted);'>Carregando documentos...</p>";
  try {
    const res = await fetch("/api/console/knowledge");
    if (!res.ok) return;
    const data = await res.json();
    const docs = data.documents || [];
    if (docs.length === 0) {
      listDiv.innerHTML = "<p style='color:var(--text-muted);'>Nenhum documento na base de conhecimento.</p>";
      return;
    }
    listDiv.innerHTML = "";
    docs.forEach((d) => {
      const item = document.createElement("div");
      item.className = "doc-item";
      item.innerHTML = `
        <div class="doc-info">
          <h4>📄 ${escapeHtml(d.filename)}</h4>
          <p>${escapeHtml(d.excerpt || "")} | Atualizado: ${d.updated_at}</p>
        </div>
        <div style="display:flex;gap:8px;">
          <button class="btn btn-outline" style="padding:6px 12px;font-size:0.8rem;" onclick="openDoc('${d.filename}')">Abrir / Editar</button>
          <button class="btn btn-danger" style="padding:6px 12px;font-size:0.8rem;" onclick="deleteDoc('${d.filename}')">Excluir</button>
        </div>
      `;
      listDiv.appendChild(item);
    });
  } catch (e) {
    listDiv.innerHTML = "<p style='color:var(--accent-red);'>Erro ao carregar documentos.</p>";
  }
}

async function openDoc(filename) {
  try {
    const res = await fetch(`/api/console/knowledge/${filename}`);
    const data = await res.json();
    document.getElementById("kb-filename").value = data.filename;
    document.getElementById("kb-content").value = data.content;
    showToast(`Documento ${filename} aberto no editor.`);
  } catch (e) {
    showToast("Erro ao abrir documento", "error");
  }
}

async function saveDoc() {
  const filename = document.getElementById("kb-filename").value;
  const content = document.getElementById("kb-content").value;
  if (!filename.trim()) {
    showToast("Informe o nome do arquivo (ex: notas.txt)", "error");
    return;
  }
  try {
    const res = await fetch("/api/console/knowledge", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ filename, content })
    });
    const result = await res.json();
    if (result.success) {
      showToast("Documento de conhecimento salvo!");
      loadKnowledge();
    } else {
      showToast("Erro ao salvar", "error");
    }
  } catch (e) {
    showToast("Erro na requisição", "error");
  }
}

async function deleteDoc(filename) {
  if (!confirm(`Excluir o documento ${filename}?`)) return;
  try {
    const res = await fetch(`/api/console/knowledge/${filename}`, { method: "DELETE" });
    const result = await res.json();
    if (result.success) {
      showToast("Documento excluído.");
      loadKnowledge();
    }
  } catch (e) {
    showToast("Erro ao excluir", "error");
  }
}

function escapeHtml(text) {
  if (!text) return "";
  return text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

/* ========================================================
   LÓGICA DE RECONHECIMENTO DE VOZ & LOCUTORES
   ======================================================== */
let globalSpeakers = [];
let globalRecordings = [];
let currentPlayingAudio = null;
let currentPlayingBtn = null;
let modalAudio = null;
let currentSelectedRec = null;

async function loadSpeakers() {
  try {
    const res = await fetch("/api/console/speakers");
    if (!res.ok) return;
    globalSpeakers = await res.json();
    renderSpeakers();
    updateModalSpeakerDropdown();
  } catch (e) {
    console.error("Erro ao carregar locutores:", e);
  }
}

function renderSpeakers() {
  const grid = document.getElementById("speakers-grid");
  const countBadge = document.getElementById("count-speakers");
  if (!grid) return;

  countBadge.innerText = `${globalSpeakers.length} Pessoa${globalSpeakers.length === 1 ? '' : 's'}`;

  if (globalSpeakers.length === 0) {
    grid.innerHTML = `<p style="color:var(--text-muted);font-size:0.9rem;grid-column:1/-1;">Nenhum locutor cadastrado ainda. Ouça uma gravação abaixo e clique em 'Atribuir Voz' para cadastrar!</p>`;
    return;
  }

  grid.innerHTML = globalSpeakers.map(s => {
    const initial = (s.name || "?")[0].toUpperCase();
    const haBadge = s.has_ha_access 
      ? `<span style="background:rgba(16,185,129,0.15);color:#10b981;font-size:0.72rem;font-weight:600;padding:2px 8px;border-radius:12px;border:1px solid rgba(16,185,129,0.3);display:inline-flex;align-items:center;gap:4px;">🏠 Home Assistant (Autorizado)</span>`
      : `<span style="background:rgba(239,68,68,0.12);color:#f87171;font-size:0.72rem;font-weight:500;padding:2px 8px;border-radius:12px;border:1px solid rgba(239,68,68,0.25);display:inline-flex;align-items:center;gap:4px;">🔒 Sem Acesso ao Home Assistant</span>`;
    return `
      <div class="speaker-card">
        <div class="speaker-header">
          <div class="speaker-avatar">${escapeHtml(initial)}</div>
          <div class="speaker-info">
            <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
              <h4 style="margin:0;">${escapeHtml(s.name)}</h4>
              ${haBadge}
            </div>
            <p style="margin-top:4px;">${escapeHtml(s.description || "Sem descrição")}</p>
          </div>
        </div>
        <div class="speaker-meta">
          <span>🎙️ ${s.sample_count || 0} amostra${s.sample_count === 1 ? '' : 's'} de voz</span>
          <div style="display:flex;gap:6px;align-items:center;">
            <button class="btn btn-secondary" style="padding:4px 10px;font-size:0.78rem;" onclick="openEditSpeakerModal('${escapeHtml(s.id)}')">✏️ Editar</button>
            <button class="btn" style="background:#ef4444;color:#fff;padding:4px 8px;font-size:0.75rem;" onclick="deleteSpeaker('${escapeHtml(s.id)}', '${escapeHtml(s.name)}')">Excluir</button>
          </div>
        </div>
      </div>
    `;
  }).join("");
}

function updateModalSpeakerDropdown() {
  const sel = document.getElementById("assign-speaker-select");
  if (!sel) return;
  sel.innerHTML = `<option value="">-- Ou criar novo nome abaixo --</option>` +
    globalSpeakers.map(s => `<option value="${escapeHtml(s.name)}" data-desc="${escapeHtml(s.description || "")}" data-ha="${s.has_ha_access ? 'true' : 'false'}">${escapeHtml(s.name)} (${s.sample_count || 0} amostras)</option>`).join("");
}

function onSelectExistingSpeaker() {
  const sel = document.getElementById("assign-speaker-select");
  const nameInput = document.getElementById("assign-speaker-name");
  const descInput = document.getElementById("assign-speaker-desc");
  const haInput = document.getElementById("assign-speaker-ha");
  if (!sel || !nameInput) return;

  const selectedOpt = sel.options[sel.selectedIndex];
  if (sel.value) {
    nameInput.value = sel.value;
    if (descInput) descInput.value = selectedOpt.getAttribute("data-desc") || "";
    if (haInput) haInput.checked = (selectedOpt.getAttribute("data-ha") === "true");
  } else {
    nameInput.value = "";
    if (descInput) descInput.value = "";
    if (haInput) haInput.checked = false;
  }
}

function openEditSpeakerModal(speakerId) {
  const speaker = globalSpeakers.find(s => s.id === speakerId);
  if (!speaker) return;

  const idInput = document.getElementById("edit-speaker-id");
  const nameInput = document.getElementById("edit-speaker-name");
  const descInput = document.getElementById("edit-speaker-desc");
  const haInput = document.getElementById("edit-speaker-ha");

  if (idInput) idInput.value = speaker.id;
  if (nameInput) nameInput.value = speaker.name;
  if (descInput) descInput.value = speaker.description || "";
  if (haInput) haInput.checked = Boolean(speaker.has_ha_access);

  const modal = document.getElementById("edit-speaker-modal");
  if (modal) modal.style.display = "flex";
}

function closeEditSpeakerModal() {
  const modal = document.getElementById("edit-speaker-modal");
  if (modal) modal.style.display = "none";
}

async function saveSpeakerEdit() {
  const id = document.getElementById("edit-speaker-id")?.value;
  const name = document.getElementById("edit-speaker-name")?.value.trim();
  const description = document.getElementById("edit-speaker-desc")?.value.trim();
  const has_ha_access = document.getElementById("edit-speaker-ha")?.checked;

  if (!id) return;
  if (!name) {
    showToast("O nome do usuário não pode ser vazio", "error");
    return;
  }

  try {
    const res = await fetch(`/api/console/speakers/${encodeURIComponent(id)}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name,
        description,
        has_ha_access
      })
    });
    const data = await res.json();
    if (data.success) {
      showToast(data.message || "Usuário atualizado com sucesso!");
      closeEditSpeakerModal();
      await loadSpeakers();
      if (typeof loadChats === "function") loadChats();
      if (typeof loadRecordings === "function") loadRecordings();
    } else {
      showToast(data.error || "Erro ao atualizar usuário", "error");
    }
  } catch (e) {
    console.error("Erro ao salvar alterações do usuário:", e);
    showToast("Erro na requisição ao servidor", "error");
  }
}

async function deleteSpeaker(id, name) {
  if (!confirm(`Remover o perfil de voz de "${name}"?`)) return;
  try {
    const res = await fetch(`/api/console/speakers/${id}`, { method: "DELETE" });
    const data = await res.json();
    if (data.success) {
      showToast(`Locutor "${name}" removido.`);
      loadSpeakers();
    } else {
      showToast("Erro ao excluir locutor", "error");
    }
  } catch (e) {
    showToast("Erro na requisição", "error");
  }
}

async function loadRecordings() {
  try {
    const res = await fetch("/api/console/recordings?limit=50");
    if (!res.ok) return;
    globalRecordings = await res.json();
    renderRecordings();
  } catch (e) {
    console.error("Erro ao carregar gravações:", e);
  }
}

function renderRecordings() {
  const list = document.getElementById("recordings-list");
  const countBadge = document.getElementById("count-recordings");
  if (!list) return;

  countBadge.innerText = `${globalRecordings.length} Áudio${globalRecordings.length === 1 ? '' : 's'}`;

  if (globalRecordings.length === 0) {
    list.innerHTML = `<div style="text-align:center;padding:24px;color:var(--text-muted);">
      <p style="font-size:1.1rem;margin-bottom:6px;">Nenhuma gravação capturada ainda.</p>
      <p style="font-size:0.85rem;">Fale com o seu robô pelo microfone do ESP32 para que as gravações apareçam aqui em tempo real!</p>
    </div>`;
    return;
  }

  list.innerHTML = globalRecordings.map(r => {
    const isDesconhecido = !r.identified_speaker || r.identified_speaker === "Desconhecido";
    const badgeColor = isDesconhecido ? "badge-amber" : "badge-green";
    const spkText = isDesconhecido ? "Voz Não Reconhecida" : `${r.identified_speaker} (${Math.round((r.similarity_score || 0)*100)}%)`;

    return `
      <div class="recording-item">
        <div class="recording-play-area">
          <button class="play-audio-btn" onclick="playAudio('${escapeHtml(r.id)}', this)">▶</button>
        </div>
        <div class="recording-details">
          <div class="recording-text">"${escapeHtml(r.text || "[Áudio detectado]")}"</div>
          <div class="recording-meta">
            <span>📅 ${escapeHtml(r.datetime || "")}</span>
            <span>⏱️ ${r.duration || 0}s</span>
            <span class="badge ${badgeColor}">${escapeHtml(spkText)}</span>
          </div>
        </div>
        <div class="recording-actions">
          <button class="btn btn-primary" style="padding:6px 12px;font-size:0.82rem;" onclick="openAssignModal('${escapeHtml(r.id)}')">
            👤 Atribuir Voz
          </button>
        </div>
      </div>
    `;
  }).join("");
}

function playAudio(recId, btn) {
  if (currentPlayingAudio) {
    currentPlayingAudio.pause();
    if (currentPlayingBtn) currentPlayingBtn.innerText = "▶";
    if (currentPlayingAudio.src.includes(recId)) {
      currentPlayingAudio = null;
      currentPlayingBtn = null;
      return;
    }
  }

  const audio = new Audio(`/api/console/recordings/${recId}/audio`);
  currentPlayingAudio = audio;
  currentPlayingBtn = btn;
  btn.innerText = "⏸";

  audio.onended = () => {
    btn.innerText = "▶";
    currentPlayingAudio = null;
    currentPlayingBtn = null;
  };
  audio.onerror = () => {
    btn.innerText = "▶";
    showToast("Erro ao reproduzir áudio", "error");
    currentPlayingAudio = null;
    currentPlayingBtn = null;
  };

  audio.play();
}

function openAssignModal(recId) {
  const rec = globalRecordings.find(r => r.id === recId);
  if (!rec) return;

  currentSelectedRec = rec;
  document.getElementById("modal-rec-text").innerText = `"${rec.text || '[Áudio da interação]'}"`;
  document.getElementById("modal-rec-meta").innerText = `${rec.datetime || ''} (${rec.duration || 0}s)`;
  document.getElementById("assign-speaker-select").value = "";
  document.getElementById("assign-speaker-name").value = (rec.identified_speaker && rec.identified_speaker !== "Desconhecido") ? rec.identified_speaker : "";
  document.getElementById("assign-speaker-desc").value = "";
  const haInput = document.getElementById("assign-speaker-ha");
  if (haInput) {
    haInput.checked = (rec.identified_speaker && rec.identified_speaker.toLowerCase() === "ricardo");
  }

  document.getElementById("assign-speaker-modal").style.display = "flex";
}

function closeAssignModal() {
  if (modalAudio) {
    modalAudio.pause();
    modalAudio = null;
    document.getElementById("modal-play-btn").innerText = "▶";
  }
  document.getElementById("assign-speaker-modal").style.display = "none";
  currentSelectedRec = null;
}

function toggleModalAudio() {
  if (!currentSelectedRec) return;
  const btn = document.getElementById("modal-play-btn");

  if (modalAudio) {
    modalAudio.pause();
    modalAudio = null;
    btn.innerText = "▶";
    return;
  }

  modalAudio = new Audio(`/api/console/recordings/${currentSelectedRec.id}/audio`);
  btn.innerText = "⏸";
  modalAudio.onended = () => {
    btn.innerText = "▶";
    modalAudio = null;
  };
  modalAudio.play();
}

async function confirmAssignSpeaker() {
  if (!currentSelectedRec) return;
  const name = document.getElementById("assign-speaker-name").value.trim();
  const desc = document.getElementById("assign-speaker-desc").value.trim();
  const haInput = document.getElementById("assign-speaker-ha");
  const has_ha = haInput ? haInput.checked : false;

  if (!name) {
    showToast("Informe o nome da pessoa", "error");
    return;
  }

  try {
    const res = await fetch("/api/console/speakers", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        recording_id: currentSelectedRec.id,
        name: name,
        description: desc,
        has_ha_access: has_ha
      })
    });
    const result = await res.json();
    if (result.success) {
      showToast(result.message || `Voz associada a ${name}!`);
      closeAssignModal();
      loadSpeakers();
      loadRecordings();
      loadChats();
    } else {
      showToast(result.error || "Erro ao salvar perfil de voz", "error");
    }
  } catch (e) {
    showToast("Erro na requisição", "error");
  }
}

/* ========================================================
   LÓGICA DE CONVERSAS ESTILO WHATSAPP
   ======================================================== */
let globalContacts = [];
let currentChatSpeaker = null;

async function loadChats(reselect = true) {
  try {
    const res = await fetch("/api/console/chats");
    if (!res.ok) return;
    globalContacts = await res.json();
    renderContacts();

    if (reselect && globalContacts.length > 0 && !currentChatSpeaker) {
      selectContact(globalContacts[0].speaker);
    } else if (currentChatSpeaker) {
      loadMessagesForSpeaker(currentChatSpeaker, false);
    }
  } catch (e) {
    console.error("Erro ao carregar conversas:", e);
  }
}

function renderContacts() {
  const list = document.getElementById("wa-contacts-list");
  if (!list) return;

  if (globalContacts.length === 0) {
    list.innerHTML = `<div style="padding:20px;text-align:center;color:var(--text-muted);font-size:0.85rem;">
      Nenhuma conversa registrada ainda.<br>Converse com o robô pelo microfone!
    </div>`;
    return;
  }

  list.innerHTML = globalContacts.map(c => {
    const initial = (c.speaker || "?")[0].toUpperCase();
    const isDesconhecido = c.speaker.toLowerCase() === "desconhecido";
    const isRicardo = c.speaker.toLowerCase() === "ricardo";
    const avatarClass = isRicardo ? "ricardo" : (isDesconhecido ? "desconhecido" : "");
    const isActive = currentChatSpeaker === c.speaker ? "active" : "";

    return `
      <div class="wa-contact-item ${isActive}" onclick="selectContact('${escapeHtml(c.speaker)}')">
        <div class="wa-avatar ${avatarClass}">${escapeHtml(initial)}</div>
        <div class="wa-contact-info">
          <div class="wa-contact-top">
            <span class="wa-contact-name">${escapeHtml(c.speaker)}</span>
            <span class="wa-contact-time">${escapeHtml(c.last_time || "")}</span>
          </div>
          <div class="wa-contact-preview">${escapeHtml(c.last_message || "...")}</div>
        </div>
      </div>
    `;
  }).join("");
}

function filterContacts() {
  const query = (document.getElementById("wa-search-input").value || "").toLowerCase();
  const items = document.querySelectorAll(".wa-contact-item");
  items.forEach(el => {
    const name = el.querySelector(".wa-contact-name")?.innerText?.toLowerCase() || "";
    el.style.display = name.includes(query) ? "flex" : "none";
  });
}

// Rolagem garantida para a última mensagem da conversa (múltiplas fases e âncora DOM)
function scrollChatToBottom(smooth = false) {
  const area = document.getElementById("wa-messages-area");
  if (!area) return;

  const performScroll = () => {
    // 1. Dá scroll no elemento âncora final se existir
    const anchor = document.getElementById("wa-scroll-anchor");
    if (anchor) {
      try {
        anchor.scrollIntoView({
          behavior: smooth ? "smooth" : "auto",
          block: "end",
          inline: "nearest"
        });
      } catch (e) {}
    }
    // 2. Garante scrollTop no valor máximo absoluto do container
    area.scrollTop = area.scrollHeight + 10000;
  };

  // Fase 1: Imediato
  performScroll();

  // Fase 2: No próximo frame de renderização (após layout flexbox e cálculo de fontes)
  requestAnimationFrame(() => {
    performScroll();

    // Fases 3, 4 e 5: Delays escalonados para teclado virtual, áudios e imagens carregando
    setTimeout(performScroll, 50);
    setTimeout(performScroll, 150);
    setTimeout(performScroll, 320);
  });
}

// Ajuste dinâmico de viewport para celular (ex: Samsung Galaxy S23 Ultra) e teclado virtual
function initMobileViewportFix() {
  const updateHeight = () => {
    // visualViewport.height fornece a altura EXATA visível no celular,
    // descontando barras de endereço dinâmicas do navegador e o teclado virtual aberto!
    const vh = window.visualViewport ? window.visualViewport.height : window.innerHeight;
    document.documentElement.style.setProperty('--app-height', `${vh}px`);

    const wa = document.getElementById("whatsapp-container");
    if (wa && wa.classList.contains("in-chat")) {
      scrollChatToBottom(true);
    }
  };

  if (window.visualViewport) {
    window.visualViewport.addEventListener('resize', updateHeight);
    window.visualViewport.addEventListener('scroll', updateHeight);
  }
  window.addEventListener('resize', updateHeight);
  window.addEventListener('orientationchange', () => setTimeout(updateHeight, 200));
  updateHeight();

  // Foco no campo de texto de chat: força ajuste imediato e rolagem para o fim
  const chatInput = document.getElementById("wa-text-input");
  if (chatInput) {
    chatInput.addEventListener('focus', () => {
      setTimeout(() => {
        updateHeight();
        scrollChatToBottom(true);
      }, 300);
    });
  }
}

function selectContact(speaker) {
  currentChatSpeaker = speaker;
  renderContacts();
  loadMessagesForSpeaker(speaker, true);

  // No mobile, navega para a tela de chat
  const waContainer = document.getElementById("whatsapp-container");
  if (waContainer) {
    waContainer.classList.add("in-chat");
  }
  setTimeout(() => {
    scrollChatToBottom(false);
  }, 100);
}

function backToContactsList() {
  const waContainer = document.getElementById("whatsapp-container");
  if (waContainer) {
    waContainer.classList.remove("in-chat");
  }
}

async function loadMessagesForSpeaker(speaker, scrollBottom = true) {
  try {
    const res = await fetch(`/api/console/chats/${encodeURIComponent(speaker)}`);
    if (!res.ok) return;
    const messages = await res.json();
    renderMessages(speaker, messages, scrollBottom);
  } catch (e) {
    console.error("Erro ao carregar mensagens:", e);
  }
}

function renderMessages(speaker, messages, scrollBottom = true) {
  const header = document.getElementById("wa-chat-header");
  const headerName = document.getElementById("wa-header-name");
  const headerAvatar = document.getElementById("wa-header-avatar");
  const headerStatus = document.getElementById("wa-header-status");
  const area = document.getElementById("wa-messages-area");
  if (!header || !area) return;

  header.style.display = "flex";
  headerName.innerText = speaker;
  headerAvatar.innerText = (speaker || "?")[0].toUpperCase();
  if (headerStatus) {
    headerStatus.innerHTML = `<span class="wa-status-dot"></span> Online no Robô`;
  }

  const isRicardo = speaker.toLowerCase() === "ricardo";
  const isDesconhecido = speaker.toLowerCase() === "desconhecido";
  headerAvatar.className = `wa-avatar ${isRicardo ? 'ricardo' : (isDesconhecido ? 'desconhecido' : '')}`;

  if (messages.length === 0) {
    area.innerHTML = `
      <div class="wa-empty-state">
        <span>💬</span>
        <h3>Nenhuma mensagem ainda</h3>
        <p>As interações com esta pessoa aparecerão aqui.</p>
      </div>
      <div id="wa-scroll-anchor" style="height:1px;width:100%;margin-top:2px;visibility:hidden;pointer-events:none;"></div>
    `;
    return;
  }

  let bannerHtml = "";
  if (isDesconhecido) {
    bannerHtml = `
      <div style="background:rgba(245,158,11,0.15);border:1px solid var(--accent-amber);border-radius:8px;padding:10px 14px;display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
        <span style="font-size:0.85rem;color:#fde68a;">⚠️ Esta conversa é de uma voz não identificada. Deseja renomear para uma pessoa conhecida?</span>
        <button class="btn btn-primary" style="padding:4px 10px;font-size:0.75rem;" onclick="promptRenameChat('${escapeHtml(speaker)}')">✏️ Renomear Conversa</button>
      </div>
    `;
  }

  const messagesHtml = messages.map(m => {
    const isUser = m.sender === "user";
    const audioBtn = m.recording_id ? `
      <div class="wa-bubble-audio" onclick="playAudio('${escapeHtml(m.recording_id)}', this)">
        <span>▶</span> <span>Ouvir Voz Original</span>
      </div>
    ` : "";

    const voiceBtn = (!isUser && m.text) ? `
      <div style="margin-top:6px;">
        <button class="wa-voice-btn" onclick="playRobotVoice('${escapeJs(m.text)}', this)">
          <span>🔊 Ouvir</span>
        </button>
      </div>
    ` : "";

    const checkmarks = isUser ? `<span class="wa-check-blue">✓✓</span>` : '';
    const proactiveBadge = (!isUser && m.proactive_tag)
      ? `<span class="wa-proactive-badge">${escapeHtml(m.proactive_tag)}</span>`
      : '';

    return `
      <div class="wa-msg ${isUser ? 'user' : 'robot'}">
        <div class="wa-bubble">
          <div class="wa-sender-tag">
            ${isUser ? escapeHtml(m.speaker || 'Você') : '🤖 Robô Tamagotchi'}${proactiveBadge}
          </div>
          <div class="wa-msg-text">${escapeHtml(m.text || '')}</div>
          ${audioBtn}
          ${voiceBtn}
          <div class="wa-msg-meta">
            <span>${escapeHtml(m.time || '')}</span>
            ${checkmarks}
          </div>
        </div>
      </div>
    `;
  }).join("");

  area.innerHTML = bannerHtml + messagesHtml + `<div id="wa-scroll-anchor" style="height:1px;width:100%;margin-top:2px;visibility:hidden;pointer-events:none;"></div>`;

  const inputBar = document.getElementById("wa-input-bar");
  if (inputBar) {
    inputBar.style.display = "flex";
  }

  // Sincroniza estado do toggle de voz
  const voiceToggle = document.getElementById("wa-auto-voice-toggle");
  if (voiceToggle) {
    voiceToggle.checked = isVoiceEnabled;
  }

  if (scrollBottom) {
    scrollChatToBottom(false);
  }
}

function escapeJs(str) {
  if (!str) return "";
  return String(str)
    .replace(/\\/g, "\\\\")
    .replace(/'/g, "\\'")
    .replace(/"/g, "&quot;")
    .replace(/\r?\n/g, " ");
}

let isVoiceEnabled = localStorage.getItem("wa_auto_voice") !== "0";

function toggleAutoVoice(enabled) {
  isVoiceEnabled = enabled;
  localStorage.setItem("wa_auto_voice", enabled ? "1" : "0");
  showToast(enabled ? "🔊 Voz do robô ativada" : "🔇 Voz do robô silenciada");
}

let activeRobotAudio = null;

async function playRobotVoice(text, btnElement = null) {
  if (!text) return;

  // 1. Interrompe qualquer áudio do robô anterior imediatamente para nunca sobrepor vozes
  if (activeRobotAudio) {
    try {
      activeRobotAudio.pause();
      activeRobotAudio.currentTime = 0;
      activeRobotAudio = null;
    } catch (e) {}
  }
  if ('speechSynthesis' in window) {
    try {
      window.speechSynthesis.cancel();
    } catch (e) {}
  }

  if (btnElement) {
    btnElement.classList.add("playing");
    btnElement.innerHTML = `<span>🔊 Falando...</span>`;
  }

  const resetBtn = () => {
    if (btnElement) {
      btnElement.classList.remove("playing");
      btnElement.innerHTML = `<span>🔊 Ouvir</span>`;
    }
  };

  // 2. Utiliza SEMPRE a voz salva nas configurações do servidor (EdgeTTS)
  try {
    const configuredVoice = fullConfig.TTS?.EdgeTTS?.voice || "pt-BR-AntonioNeural";
    const res = await fetch("/api/console/test/tts", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        text: text,
        voice: configuredVoice
      })
    });
    if (res.ok) {
      const blob = await res.blob();
      if (blob && blob.size > 100) {
        const audioUrl = URL.createObjectURL(blob);
        const audio = new Audio(audioUrl);
        activeRobotAudio = audio;
        audio.onended = () => {
          resetBtn();
          activeRobotAudio = null;
          URL.revokeObjectURL(audioUrl);
        };
        audio.onerror = () => {
          resetBtn();
          activeRobotAudio = null;
          URL.revokeObjectURL(audioUrl);
          showToast("Erro ao reproduzir o áudio da voz", "error");
        };
        await audio.play();
        return;
      }
    }
    resetBtn();
  } catch (err) {
    console.warn("Falha ao gerar voz com as configurações do servidor:", err);
    resetBtn();
  }
}

function handleChatInputKey(event) {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    sendTextMessage();
  }
}

let isSendingMessage = false;

async function sendTextMessage() {
  if (isSendingMessage) return;
  const input = document.getElementById("wa-text-input");
  const sendBtn = document.getElementById("wa-send-btn");
  if (!input) return;

  const text = input.value.trim();
  if (!text) return;

  const speaker = currentChatSpeaker || "Ricardo";

  // Limpa o input imediatamente e desabilita temporariamente o botão
  input.value = "";
  isSendingMessage = true;
  if (sendBtn) sendBtn.disabled = true;

  const area = document.getElementById("wa-messages-area");
  const now = new Date();
  const timeStr = `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;

  // Se a área estiver com o estado vazio, remove
  const emptyState = area.querySelector(".wa-empty-state");
  if (emptyState) emptyState.remove();

  let anchor = document.getElementById("wa-scroll-anchor");
  if (!anchor) {
    anchor = document.createElement("div");
    anchor.id = "wa-scroll-anchor";
    anchor.style.cssText = "height:1px;width:100%;margin-top:2px;visibility:hidden;pointer-events:none;";
    area.appendChild(anchor);
  }

  // Adiciona a bolha do usuário imediatamente (otimismo de UI)
  const userMsgEl = document.createElement("div");
  userMsgEl.className = "wa-msg user";
  userMsgEl.innerHTML = `
    <div class="wa-bubble">
      <div class="wa-sender-tag">
        ${escapeHtml(speaker)}
      </div>
      <div class="wa-msg-text">${escapeHtml(text)}</div>
      <div class="wa-msg-meta">
        <span>${timeStr}</span>
        <span class="wa-check-blue">✓✓</span>
      </div>
    </div>
  `;
  area.insertBefore(userMsgEl, anchor);

  // Adiciona indicador animado de robô digitando/pensando
  const typingEl = document.createElement("div");
  typingEl.className = "wa-msg robot";
  typingEl.id = "wa-typing-active";
  typingEl.innerHTML = `
    <div class="wa-typing-indicator">
      <span>🤖 Robô processando</span>
      <div class="wa-typing-dot"></div>
      <div class="wa-typing-dot"></div>
      <div class="wa-typing-dot"></div>
    </div>
  `;
  area.insertBefore(typingEl, anchor);
  scrollChatToBottom(true);

  try {
    const res = await fetch(`/api/console/chats/${encodeURIComponent(speaker)}/send`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: text })
    });
    const result = await res.json();

    // Remove o indicador de digitando
    const activeTyping = document.getElementById("wa-typing-active");
    if (activeTyping) activeTyping.remove();

    if (result.success && result.response) {
      const robotMsgEl = document.createElement("div");
      robotMsgEl.className = "wa-msg robot";
      robotMsgEl.innerHTML = `
        <div class="wa-bubble">
          <div class="wa-sender-tag">
            🤖 Robô Tamagotchi ${result.played_on_physical_device ? '<span style="color:#25d366;font-size:0.72rem;margin-left:6px;font-weight:normal;">🔊 (falando na mesa)</span>' : ''}
          </div>
          <div class="wa-msg-text">${escapeHtml(result.response)}</div>
          <div style="margin-top:6px;">
            <button class="wa-voice-btn" onclick="playRobotVoice('${escapeJs(result.response)}', this)">
              <span>🔊 Ouvir</span>
            </button>
          </div>
          <div class="wa-msg-meta">
            <span>${timeStr}</span>
          </div>
        </div>
      `;
      const currentAnchor = document.getElementById("wa-scroll-anchor");
      if (currentAnchor) {
        area.insertBefore(robotMsgEl, currentAnchor);
      } else {
        area.appendChild(robotMsgEl);
      }
      scrollChatToBottom(true);

      // Se não reproduziu no robô físico da mesa e o áudio automático estiver ativado, fala pelo navegador
      if (!result.played_on_physical_device && isVoiceEnabled) {
        const voiceBtn = robotMsgEl.querySelector(".wa-voice-btn");
        playRobotVoice(result.response, voiceBtn);
      }

      // Atualiza a lista de conversas na barra lateral
      loadChats(false);
    } else {
      showToast(result.error || "Erro ao obter resposta do robô", "error");
    }
  } catch (e) {
    const activeTyping = document.getElementById("wa-typing-active");
    if (activeTyping) activeTyping.remove();
    showToast("Erro na comunicação com o servidor", "error");
  } finally {
    isSendingMessage = false;
    if (sendBtn) sendBtn.disabled = false;
    input.focus();
  }
}

async function promptRenameChat(oldSpeaker) {
  const newName = prompt(`Informe o nome real da pessoa para mover as conversas de "${oldSpeaker}":`);
  if (!newName || !newName.trim()) return;

  try {
    const res = await fetch(`/api/console/chats/${encodeURIComponent(oldSpeaker)}/rename`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ new_name: newName.trim() })
    });
    const data = await res.json();
    if (data.success) {
      showToast(`Conversas movidas para "${newName.trim()}"!`);
      currentChatSpeaker = newName.trim();
      loadChats();
    } else {
      showToast("Erro ao renomear conversa", "error");
    }
  } catch (e) {
    showToast("Erro na requisição", "error");
  }
}

async function clearCurrentChat() {
  if (!currentChatSpeaker) return;
  if (!confirm(`Deseja apagar todo o histórico de conversas com "${currentChatSpeaker}"?`)) return;

  try {
    const res = await fetch(`/api/console/chats/${encodeURIComponent(currentChatSpeaker)}`, { method: "DELETE" });
    const data = await res.json();
    if (data.success) {
      showToast("Conversa limpa com sucesso!");
      loadChats();
    } else {
      showToast("Erro ao limpar conversa", "error");
    }
  } catch (e) {
    showToast("Erro na requisição", "error");
  }
}

// ============================================================================
// FASE 1: VIDA PRÓPRIA, PROATIVIDADE & PONTE HOME ASSISTANT
// ============================================================================

async function loadProactiveStatus(populateForm = true) {
  try {
    const res = await fetch("/api/console/proactive");
    if (!res.ok) return;
    const data = await res.json();

    const cfg = data.config || {};
    const st = data.robot_state || {};
    const events = data.recent_events || [];

    // 1. Atualiza badge de status
    const badge = document.getElementById("proactive-status-badge");
    if (badge) {
      if (!cfg.enabled) {
        badge.className = "badge badge-red";
        badge.innerText = "Desativado";
      } else if (data.is_quiet_hours_now) {
        badge.className = "badge badge-amber";
        badge.innerText = "🌙 Modo Silêncio";
      } else {
        badge.className = "badge badge-green";
        badge.innerText = "Ativo";
      }
    }

    // 2. Atualiza pílulas de telemetria ao vivo
    const connEl = document.getElementById("proactive-conn-state");
    if (connEl) {
      connEl.innerHTML = data.is_robot_connected
        ? `<span style="color:#10b981;">🟢 Conectado na Mesa</span>`
        : `<span style="color:#f59e0b;" title="Diga 'Hi, Jason' 1x no robô após reiniciar o servidor para manter a conexão na mesa ativa">🟡 Diga "Hi, Jason" 1x</span>`;
    }

    const climateEl = document.getElementById("proactive-climate-val");
    if (climateEl) {
      const temp = st.temperature_celsius !== null && st.temperature_celsius !== undefined
        ? `${Number(st.temperature_celsius).toFixed(1)}°C`
        : "--°C";
      const hum = st.humidity_percent !== null && st.humidity_percent !== undefined
        ? `${Math.round(Number(st.humidity_percent))}% Umid.`
        : "--% Umid.";
      climateEl.innerText = `${temp} • ${hum}`;
    }

    const lightEl = document.getElementById("proactive-light-val");
    if (lightEl) {
      lightEl.innerText = st.light_percent !== null && st.light_percent !== undefined
        ? `${st.light_percent}% (${st.light_percent <= 12 ? "Escuro" : "Claro"})`
        : "Aguardando leitura";
    }

    const hungerEl = document.getElementById("proactive-hunger-val");
    if (hungerEl) {
      const h = st.hunger ?? 85;
      hungerEl.innerText = `${h}/100 (${h <= 25 ? "Com Fome!" : "Satisfeito"})`;
    }

    const moodEl = document.getElementById("proactive-mood-val");
    if (moodEl) {
      const p = st.playfulness ?? 85;
      const b = st.bond_points ?? 40;
      moodEl.innerText = `${p}/100 • ❤️ ${b} pts`;
    }

    const quietEl = document.getElementById("proactive-quiet-val");
    if (quietEl) {
      if (!cfg.quiet_hours_enabled) {
        quietEl.innerText = "Desativado (24h Livre)";
      } else if (data.is_quiet_hours_now) {
        quietEl.innerHTML = `<span style="color:#f59e0b;">Em Silêncio (${cfg.quiet_hours_start} - ${cfg.quiet_hours_end})</span>`;
      } else {
        quietEl.innerText = `Liberado (Silêncio: ${cfg.quiet_hours_start}-${cfg.quiet_hours_end})`;
      }
    }

    // 3. Preenche formulário apenas no carregamento inicial ou ao salvar
    if (populateForm) {
      const setCheck = (id, val) => {
        const el = document.getElementById(id);
        if (el) el.checked = Boolean(val);
      };
      const setVal = (id, val) => {
        const el = document.getElementById(id);
        if (el && val !== undefined && val !== null) el.value = val;
      };

      setCheck("proactive-enabled", cfg.enabled ?? true);
      setCheck("proactive-spontaneous-enabled", cfg.spontaneous_chat_enabled ?? true);
      setCheck("proactive-sensors-enabled", cfg.sensor_triggers_enabled ?? true);
      setCheck("proactive-ha-enabled", cfg.ha_bridge_enabled ?? true);
      setCheck("proactive-ha-auto", cfg.ha_auto_action ?? false);
      setCheck("proactive-quiet-enabled", cfg.quiet_hours_enabled ?? true);

      setVal("proactive-target-speaker", cfg.target_speaker || "Ricardo");
      setVal("proactive-interval-min", cfg.spontaneous_interval_minutes ?? 25);
      setVal("proactive-heat-thresh", cfg.ha_heat_threshold ?? 29.0);
      setVal("proactive-cold-thresh", cfg.ha_cold_threshold ?? 19.0);
      setVal("proactive-quiet-start", cfg.quiet_hours_start || "23:00");
      setVal("proactive-quiet-end", cfg.quiet_hours_end || "08:00");
      setVal("proactive-cooldown-min", cfg.cooldown_minutes ?? 15);
    }

    // 4. Renderiza lista de iniciativas recentes
    const listEl = document.getElementById("proactive-events-list");
    if (listEl) {
      if (!events.length) {
        listEl.innerHTML = `<div style="color:var(--text-muted);font-size:0.82rem;padding:8px;">Nenhuma iniciativa registrada ainda. Clique em um dos botões acima para testar!</div>`;
      } else {
        listEl.innerHTML = events.slice(0, 10).map(ev => `
          <div class="proactive-event-item">
            <div class="proactive-event-header">
              <span class="proactive-event-tag">${escapeHtml(ev.tag || ev.event_type || "Iniciativa")}</span>
              <span class="proactive-event-time">
                ${escapeHtml(ev.timestamp || "")} • ${ev.played_on_physical_device ? "🔊 Falou na Mesa + WhatsApp" : "💬 Enviado no WhatsApp"}
              </span>
            </div>
            <div class="proactive-event-text">"${escapeHtml(ev.response || "")}"</div>
          </div>
        `).join("");
      }
    }
  } catch (e) {
    console.error("Erro ao carregar status de proatividade:", e);
  }
}

async function saveProactiveConfig() {
  const payload = {
    enabled: document.getElementById("proactive-enabled")?.checked ?? true,
    spontaneous_chat_enabled: document.getElementById("proactive-spontaneous-enabled")?.checked ?? true,
    sensor_triggers_enabled: document.getElementById("proactive-sensors-enabled")?.checked ?? true,
    ha_bridge_enabled: document.getElementById("proactive-ha-enabled")?.checked ?? true,
    ha_auto_action: document.getElementById("proactive-ha-auto")?.checked ?? false,
    quiet_hours_enabled: document.getElementById("proactive-quiet-enabled")?.checked ?? true,
    target_speaker: (document.getElementById("proactive-target-speaker")?.value || "Ricardo").trim(),
    spontaneous_interval_minutes: parseInt(document.getElementById("proactive-interval-min")?.value || "25", 10),
    ha_heat_threshold: parseFloat(document.getElementById("proactive-heat-thresh")?.value || "29.0"),
    ha_cold_threshold: parseFloat(document.getElementById("proactive-cold-thresh")?.value || "19.0"),
    quiet_hours_start: document.getElementById("proactive-quiet-start")?.value || "23:00",
    quiet_hours_end: document.getElementById("proactive-quiet-end")?.value || "08:00",
    cooldown_minutes: parseInt(document.getElementById("proactive-cooldown-min")?.value || "15", 10),
  };

  try {
    const res = await fetch("/api/console/proactive", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (data.success) {
      showToast("Configurações de Vida Própria e Ponte Home Assistant salvas!");
      loadProactiveStatus(true);
    } else {
      showToast(data.error || "Erro ao salvar proatividade", "error");
    }
  } catch (e) {
    showToast("Erro ao salvar configurações de proatividade", "error");
  }
}

let isTriggeringProactive = false;

async function triggerProactiveNow(eventType) {
  if (isTriggeringProactive) return;
  isTriggeringProactive = true;
  showToast("🤖 Gerando iniciativa proativa do robô...", "success");

  try {
    const res = await fetch("/api/console/proactive/trigger", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ event_type: eventType }),
    });
    const result = await res.json();
    if (result.success && result.response) {
      const locationMsg = result.played_on_physical_device
        ? "🔊 Falando no robô da mesa e enviado no WhatsApp!"
        : "💬 Enviado no WhatsApp! (Falando pelo navegador)";
      showToast(locationMsg, "success");

      // Se o robô não estiver com canal de voz aberto na mesa, reproduz a voz no navegador se ativada
      if (!result.played_on_physical_device && isVoiceEnabled) {
        playRobotVoice(result.response);
      }

      loadProactiveStatus(false);
      loadChats(false);
    } else {
      showToast(result.error || "Não foi possível disparar a iniciativa agora", "error");
    }
  } catch (e) {
    showToast("Erro de comunicação ao disparar fala proativa", "error");
  } finally {
    isTriggeringProactive = false;
  }
}

// ============================================================================
// GERENCIAMENTO DE USUÁRIOS DO APP COMPANION (/api/console/users)
// ============================================================================
let g_users_cache = [];

async function loadUsersList() {
  const tbody = document.getElementById("users-table-body");
  if (!tbody) return;

  try {
    const res = await fetch("/api/console/users");
    const data = await res.json();
    if (!data.success || !Array.isArray(data.users)) {
      tbody.innerHTML = '<tr><td colspan="6" style="padding:18px;text-align:center;color:var(--text-muted);">Erro ao carregar usuários.</td></tr>';
      return;
    }

    g_users_cache = data.users;

    // Atualiza contadores
    const countTotal = document.getElementById("count-users-total");
    const countAdmin = document.getElementById("count-users-admin");
    const countActive = document.getElementById("count-users-active");

    if (countTotal) countTotal.textContent = g_users_cache.length;
    if (countAdmin) countAdmin.textContent = g_users_cache.filter((u) => u.role === "admin").length;
    if (countActive) countActive.textContent = `${g_users_cache.filter((u) => u.active !== false).length} Ativas`;

    if (g_users_cache.length === 0) {
      tbody.innerHTML = '<tr><td colspan="6" style="padding:18px;text-align:center;color:var(--text-muted);">Nenhum usuário cadastrado.</td></tr>';
      return;
    }

    tbody.innerHTML = g_users_cache
      .map((u) => {
        const roleBadge =
          u.role === "admin"
            ? '<span class="badge badge-purple">Admin</span>'
            : u.role === "guest"
            ? '<span class="badge" style="background:rgba(148,163,184,0.18);color:#cbd5e1;border:1px solid #475569;">Convidado</span>'
            : '<span class="badge badge-blue">Usuário</span>';

        const statusBadge =
          u.active !== false
            ? '<span class="badge badge-green"><span class="dot"></span> Ativo</span>'
            : '<span class="badge" style="background:rgba(239,68,68,0.15);color:#fca5a5;border:1px solid rgba(239,68,68,0.3);">Inativo</span>';

        const lastLogin = u.last_login
          ? u.last_login
          : '<span style="color:var(--text-muted);font-style:italic;">Nunca</span>';

        const speakerDisplay = u.speaker_name
          ? `<span style="display:inline-flex;align-items:center;gap:4px;color:#a855f7;font-weight:600;font-size:0.86rem;">🎙️ ${escapeHtml(u.speaker_name)}</span>`
          : `<span style="color:var(--text-muted);font-style:italic;font-size:0.82rem;">(Pelo Nome)</span>`;

        const statsDisplay = `
          <div style="display:flex;align-items:center;gap:8px;font-size:0.82rem;">
            <span title="BotCoins do Usuário" style="color:#fde68a;font-weight:700;">🪙 ${u.botcoins ?? 250}</span>
            <span style="color:rgba(255,255,255,0.2);">•</span>
            <span title="Pontos de Vínculo com o Robô" style="color:#f43f5e;font-weight:700;">💖 ${u.bond_points ?? 40} pts</span>
          </div>
        `;

        return `
        <tr style="border-bottom:1px solid rgba(255,255,255,0.06);transition:background 0.2s;">
          <td style="padding:12px 14px;font-weight:600;color:#fff;">${escapeHtml(u.name || u.username)}</td>
          <td style="padding:12px 14px;color:var(--cyan, #38bdf8);font-family:monospace;font-size:0.9rem;">@${escapeHtml(u.username)}</td>
          <td style="padding:12px 14px;">${speakerDisplay}</td>
          <td style="padding:12px 14px;">${statsDisplay}</td>
          <td style="padding:12px 14px;">${roleBadge}</td>
          <td style="padding:12px 14px;">${statusBadge}</td>
          <td style="padding:12px 14px;color:var(--text-muted);font-size:0.85rem;">${lastLogin}</td>
          <td style="padding:12px 14px;text-align:right;white-space:nowrap;">
            <button class="btn btn-secondary" style="padding:4px 10px;font-size:0.8rem;margin-right:6px;" onclick="openEditUserModal('${u.id}')">✏️ Editar</button>
            <button class="btn" style="padding:4px 10px;font-size:0.8rem;background:rgba(239,68,68,0.15);color:#f87171;border:1px solid rgba(239,68,68,0.35);" onclick="deleteUserAccount('${u.id}', '${escapeHtml(u.username)}')">🗑️ Excluir</button>
          </td>
        </tr>
      `;
      })
      .join("");
  } catch (err) {
    tbody.innerHTML = '<tr><td colspan="8" style="padding:18px;text-align:center;color:var(--text-muted);">Erro de conexão ao carregar usuários.</td></tr>';
  }
}

async function openCreateUserModal() {
  document.getElementById("new-user-username").value = "";
  document.getElementById("new-user-name").value = "";
  document.getElementById("new-user-password").value = "";
  document.getElementById("new-user-role").value = "user";

  const spkSelect = document.getElementById("new-user-speaker");
  if (spkSelect) {
    spkSelect.innerHTML = '<option value="">-- Vincular automaticamente pelo Nome --</option>';
    try {
      const res = await fetch("/api/console/speakers");
      const spks = await res.json();
      if (Array.isArray(spks)) {
        spks.forEach((s) => {
          const opt = document.createElement("option");
          opt.value = s.name;
          opt.textContent = `${s.name} (${s.description || 'Locutor cadastrado'})`;
          spkSelect.appendChild(opt);
        });
      }
    } catch (_) {}
  }

  const modal = document.getElementById("create-user-modal");
  if (modal) modal.style.display = "flex";
}

function closeCreateUserModal() {
  const modal = document.getElementById("create-user-modal");
  if (modal) modal.style.display = "none";
}

async function submitCreateUser() {
  const username = document.getElementById("new-user-username").value.trim();
  const name = document.getElementById("new-user-name").value.trim();
  const password = document.getElementById("new-user-password").value;
  const role = document.getElementById("new-user-role").value;
  const speakerName = document.getElementById("new-user-speaker")
    ? document.getElementById("new-user-speaker").value.trim()
    : "";

  if (!username) {
    showToast("Informe o nome de usuário (login).", "error");
    return;
  }
  if (!password || password.length < 4) {
    showToast("A senha deve ter pelo menos 4 caracteres.", "error");
    return;
  }

  try {
    const res = await fetch("/api/console/users", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        username,
        name,
        password,
        role,
        speaker_name: speakerName,
      }),
    });
    const result = await res.json();
    if (result.success) {
      showToast(`Usuário @${username} criado com sucesso!`, "success");
      closeCreateUserModal();
      loadUsersList();
    } else {
      showToast(result.error || "Erro ao criar usuário.", "error");
    }
  } catch (err) {
    showToast("Erro ao conectar com o servidor.", "error");
  }
}

async function openEditUserModal(userId) {
  const user = g_users_cache.find((u) => u.id === userId);
  if (!user) return;

  document.getElementById("edit-user-id").value = user.id;
  document.getElementById("edit-user-username").value = user.username;
  document.getElementById("edit-user-name").value = user.name || "";
  document.getElementById("edit-user-role").value = user.role || "user";
  document.getElementById("edit-user-password").value = "";
  document.getElementById("edit-user-active").checked = user.active !== false;

  const spkSelect = document.getElementById("edit-user-speaker");
  if (spkSelect) {
    spkSelect.innerHTML = '<option value="">-- Vincular automaticamente pelo Nome --</option>';
    try {
      const res = await fetch("/api/console/speakers");
      const spks = await res.json();
      if (Array.isArray(spks)) {
        spks.forEach((s) => {
          const opt = document.createElement("option");
          opt.value = s.name;
          opt.textContent = `${s.name} (${s.description || 'Locutor cadastrado'})`;
          if (user.speaker_name && user.speaker_name.toLowerCase() === s.name.toLowerCase()) {
            opt.selected = true;
          }
          spkSelect.appendChild(opt);
        });
      }
    } catch (_) {}
    if (
      user.speaker_name &&
      !Array.from(spkSelect.options).some(
        (o) => o.value.toLowerCase() === user.speaker_name.toLowerCase()
      )
    ) {
      const opt = document.createElement("option");
      opt.value = user.speaker_name;
      opt.textContent = `${user.speaker_name} (Personalizado)`;
      opt.selected = true;
      spkSelect.appendChild(opt);
    }
  }

  const modal = document.getElementById("edit-user-modal");
  if (modal) modal.style.display = "flex";
}

function closeEditUserModal() {
  const modal = document.getElementById("edit-user-modal");
  if (modal) modal.style.display = "none";
}

async function submitEditUser() {
  const userId = document.getElementById("edit-user-id").value;
  const name = document.getElementById("edit-user-name").value.trim();
  const role = document.getElementById("edit-user-role").value;
  const password = document.getElementById("edit-user-password").value;
  const active = document.getElementById("edit-user-active").checked;
  const speakerName = document.getElementById("edit-user-speaker")
    ? document.getElementById("edit-user-speaker").value.trim()
    : "";

  const payload = { name, role, active, speaker_name: speakerName };
  if (password && password.trim().length >= 4) {
    payload.password = password.trim();
  }

  try {
    const res = await fetch(`/api/console/users/${userId}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const result = await res.json();
    if (result.success) {
      showToast("Usuário atualizado com sucesso!", "success");
      closeEditUserModal();
      loadUsersList();
    } else {
      showToast(result.error || "Erro ao atualizar usuário.", "error");
    }
  } catch (err) {
    showToast("Erro ao conectar com o servidor.", "error");
  }
}

async function deleteUserAccount(userId, username) {
  if (!confirm(`Tem certeza que deseja excluir o usuário @${username}? Ele perderá o acesso ao app imediatamente.`)) {
    return;
  }

  try {
    const res = await fetch(`/api/console/users/${userId}`, {
      method: "DELETE",
    });
    const result = await res.json();
    if (result.success) {
      showToast(`Usuário @${username} excluído com sucesso!`, "success");
      loadUsersList();
    } else {
      showToast(result.error || "Erro ao excluir usuário.", "error");
    }
  } catch (err) {
    showToast("Erro ao conectar com o servidor.", "error");
  }
}

