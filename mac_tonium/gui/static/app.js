/* MAC-TONIUM Interactive Launcher UI (Live API + Standalone Preview Mode) */

const I18N = {
  ru: {
    brand_sub: "Proton для macOS",
    nav_overview: "Обзор",
    nav_library: "Библиотека",
    nav_fixes: "База игр",
    nav_prefixes: "Префиксы",
    nav_runtimes: "Компоненты",
    nav_diagnostics: "Диагностика",
    nav_settings: "Настройки",
    sim_profile: "Профиль железа",
    prof_live: "Текущая система",
    add_game: "+ Добавить игру",
    rec_backend: "Рекомендуемый бэкенд",
    notes_title: "Диагностика и рекомендации",
    quick_launch: "Запуск игры",
    run_game: "Запустить",
    build_plan: "План",
    copy: "Копировать",
    library_desc: "Ваши добавленные Windows-игры с автоматическими фиксами из базы MAC-TONIUM.",
    col_game: "Игра",
    col_rating: "Рейтинг",
    col_notes: "Заметки",
    create_prefix: "Создать новый префикс (bottle / compatdata)",
    create: "Создать",
    settings_engine: "Параметры совместимости",
    set_backend: "Бэкенд по умолчанию",
    set_hack_safe: "Hackintosh Safe Mode",
    save: "Сохранить настройки",
    env_preview: "Переменные окружения (для Steam / CLI)",
    env_hint: "Можно вставить в параметры запуска игры или ~/.zshrc:",
    add_game_title: "Добавить Windows-игру",
    field_title: "Название",
    field_exe: "Путь к .exe",
    field_prefix: "Префикс",
    field_backend: "Бэкенд",
    cancel: "Отмена",
    add: "Добавить",
    titles: {
      overview: ["Обзор системы", "Слой совместимости Windows-игр для macOS (Apple Silicon / Intel) и Hackintosh"],
      library: ["Библиотека игр", "Управление Windows-играми и планами запуска"],
      fixes: ["База совместимости игр", "Готовые профили DXMT / D3DMetal / DXVK и winetricks"],
      prefixes: ["Префиксы (Bottles)", "Изолированные окружения Windows drive_c"],
      runtimes: ["Runtime-компоненты", "Wine, DXMT, D3DMetal (GPTK), DXVK-macOS, MoltenVK, Winetricks"],
      diagnostics: ["Диагностика и оптимизация", "Анализатор логов вылетов, шейдерный кэш и автопоиск Steam / Heroic"],
      settings: ["Настройки MAC-TONIUM", "Глобальные флаги Proton-совместимости и Hackintosh Safe Mode"],
    },
  },
  en: {
    brand_sub: "Proton for macOS",
    nav_overview: "Overview",
    nav_library: "Library",
    nav_fixes: "Game DB",
    nav_prefixes: "Prefixes",
    nav_runtimes: "Runtimes",
    nav_diagnostics: "Diagnostics",
    nav_settings: "Settings",
    sim_profile: "Hardware profile",
    prof_live: "Current host",
    add_game: "+ Add Game",
    rec_backend: "Recommended backend",
    notes_title: "Diagnostics & Notes",
    quick_launch: "Launch game",
    run_game: "Launch",
    build_plan: "Plan",
    copy: "Copy",
    library_desc: "Your Windows games with automatic MAC-TONIUM database fixes.",
    col_game: "Game",
    col_rating: "Rating",
    col_notes: "Notes",
    create_prefix: "Create New Prefix (bottle / compatdata)",
    create: "Create",
    settings_engine: "Compatibility Settings",
    set_backend: "Default backend",
    set_hack_safe: "Hackintosh Safe Mode",
    save: "Save settings",
    env_preview: "Environment Variables (Steam / CLI)",
    env_hint: "Paste into game launch options or ~/.zshrc:",
    add_game_title: "Add Windows Game",
    field_title: "Title",
    field_exe: "Path to .exe",
    field_prefix: "Prefix",
    field_backend: "Backend",
    cancel: "Cancel",
    add: "Add",
    titles: {
      overview: ["System Overview", "Windows game compatibility layer for macOS (Apple Silicon / Intel) & Hackintosh"],
      library: ["Game Library", "Manage Windows games and launch plans"],
      fixes: ["Game Compatibility DB", "Curated DXMT / D3DMetal / DXVK & winetricks profiles"],
      prefixes: ["Prefixes (Bottles)", "Isolated Windows drive_c environments"],
      runtimes: ["Runtime Components", "Wine, DXMT, D3DMetal (GPTK), DXVK-macOS, MoltenVK, Winetricks"],
      diagnostics: ["Diagnostics & Tuning", "Wine/Metal crash log analyzer, shader cache & Steam/Heroic scanner"],
      settings: ["MAC-TONIUM Settings", "Global Proton-style flags & Hackintosh Safe Mode"],
    },
  },
};

// Built-in standalone preview profiles when opened directly without Python server
const DEMO_PROFILES = {
  "apple-silicon": {
    os_name: "macOS", os_version: "15.2", os_major: 15, arch: "arm64",
    cpu_brand: "Apple M3 Max", cpu_cores: 16, memory_gb: 36, model_identifier: "Mac15,9",
    platform_kind: "apple_silicon", is_macos: true, is_apple_silicon: true, is_hackintosh: false,
    rosetta2_installed: true, avx2_supported: true, recommended_backend: "dxmt",
    primary_gpu: { name: "Apple M3 Max (40-core)", vendor: "apple", vram_mb: 36864, metal_version: "metal3" },
    notes: ["Apple Silicon + macOS 15: поддерживаются D3DMetal (GPTK) и DXMT.", "По умолчанию выбран DXMT, для DX12-игр используйте D3DMetal."],
    warnings: [],
  },
  "hackintosh-amd": {
    os_name: "macOS", os_version: "14.7", os_major: 14, arch: "x86_64",
    cpu_brand: "AMD Ryzen 7 5800X3D", cpu_cores: 8, memory_gb: 32, model_identifier: "MacPro7,1",
    platform_kind: "hackintosh", is_macos: true, is_apple_silicon: false, is_hackintosh: true,
    bootloader: "OpenCore", bootloader_version: "REL-101", hackintosh_kexts: ["Lilu", "WhateverGreen", "VirtualSMC", "AppleALC"],
    rosetta2_installed: true, avx2_supported: true, recommended_backend: "dxmt",
    primary_gpu: { name: "AMD Radeon RX 6800 XT", vendor: "amd", vram_mb: 16384, metal_version: "metal3" },
    notes: ["Обнаружен Hackintosh (OpenCore) с кекстами: Lilu, WhateverGreen, VirtualSMC, AppleALC.", "D3DMetal отключён — активен Hackintosh Safe Mode.", "AMD RX 6800 XT (Metal 3): отличная скорость через DXMT и DXVK-macOS."],
    warnings: [],
  },
  "hackintosh-intel": {
    os_name: "macOS", os_version: "13.6.9", os_major: 13, arch: "x86_64",
    cpu_brand: "Intel Core i5-10400", cpu_cores: 6, memory_gb: 16, model_identifier: "iMac20,1",
    platform_kind: "hackintosh", is_macos: true, is_apple_silicon: false, is_hackintosh: true,
    bootloader: "OpenCore", bootloader_version: "REL-099", hackintosh_kexts: ["Lilu", "WhateverGreen", "VirtualSMC", "AppleALC"],
    rosetta2_installed: true, avx2_supported: true, recommended_backend: "dxvk",
    primary_gpu: { name: "Intel UHD Graphics 630", vendor: "intel", vram_mb: 1536, metal_version: "metal2" },
    notes: ["Hackintosh Intel iGPU: включён безопасный режим с DXVK-macOS."],
    warnings: ["Встроенная графика Intel: ограничена VRAM, при артефактах используйте WineD3D."],
  },
  "intel-mac": {
    os_name: "macOS", os_version: "14.6", os_major: 14, arch: "x86_64",
    cpu_brand: "Intel Core i9-9980HK", cpu_cores: 8, memory_gb: 32, model_identifier: "MacBookPro16,1",
    platform_kind: "intel_mac", is_macos: true, is_apple_silicon: false, is_hackintosh: false,
    rosetta2_installed: true, avx2_supported: true, recommended_backend: "dxmt",
    primary_gpu: { name: "AMD Radeon Pro 5500M", vendor: "amd", vram_mb: 8192, metal_version: "metal3" },
    notes: ["AMD Radeon Pro 5500M с Metal 3: оптимальны DXMT и DXVK-macOS."],
    warnings: [],
  },
};

const DEMO_FIXES = [
  { id: "cyberpunk-2077", title: "Cyberpunk 2077", rating: "gold", recommended_backend: "d3dmetal", hackintosh_backend: "wine", winetricks: ["vcrun2022"], dll_overrides: {}, notes: "DirectX 12 требует совместимой сборки Wine с D3DMetal на Apple Silicon." },
  { id: "elden-ring", title: "Elden Ring", rating: "gold", recommended_backend: "d3dmetal", hackintosh_backend: "wine", winetricks: ["vcrun2022"], dll_overrides: {}, notes: "EAC требует оффлайн-режима." },
  { id: "witcher-3", title: "The Witcher 3: Wild Hunt", rating: "platinum", recommended_backend: "dxmt", hackintosh_backend: "dxmt", winetricks: ["vcrun2019", "d3dcompiler_47"], dll_overrides: {}, notes: "Отличный FPS на DX11 через DXMT." },
  { id: "skyrim-se", title: "Skyrim Special Edition", rating: "platinum", recommended_backend: "dxmt", hackintosh_backend: "dxmt", winetricks: ["vcrun2022", "xact"], dll_overrides: { xaudio2_7: "n,b" }, notes: "xaudio2_7=n,b чинит звук на CoreAudio." },
  { id: "bg3", title: "Baldur's Gate 3", rating: "platinum", recommended_backend: "dxmt", hackintosh_backend: "dxmt", winetricks: [], dll_overrides: {}, notes: "Запускайте bg3_dx11.exe с DXMT." },
  { id: "gta-v", title: "Grand Theft Auto V", rating: "silver", recommended_backend: "dxmt", hackintosh_backend: "dxvk", winetricks: ["vcrun2019", "d3dcompiler_47"], dll_overrides: {}, notes: "Сюжет стабилен; онлайн ограничен античитом." },
  { id: "rdr2", title: "Red Dead Redemption 2", rating: "silver", recommended_backend: "d3dmetal", hackintosh_backend: "wine", winetricks: ["vcrun2022"], dll_overrides: {}, notes: "Минимум 16 ГБ RAM и macOS 14+." },
  { id: "hollow-knight", title: "Hollow Knight", rating: "platinum", recommended_backend: "dxmt", hackintosh_backend: "dxvk", winetricks: [], dll_overrides: {}, notes: "Работает идеально даже на Intel iGPU." },
  { id: "stardew-valley", title: "Stardew Valley", rating: "platinum", recommended_backend: "wined3d", hackintosh_backend: "wined3d", winetricks: [], dll_overrides: {}, notes: "Отлично работает через WineD3D." },
];

const DEMO_RUNTIMES = [
  { id: "wine", name: "Wine Engine", installed: true, path: "/Applications/CrossOver.app/.../wine64", description: "Основной слой трансляции Windows API.", manifest: { brew: "brew install --cask gcenx/wine/wine-stable" } },
  { id: "dxmt", name: "DXMT (D3D10/11 → Metal)", installed: true, path: "~/Library/Application Support/MAC-TONIUM/runtimes/dxmt", description: "Нативный транслятор D3D10/11 в Metal.", manifest: { brew: "github.com/3Shain/dxmt" } },
  { id: "d3dmetal", name: "D3DMetal (GPTK)", installed: false, path: null, apple_silicon_only: true, description: "Apple Game Porting Toolkit (DX11/12 → Metal 3).", manifest: { brew: "Apple Developer Portal (macOS 14+ Apple Silicon)" } },
  { id: "dxvk", name: "DXVK-macOS", installed: true, path: "~/Library/Application Support/MAC-TONIUM/runtimes/dxvk", description: "D3D9/10/11 → Vulkan поверх MoltenVK.", manifest: { brew: "github.com/Gcenx/DXVK-macOS" } },
  { id: "moltenvk", name: "MoltenVK", installed: true, path: "/opt/homebrew/lib/libMoltenVK.dylib", description: "Vulkan поверх Apple Metal.", manifest: { brew: "brew install molten-vk" } },
  { id: "winetricks", name: "Winetricks", installed: true, path: "/opt/homebrew/bin/winetricks", description: "Установка vcrun, dotnet, шрифтов и библиотек.", manifest: { brew: "brew install winetricks" } },
];

const state = {
  lang: "ru",
  demoMode: false,
  selectedProfile: "live",
  activeTab: "overview",
  ratingFilter: "all",
  status: null,
  games: [],
  fixes: [],
  prefixes: [],
  config: {
    default_backend: "auto",
    hackintosh_safe_mode: "auto",
    tuning_preset: "balanced",
    controller_mode: "auto",
    fps_limit: 0,
    shader_cache_enabled: true,
    msync: true,
    esync: true,
    metal_hud: false,
    avx_emulate: true,
    fsr_enabled: false,
    retina_mode: false,
  },
  shaders: [],
};

const $ = (id) => document.getElementById(id);

function escapeHTML(value) {
  const text = document.createElement("span");
  text.textContent = String(value);
  return text.innerHTML.replaceAll('"', "&quot;").replaceAll("'", "&#39;");
}

function toast(msg) {
  const el = $("toast");
  el.textContent = msg;
  el.hidden = false;
  clearTimeout(toast._t);
  toast._t = setTimeout(() => { el.hidden = true; }, 2600);
}

async function apiFetch(url, options) {
  const res = await fetch(url, options);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
  return data;
}

function applyLang() {
  const dict = I18N[state.lang];
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const key = el.getAttribute("data-i18n");
    if (dict[key]) el.textContent = dict[key];
  });
  const [title, sub] = dict.titles[state.activeTab];
  $("pageTitle").textContent = title;
  $("pageSubtitle").textContent = sub;
  $("langRu").classList.toggle("active", state.lang === "ru");
  $("langEn").classList.toggle("active", state.lang === "en");
}

function switchTab(tab) {
  state.activeTab = tab;
  document.querySelectorAll(".nav-item").forEach((b) => b.classList.toggle("active", b.dataset.tab === tab));
  document.querySelectorAll(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${tab}`));
  applyLang();
}

function renderOverview() {
  const s = state.status;
  if (!s) return;
  const p = s.profile;
  $("versionChip").textContent = `v${s.version}`;

  const badges = [];
  if (p.is_apple_silicon) badges.push(`<span class="chip chip-silicon">Apple Silicon</span>`);
  else if (p.is_hackintosh) badges.push(`<span class="chip chip-hack">Hackintosh · ${p.bootloader || "EFI"}</span>`);
  else if (p.platform_kind === "intel_mac") badges.push(`<span class="chip">Intel Mac</span>`);
  else badges.push(`<span class="chip">${p.os_name} (${p.arch})</span>`);

  badges.push(`<span class="chip">${p.os_name} ${p.os_version}</span>`);
  if (p.rosetta2_installed) badges.push(`<span class="chip chip-ok">Rosetta 2</span>`);
  (p.hackintosh_kexts || []).slice(0, 4).forEach((k) => badges.push(`<span class="chip">${k}</span>`));

  $("heroBadges").innerHTML = badges.join("");
  $("heroCpu").textContent = p.cpu_brand;
  $("heroGpu").textContent = p.primary_gpu
    ? `${p.primary_gpu.name} · ${p.primary_gpu.vram_mb} MB VRAM · ${p.primary_gpu.vendor.toUpperCase()}`
    : `${p.model_identifier} · ${p.arch}`;
  $("heroBackend").textContent = (p.recommended_backend || "dxmt").toUpperCase();
  $("heroMetal").textContent = p.primary_gpu ? p.primary_gpu.metal_version.toUpperCase() : "Metal —";

  const installedCount = (s.runtimes || []).filter((r) => r.installed).length;
  $("statsGrid").innerHTML = [
    ["RAM", `${p.memory_gb || 0} GB`],
    ["CPU Cores", `${p.cpu_cores || 0}`],
    ["Runtimes", `${installedCount} / ${(s.runtimes || []).length}`],
    ["Prefixes", `${state.prefixes.length}`],
    ["Library", `${state.games.length}`],
  ]
    .map(([k, v]) => `<div class="stat-card"><div class="stat-label">${k}</div><div class="stat-val">${v}</div></div>`)
    .join("");

  const list = [];
  (p.notes || []).forEach((n) => list.push(`<li>${escapeHTML(n)}</li>`));
  (p.warnings || []).forEach((w) => list.push(`<li class="warn">⚠ ${escapeHTML(w)}</li>`));
  if (!list.length) list.push(`<li class="muted">Система готова к запуску игр.</li>`);
  $("notesList").innerHTML = list.join("");
}

function renderGames() {
  if (!state.games.length) {
    $("gamesGrid").innerHTML = `<div class="card muted">Библиотека пока пуста. Нажмите «+ Добавить игру».</div>`;
    return;
  }
  $("gamesGrid").innerHTML = state.games
    .map(
      (g) => `
      <div class="item-card">
        <div class="item-head">
          <div class="item-title">${escapeHTML(g.title)}</div>
          <span class="rating rating-${escapeHTML(g.rating || "unknown")}">${escapeHTML(g.rating || "unknown")}</span>
        </div>
        <div class="item-meta">${escapeHTML(g.exe_path)}</div>
        <div class="hero-badges">
          <span class="chip">prefix: ${escapeHTML(g.prefix)}</span>
          <span class="chip chip-version">${escapeHTML(g.backend)}</span>
        </div>
        ${g.notes ? `<div class="muted small">${escapeHTML(g.notes)}</div>` : ""}
        <div class="item-actions">
          <button class="btn btn-primary btn-sm" data-plan="${escapeHTML(g.id)}">Запуск / План</button>
          <button class="btn btn-danger btn-sm" data-delete="${escapeHTML(g.id)}">Удалить</button>
        </div>
      </div>`
    )
    .join("");
}

function renderFixes() {
  const q = ($("fixesSearch").value || "").trim().toLowerCase();
  const filtered = state.fixes.filter((f) => {
    const matchRating = state.ratingFilter === "all" || f.rating === state.ratingFilter;
    const matchQ = !q || f.title.toLowerCase().includes(q) || f.id.toLowerCase().includes(q);
    return matchRating && matchQ;
  });
  $("fixesTableBody").innerHTML = filtered
    .map(
      (f) => `
      <tr>
        <td><strong>${f.title}</strong></td>
        <td><span class="rating rating-${f.rating}">${f.rating}</span></td>
        <td><span class="chip chip-silicon">${f.recommended_backend.toUpperCase()}</span></td>
        <td><span class="chip chip-hack">${f.hackintosh_backend.toUpperCase()}</span></td>
        <td class="small muted">${[...(f.winetricks || []), ...Object.entries(f.dll_overrides || {}).map(([k, v]) => `${k}=${v}`)].join(", ") || "—"}</td>
        <td class="small muted">${f.notes || ""}</td>
      </tr>`
    )
    .join("");
}

function renderPrefixes() {
  if (!state.prefixes.length) {
    $("prefixesGrid").innerHTML = `<div class="card muted">Нет префиксов. Создайте первый выше.</div>`;
    return;
  }
  $("prefixesGrid").innerHTML = state.prefixes
    .map(
      (p) => `
      <div class="item-card">
        <div class="item-head">
          <div class="item-title">${escapeHTML(p.name)}</div>
          <span class="chip">${escapeHTML(p.win_version)}</span>
        </div>
        <div class="item-meta">${escapeHTML(p.path)}</div>
        <div class="hero-badges">
          <span class="chip chip-version">${escapeHTML(p.backend)}</span>
          <span class="chip">${(p.size_mb ?? 0).toFixed(2)} MB</span>
        </div>
        <div class="item-actions">
          <button class="btn btn-danger btn-sm" data-delete="${escapeHTML(p.name)}">Удалить</button>
        </div>
      </div>`
    )
    .join("");
}

function renderRuntimes() {
  const list = (state.status && state.status.runtimes) || [];
  $("runtimesGrid").innerHTML = list
    .map(
      (r) => `
      <div class="item-card">
        <div class="item-head">
          <div class="item-title">${r.name}</div>
          <span class="chip ${r.installed ? "chip-ok" : "chip-miss"}">${r.installed ? "OK" : "MISSING"}</span>
        </div>
        <div class="muted small">${r.description || ""}</div>
        <div class="item-meta">${escapeHTML(r.path || (r.manifest && r.manifest.brew) || "")}</div>
        ${r.apple_silicon_only ? `<span class="chip chip-silicon" style="align-self:flex-start">Apple Silicon only</span>` : ""}
      </div>`
    )
    .join("");
}

function renderSettings() {
  const c = state.config;
  $("setBackend").value = c.default_backend || "auto";
  $("setHackSafe").value = c.hackintosh_safe_mode || "auto";
  $("setMsync").checked = !!c.msync;
  $("setEsync").checked = !!c.esync;
  $("setHud").checked = !!c.metal_hud;
  $("setAvx").checked = !!c.avx_emulate;
  $("setFsr").checked = !!c.fsr_enabled;
  $("setRetina").checked = !!c.retina_mode;
  $("setShaderCache").checked = c.shader_cache_enabled !== false;
  $("setPreset").value = c.tuning_preset || "balanced";
  $("setController").value = c.controller_mode || "auto";
  $("setFpsLimit").value = String(c.fps_limit || 0);
  $("quickPresetSelect").value = c.tuning_preset || "balanced";
  updateEnvPreview();
}

function updateEnvPreview() {
  const lines = [
    `MACTONIUM_BACKEND=${$("setBackend").value}`,
    `MACTONIUM_PRESET=${$("setPreset").value}`,
    `MACTONIUM_CONTROLLER=${$("setController").value}`,
    `MACTONIUM_SHADER_CACHE=${$("setShaderCache").checked ? "1" : "0"}`,
    `MACTONIUM_HACKINTOSH_SAFE=${$("setHackSafe").value}`,
    `MACTONIUM_MSYNC=${$("setMsync").checked ? "1" : "0"}`,
    `MACTONIUM_ESYNC=${$("setEsync").checked ? "1" : "0"}`,
    `MACTONIUM_METAL_HUD=${$("setHud").checked ? "1" : "0"}`,
    `MACTONIUM_AVX_EMULATE=${$("setAvx").checked ? "1" : "0"}`,
    `MACTONIUM_FSR=${$("setFsr").checked ? "1" : "0"}`,
    `MACTONIUM_RETINA=${$("setRetina").checked ? "1" : "0"}`,
    ...(Number($("setFpsLimit").value) > 0 ? [`DXVK_FRAME_RATE=${$("setFpsLimit").value}`] : []),
    "",
    "# Steam Launch Options:",
    "mac-tonium-run waitforexitandrun %command%",
  ];
  $("envPreviewBox").textContent = lines.join("\n");
}

function renderShaders() {
  const total = (state.shaders || []).find((s) => s.scope === "total") || { file_count: 0, size_mb: 0 };
  $("shaderStatsBox").innerHTML =
    `<div class="stat-label">Шейдерный кэш (DXVK / DXMT)</div>` +
    `<div class="stat-val">${total.size_mb.toFixed(2)} MB <span class="muted small">(${total.file_count} files)</span></div>`;
}

function renderAll() {
  renderOverview();
  renderGames();
  renderFixes();
  renderPrefixes();
  renderRuntimes();
  renderShaders();
  renderSettings();
}

async function loadAllData() {
  resetPlan();
  const mockParam = state.selectedProfile !== "live" ? `?mock=${encodeURIComponent(state.selectedProfile)}` : "";
  try {
    if (window.location.protocol === "file:") throw new Error("file-preview");
    const [status, games, fixes, prefixes, shaders] = await Promise.all([
      apiFetch(`/api/status${mockParam}`),
      apiFetch("/api/games"),
      apiFetch("/api/fixes"),
      apiFetch("/api/prefixes"),
      apiFetch("/api/shaders"),
    ]);
    state.demoMode = false;
    state.status = status;
    state.config = status.config;
    state.games = games.games;
    state.fixes = fixes.fixes;
    state.prefixes = prefixes.prefixes;
    state.shaders = shaders.caches || [];
    $("modeBadge").textContent = status.profile.is_mock ? "SIMULATION" : "LIVE API";
    $("modeBadge").classList.toggle("demo", status.profile.is_mock);
  } catch {
    state.demoMode = true;
    const key = state.selectedProfile === "live" ? "hackintosh-amd" : state.selectedProfile;
    state.status = { version: "2.2.0", profile: DEMO_PROFILES[key] || DEMO_PROFILES["apple-silicon"], runtimes: DEMO_RUNTIMES, config: state.config };
    state.shaders = [{ scope: "total", file_count: 14, size_mb: 84.3 }];
    if (!state.games.length) {
      state.games = [
        { id: "witcher3-demo", title: "The Witcher 3: Wild Hunt", exe_path: "C:\\Games\\Witcher3\\witcher3.exe", prefix: "default", backend: "dxmt", rating: "platinum", notes: "Demo entry" },
        { id: "cyberpunk-demo", title: "Cyberpunk 2077", exe_path: "C:\\Games\\Cyberpunk\\Cyberpunk2077.exe", prefix: "cyberpunk", backend: "auto", rating: "gold", notes: "Demo entry" },
      ];
    }
    state.fixes = DEMO_FIXES;
    if (!state.prefixes.length) {
      state.prefixes = [{ name: "default", win_version: "win10", backend: "auto", path: "~/Library/Application Support/MAC-TONIUM/prefixes/default", size_mb: 148.5 }];
    }
    $("modeBadge").textContent = "PREVIEW MODE";
    $("modeBadge").classList.add("demo");
  }
  renderAll();
  $("quickPrefix").replaceChildren(
    new Option(state.lang === "ru" ? "Префикс игры" : "Game prefix", ""),
    ...state.prefixes.map((p) => new Option(p.name, p.name))
  );
  if (state.demoMode && !$("quickExeInput").value) $("quickExeInput").value = state.games[0]?.exe_path || "";
}

let currentPlan = null;
let libraryId = null;
let planRevision = 0;

function resetPlan() {
  planRevision++;
  currentPlan = null;
  $("runPlanBtn").disabled = true;
  $("copyPlanBtn").disabled = true;
  $("quickPlanMeta").textContent = "";
  $("quickPlanBox").textContent = state.lang === "ru" ? "Нажмите «План» для проверки игры." : "Select Plan to check the game.";
  $("quickFindings").replaceChildren();
}

function finding(text, severity = "info") {
  const item = document.createElement("div");
  item.className = "issue-card " + severity;
  item.textContent = text;
  $("quickFindings").append(item);
}

async function generatePlan() {
  resetPlan();
  const revision = planRevision;
  const target = libraryId || $("quickExeInput").value.trim();
  const backend = $("quickBackendSelect").value;
  const preset = $("quickPresetSelect").value;
  const prefix = $("quickPrefix").value;
  const args = $("quickArgs").value;
  if (!target) return;
  if (state.demoMode) {
    const resolved = backend === "auto" ? state.status.profile.recommended_backend : backend;
    const quoted = "'" + target.replaceAll("'", "'\\''") + "'";
    $("quickPlanBox").textContent = "mac-tonium run " + quoted + " --dry-run --backend " + backend + " --preset " + preset;
    $("quickPlanMeta").textContent = "Preview · " + resolved.toUpperCase();
    $("copyPlanBtn").disabled = false;
    return;
  }
  $("quickPlanMeta").textContent = state.lang === "ru" ? "Проверка…" : "Checking…";
  try {
    const data = await apiFetch("/api/launch/plan", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        target, backend: backend === "auto" ? null : backend, preset, prefix, args,
        mock: state.selectedProfile !== "live" ? state.selectedProfile : null,
      }),
    });
    if (revision !== planRevision) return;
    const plan = data.plan;
    $("quickPlanBox").textContent = plan.launcher_command;
    $("quickPlanMeta").textContent = [plan.backend.toUpperCase(), plan.executable.architecture,
      plan.graphics_api?.toUpperCase(), plan.executable.engine, plan.prefix.name].filter(Boolean).join(" · ");
    finding(plan.title + " · " + plan.target);
    plan.errors.forEach((message) => finding(message, "critical"));
    plan.warnings.forEach((message) => finding(message, "warning"));
    if (plan.mock) finding(state.lang === "ru" ? "Симуляция. Запуск отключён." : "Simulation. Launch disabled.");
    if (plan.alternatives.length) {
      finding((state.lang === "ru" ? "Другие варианты графики — " : "Other renderers — ") + plan.alternatives.join(", "));
    }
    if (plan.winetricks_command) {
      finding((state.lang === "ru" ? "При необходимости используйте " : "Optional dependencies — ") + plan.winetricks_command);
    }
    currentPlan = data.plan_id;
    $("runPlanBtn").disabled = !currentPlan;
    $("copyPlanBtn").disabled = false;
  } catch (err) {
    if (revision === planRevision) {
      $("quickPlanMeta").textContent = "";
      finding(err.message, "critical");
    }
  }
}

$("runPlanBtn").addEventListener("click", async () => {
  if (!currentPlan || state.demoMode) return;
  const revision = planRevision;
  const plan_id = currentPlan;
  currentPlan = null;
  $("runPlanBtn").disabled = true;
  $("quickPlanMeta").textContent = state.lang === "ru" ? "Запуск Wine…" : "Starting Wine…";
  try {
    const result = await apiFetch("/api/launch/run", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ plan_id }),
    });
    if (revision !== planRevision) return;
    $("quickPlanMeta").textContent = state.lang === "ru" ? "Процесс Wine запущен" : "Wine process started";
    if (result.log_file) finding("Log · " + result.log_file);
  } catch (err) {
    if (revision === planRevision) {
      $("quickPlanMeta").textContent = "";
      finding(err.message, "critical");
    }
  }
});

$("quickExeInput").addEventListener("input", () => { libraryId = null; resetPlan(); });
$("quickArgs").addEventListener("input", resetPlan);
["quickBackendSelect", "quickPresetSelect", "quickPrefix"].forEach((id) => {
  $(id).addEventListener("change", resetPlan);
});

window.planFromLibrary = (gameId) => {
  const g = state.games.find((x) => x.id === gameId);
  if (!g) return;
  libraryId = state.demoMode ? null : g.id;
  $("quickExeInput").value = state.demoMode ? g.exe_path : g.title;
  $("quickBackendSelect").value = g.backend || "auto";
  $("quickArgs").value = "";
  $("quickPrefix").value = "";
  switchTab("overview");
  generatePlan();
  $("quickExeInput").scrollIntoView({ block: "center" });
};

window.deleteGame = async (gameId) => {
  if (state.demoMode) {
    state.games = state.games.filter((g) => g.id !== gameId);
    renderGames();
    return toast("Удалено (Preview)");
  }
  await apiFetch(`/api/games/${encodeURIComponent(gameId)}`, { method: "DELETE" });
  toast("Игра удалена");
  loadAllData();
};

window.deletePrefix = async (name) => {
  if (state.demoMode) {
    state.prefixes = state.prefixes.filter((p) => p.name !== name);
    renderPrefixes();
    return toast("Удалено (Preview)");
  }
  await apiFetch(`/api/prefixes/${encodeURIComponent(name)}`, { method: "DELETE" });
  toast(`Префикс '${name}' удалён`);
  loadAllData();
};

// Event wiring
$("gamesGrid").addEventListener("click", (event) => {
  const action = event.target.closest("button")?.dataset;
  if (action?.plan) planFromLibrary(action.plan);
  if (action?.delete) deleteGame(action.delete);
});
$("prefixesGrid").addEventListener("click", (event) => {
  const name = event.target.closest("button")?.dataset.delete;
  if (name) deletePrefix(name);
});
document.querySelectorAll(".nav-item").forEach((btn) => btn.addEventListener("click", () => switchTab(btn.dataset.tab)));
$("profileSelect").addEventListener("change", (e) => { state.selectedProfile = e.target.value; loadAllData(); });
$("langRu").addEventListener("click", () => { state.lang = "ru"; applyLang(); });
$("langEn").addEventListener("click", () => { state.lang = "en"; applyLang(); });
$("genPlanBtn").addEventListener("click", generatePlan);
$("copyPlanBtn").addEventListener("click", async () => {
  try { await navigator.clipboard.writeText($("quickPlanBox").textContent); toast("Скопировано!"); } catch { toast("Выделите и скопируйте вручную"); }
});
$("fixesSearch").addEventListener("input", renderFixes);
document.querySelectorAll("#ratingFilters .pill").forEach((pill) => {
  pill.addEventListener("click", () => {
    document.querySelectorAll("#ratingFilters .pill").forEach((p) => p.classList.remove("active"));
    pill.classList.add("active");
    state.ratingFilter = pill.dataset.rating;
    renderFixes();
  });
});

// Modal
const openModal = () => { $("addGameModal").hidden = false; };
const closeModal = () => { $("addGameModal").hidden = true; };
$("quickAddBtn").addEventListener("click", openModal);
$("closeModalBtn").addEventListener("click", closeModal);
$("cancelModalBtn").addEventListener("click", closeModal);
$("submitGameBtn").addEventListener("click", async () => {
  const title = $("newGameTitle").value.trim();
  const exe_path = $("newGameExe").value.trim();
  const prefix = $("newGamePrefix").value.trim() || "default";
  const backend = $("newGameBackend").value;
  if (!title || !exe_path) return toast("Введите название и путь к .exe");
  if (state.demoMode) {
    state.games.push({ id: `demo-${Date.now()}`, title, exe_path, prefix, backend, rating: "unknown", notes: "" });
    closeModal();
    switchTab("library");
    renderGames();
    return toast("Игра добавлена (Preview)");
  }
  await apiFetch("/api/games", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title, exe_path, prefix, backend }),
  });
  closeModal();
  toast("Игра добавлена!");
  loadAllData();
});

$("createPfxBtn").addEventListener("click", async () => {
  const name = $("pfxNameInput").value.trim();
  if (!name) return toast("Введите имя префикса");
  const payload = { name, win_version: $("pfxWinVer").value, backend: $("pfxBackend").value };
  if (state.demoMode) {
    state.prefixes.push({ ...payload, path: `~/Library/Application Support/MAC-TONIUM/prefixes/${name}`, size_mb: 0.1 });
    $("pfxNameInput").value = "";
    renderPrefixes();
    return toast("Префикс создан (Preview)");
  }
  try {
    await apiFetch("/api/prefixes", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    $("pfxNameInput").value = "";
    toast("Префикс создан!");
    loadAllData();
  } catch (err) {
    toast(err.message);
  }
});

["setBackend", "setHackSafe", "setMsync", "setEsync", "setHud", "setAvx", "setFsr", "setRetina", "setShaderCache", "setPreset", "setController", "setFpsLimit"].forEach((id) => {
  $(id).addEventListener("change", updateEnvPreview);
});

$("saveSettingsBtn").addEventListener("click", async () => {
  const payload = {
    default_backend: $("setBackend").value,
    hackintosh_safe_mode: $("setHackSafe").value,
    tuning_preset: $("setPreset").value,
    controller_mode: $("setController").value,
    fps_limit: Number($("setFpsLimit").value) || 0,
    shader_cache_enabled: $("setShaderCache").checked,
    msync: $("setMsync").checked,
    esync: $("setEsync").checked,
    metal_hud: $("setHud").checked,
    avx_emulate: $("setAvx").checked,
    fsr_enabled: $("setFsr").checked,
    retina_mode: $("setRetina").checked,
  };
  if (state.demoMode) {
    state.config = { ...state.config, ...payload };
    $("settingsSavedMsg").textContent = "Сохранено (Preview)";
    return toast("Настройки сохранены (Preview)");
  }
  await apiFetch("/api/config", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  $("settingsSavedMsg").textContent = "Сохранено!";
  toast("Настройки сохранены!");
});

// Diagnostics v2.0 handlers
const DEMO_ISSUE_RULES = [
  { code: "MISSING_VCRUN", severity: "critical", re: /(vcruntime140|msvcp140).*not found/i, title: "Отсутствует Visual C++ Redistributable (vcrun2022)", fix: "Выполните: winetricks vcrun2022" },
  { code: "XAUDIO_FAILURE", severity: "warning", re: /(xaudio2_7|coreaudio.*underrun)/i, title: "Проблема со звуком XAudio2 / CoreAudio", fix: "Установите WINEDLLOVERRIDES=xaudio2_7=n,b и winetricks xact." },
  { code: "DX12_UNSUPPORTED", severity: "critical", re: /d3d12.*not supported/i, title: "DirectX 12 не поддерживается текущим бэкендом", fix: "На Apple Silicon включите D3DMetal (GPTK), на Hackintosh используйте DX11 + DXMT." },
  { code: "MOLTENVK_ERROR", severity: "critical", re: /(mvk-error|err:vulkan)/i, title: "Ошибка Vulkan / MoltenVK", fix: "Обновите MoltenVK (brew upgrade molten-vk) или выберите DXMT." },
];

function renderIssues(issues) {
  if (!issues.length) {
    $("logIssuesList").innerHTML = `<div class="issue-card info"><div class="issue-title">Известных ошибок не найдено</div><div class="muted small">Лог выглядит чистым.</div></div>`;
    return;
  }
  $("logIssuesList").innerHTML = issues
    .map(
      (i) => `<div class="issue-card ${i.severity}"><div class="issue-title">[${i.severity.toUpperCase()}] ${i.title}</div><div class="muted small">${escapeHTML(i.evidence || "")}</div><div class="issue-fix">→ ${i.fix}</div></div>`
    )
    .join("");
}

$("sampleLogBtn").addEventListener("click", () => {
  $("logInput").value = [
    "0024:err:module:import_dll Library vcruntime140.dll not found",
    "0024:warn:xaudio:coreaudio underrun detected on output stream",
    "0024:err:vulkan:mvk-error VK_ERROR_DEVICE_LOST during pipeline submit",
  ].join("\n");
});

$("analyzeLogBtn").addEventListener("click", async () => {
  const log_text = $("logInput").value || "";
  if (!log_text.trim()) return toast("Вставьте текст лога");
  if (state.demoMode) {
    const found = DEMO_ISSUE_RULES.filter((r) => r.re.test(log_text)).map((r) => ({
      severity: r.severity,
      title: r.title,
      evidence: (log_text.split("\n").find((l) => r.re.test(l)) || "").trim(),
      fix: r.fix,
    }));
    return renderIssues(found);
  }
  const res = await apiFetch("/api/analyze", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ log_text }),
  });
  renderIssues(res.issues || []);
});

$("clearShadersBtn").addEventListener("click", async () => {
  if (state.demoMode) {
    state.shaders = [{ scope: "total", file_count: 0, size_mb: 0 }];
    renderShaders();
    return toast("Шейдерный кэш очищен (Preview)");
  }
  const res = await apiFetch("/api/shaders", { method: "DELETE" });
  toast(`Удалено файлов: ${res.removed}`);
  loadAllData();
});

$("scanGamesBtn").addEventListener("click", async () => {
  if (state.demoMode) {
    $("scanResultsBox").innerHTML = `<div class="issue-card info"><div class="issue-title">[steam] The Witcher 3: Wild Hunt</div><div class="issue-fix">Найдено совпадение в базе: Platinum · DXMT</div></div><div class="issue-card info"><div class="issue-title">[heroic] Hades</div><div class="issue-fix">Найдено совпадение в базе: Platinum · DXMT</div></div>`;
    return toast("Демо-результат сканирования");
  }
  const res = await apiFetch("/api/scan", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ source: "all", import: true }),
  });
  const list = res.discovered || [];
  $("scanResultsBox").innerHTML = list.length
    ? list.map((g) => `<div class="issue-card info"><div class="issue-title">[${g.source}] ${escapeHTML(g.title)}</div><div class="issue-fix">Rating: ${escapeHTML(g.rating)} · Backend: ${g.recommended_backend}</div></div>`).join("")
    : `<div class="muted small">Новые игры в Steam/Heroic не найдены.</div>`;
  loadAllData();
});

$("exportReportBtn").addEventListener("click", async () => {
  let md = "";
  if (state.demoMode) {
    const p = state.status.profile;
    md = `# MAC-TONIUM Diagnostic Report v2.2.0\n\n- OS: ${p.os_name} ${p.os_version} (${p.arch})\n- CPU: ${p.cpu_brand}\n- Hackintosh: ${p.is_hackintosh}\n- Backend: ${p.recommended_backend.toUpperCase()}\n`;
  } else {
    const res = await apiFetch("/api/report", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mock: state.selectedProfile !== "live" ? state.selectedProfile : null }),
    });
    md = res.markdown || "";
  }
  try { await navigator.clipboard.writeText(md); toast("Отчёт скопирован в буфер (.md)"); } catch { toast("Отчёт сформирован"); }
});

applyLang();
loadAllData().then(generatePlan);
