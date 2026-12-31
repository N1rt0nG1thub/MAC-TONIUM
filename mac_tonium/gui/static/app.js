/* MAC-TONIUM v2.7.0 Interactive Launcher UI (Live API + Standalone Preview Mode) */

const I18N = {
  ru: {
    brand_sub: "Proton для macOS",
    cmd_search: "Быстрый поиск…",
    nav_overview: "Обзор",
    nav_performance: "Производительность",
    nav_library: "Библиотека",
    nav_fixes: "База игр",
    nav_prefixes: "Префиксы",
    nav_runtimes: "Компоненты",
    nav_diagnostics: "Диагностика",
    nav_settings: "Настройки",
    sim_profile: "Профиль железа",
    prof_live: "Текущая система",
    update_client: "Обновить MAC-TONIUM",
    quick_optimize: "⚡ Ускорить",
    add_game: "+ Добавить игру",
    rec_backend: "Рекомендуемый бэкенд",
    notes_title: "Диагностика и рекомендации",
    quick_launch: "Генератор команды запуска (Proton-style)",
    build_plan: "План",
    copy: "Копировать",
    perf_title: "Аппаратное ускорение и оптимизация",
    perf_desc: "Автоматический расчёт потоков компиляции шейдеров, VRAM, прогрев кэша в RAM и очистка префиксов.",
    perf_active_tweaks: "Активные системные оптимизации",
    perf_bench_title: "Результаты бенчмарка и прогрева",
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
      performance: ["Производительность и тюнинг", "Реальная оптимизация потоков, VRAM, префиксов и шейдерного кэша"],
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
    cmd_search: "Quick search…",
    nav_overview: "Overview",
    nav_performance: "Performance",
    nav_library: "Library",
    nav_fixes: "Game DB",
    nav_prefixes: "Prefixes",
    nav_runtimes: "Runtimes",
    nav_diagnostics: "Diagnostics",
    nav_settings: "Settings",
    sim_profile: "Hardware profile",
    prof_live: "Current host",
    update_client: "Update MAC-TONIUM",
    quick_optimize: "⚡ Boost Now",
    add_game: "+ Add Game",
    rec_backend: "Recommended backend",
    notes_title: "Diagnostics & Notes",
    quick_launch: "Proton-style Launch Command Builder",
    build_plan: "Plan",
    copy: "Copy",
    perf_title: "Hardware Acceleration & Engine Tuning",
    perf_desc: "Dynamic shader compiler threads, VRAM auto-sizing, RAM page-cache pre-warming & prefix cleanup.",
    perf_active_tweaks: "Active System Optimizations",
    perf_bench_title: "Benchmark & Pre-warm Results",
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
      performance: ["Performance & Tuning", "Real thread scheduling, VRAM sizing, prefix cleanup & shader pre-warming"],
      library: ["Game Library", "Manage Windows games and launch plans"],
      fixes: ["Game Compatibility DB", "Curated DXMT / D3DMetal / DXVK & winetricks profiles"],
      prefixes: ["Prefixes (Bottles)", "Isolated Windows drive_c environments"],
      runtimes: ["Runtime Components", "Wine, DXMT, D3DMetal (GPTK), DXVK-macOS, MoltenVK, Winetricks"],
      diagnostics: ["Diagnostics & Tuning", "Wine/Metal crash log analyzer, shader cache & Steam/Heroic scanner"],
      settings: ["MAC-TONIUM Settings", "Global Proton-style flags & Hackintosh Safe Mode"],
    },
  },
};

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
    bootloader: "OpenCore", bootloader_version: "REL-099", hackintosh_kexts: ["Lilu", "WhateverGreen", "VirtualSMC"],
    rosetta2_installed: false, avx2_supported: true, recommended_backend: "dxvk",
    primary_gpu: { name: "Intel UHD Graphics 630", vendor: "intel", vram_mb: 1536, metal_version: "metal2" },
    notes: ["Hackintosh (OpenCore) на встроенной Intel UHD 630.", "Рекомендуется DXVK-macOS + лёгкие DX9/DX11 игры."],
    warnings: ["Для iGPU лучше отключить тяжёлые шейдеры и выставить 720p."],
  },
  "intel-mac": {
    os_name: "macOS", os_version: "14.6", os_major: 14, arch: "x86_64",
    cpu_brand: "Intel Core i9-9880H", cpu_cores: 8, memory_gb: 16, model_identifier: "MacBookPro16,1",
    platform_kind: "intel_mac", is_macos: true, is_apple_silicon: false, is_hackintosh: false,
    rosetta2_installed: false, avx2_supported: true, recommended_backend: "dxvk",
    primary_gpu: { name: "AMD Radeon Pro 5500M", vendor: "amd", vram_mb: 4096, metal_version: "metal2" },
    notes: ["Intel Mac с AMD Radeon Pro 5500M: оптимален DXVK-macOS + MoltenVK."],
    warnings: [],
  },
};

const DEMO_RUNTIMES = [
  { id: "wine", name: "Wine (CrossOver / Gcenx)", installed: true, path: "/Applications/CrossOver.app/Contents/SharedSupport/CrossOver/bin/wine64", description: "Основной Windows API транслятор" },
  { id: "dxmt", name: "DXMT (D3D11 → Metal)", installed: true, path: "~/Library/Application Support/MAC-TONIUM/runtimes/dxmt", description: "Высокопроизводительный open-source D3D11 поверх Metal" },
  { id: "d3dmetal", name: "D3DMetal (Apple GPTK)", installed: true, apple_silicon_only: true, path: "/Library/Frameworks/D3DMetal.framework", description: "Официальный DX11/DX12 транслятор Apple" },
  { id: "dxvk", name: "DXVK-macOS", installed: true, path: "~/Library/Application Support/MAC-TONIUM/runtimes/dxvk", description: "Direct3D 9/10/11 поверх Vulkan (MoltenVK)" },
  { id: "moltenvk", name: "MoltenVK", installed: true, path: "/opt/homebrew/lib/libMoltenVK.dylib", description: "Транслятор Vulkan → Apple Metal" },
  { id: "winetricks", name: "Winetricks", installed: true, path: "/opt/homebrew/bin/winetricks", description: "Установка vcrun, dxvk, шрифтов и кодеков" },
];

const DEMO_FIXES = [
  { id: "witcher3", title: "The Witcher 3: Wild Hunt", rating: "platinum", recommended_backend: "dxmt", hackintosh_backend: "dxmt", winetricks: ["vcrun2022"], dll_overrides: {}, notes: "DX11 (--launcher-skip) идеально работает на DXMT." },
  { id: "cyberpunk2077", title: "Cyberpunk 2077", rating: "gold", recommended_backend: "d3dmetal", hackintosh_backend: "dxmt", winetricks: ["vcrun2022"], dll_overrides: {}, notes: "Apple Silicon: D3DMetal; Hackintosh AMD: DXMT + FSR." },
  { id: "eldenring", title: "Elden Ring", rating: "gold", recommended_backend: "d3dmetal", hackintosh_backend: "dxvk", winetricks: ["vcrun2022"], dll_overrides: {}, notes: "Одиночный режим с отключённым EAC." },
  { id: "gta5", title: "Grand Theft Auto V", rating: "gold", recommended_backend: "dxvk", hackintosh_backend: "dxvk", winetricks: ["vcrun2019"], dll_overrides: {}, notes: "Сюжетный режим; DXVK даёт ровный frame-time." },
  { id: "skyrimse", title: "Skyrim Special Edition", rating: "platinum", recommended_backend: "dxmt", hackintosh_backend: "dxmt", winetricks: ["vcrun2022", "xact"], dll_overrides: { xaudio2_7: "n,b" }, notes: "xaudio2_7=n,b убирает хрип звука." },
];

const state = {
  lang: "ru",
  activeTab: "overview",
  selectedProfile: "live",
  demoMode: false,
  status: null,
  games: [],
  fixes: [],
  prefixes: [],
  shaders: [],
  telemetry: null,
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
  ratingFilter: "all",
  lastInspectorCmd: "",
};

const $ = (id) => document.getElementById(id);

function toast(msg) {
  const el = $("toast");
  el.textContent = msg;
  el.hidden = false;
  clearTimeout(toast._t);
  toast._t = setTimeout(() => { el.hidden = true; }, 3200);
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
    const key = el.dataset.i18n;
    if (dict[key]) el.textContent = dict[key];
  });
  $("langRu").classList.toggle("active", state.lang === "ru");
  $("langEn").classList.toggle("active", state.lang === "en");
  const [title, sub] = dict.titles[state.activeTab] || dict.titles.overview;
  $("pageTitle").textContent = title;
  $("pageSubtitle").textContent = sub;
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
  $("versionChip").textContent = `v${s.version || "3.2.0"}`;
  $("heroCpu").textContent = `${p.cpu_brand || "CPU"} · ${p.memory_gb || "?"} GB RAM`;
  const gpu = p.primary_gpu;
  $("heroGpu").textContent = gpu
    ? `${gpu.name} (${gpu.metal_version || "Metal"}, ${gpu.vram_mb || "?"} MB VRAM)`
    : "GPU: Integrated / Unknown";
  $("heroBackend").textContent = (p.recommended_backend || "dxmt").toUpperCase();
  $("heroMetal").textContent = gpu ? (gpu.metal_version || "Metal").toUpperCase() : "Metal";

  const badges = [`<span class="chip">${p.os_name} ${p.os_version} (${p.arch})</span>`];
  if (p.is_apple_silicon) badges.push(`<span class="chip chip-silicon">Apple Silicon</span>`);
  if (p.is_hackintosh) badges.push(`<span class="chip chip-hack">Hackintosh · ${p.bootloader || "OpenCore"}</span>`);
  if (p.rosetta2_installed) badges.push(`<span class="chip chip-ok">Rosetta 2</span>`);
  if (p.avx2_supported) badges.push(`<span class="chip chip-ok">AVX2</span>`);
  $("heroBadges").innerHTML = badges.join("");

  const installedCount = (s.runtimes || []).filter((r) => r.installed).length;
  const t = state.telemetry || {};
  $("statsGrid").innerHTML = [
    ["RAM", `${p.memory_gb || 0} GB`],
    ["CPU / Compiler", `${p.cpu_cores || 0} cores · ${t.compiler_threads || Math.max(2, Math.floor((p.cpu_cores || 4) / 2))} thr`],
    ["Auto VRAM", `${t.vram_mb || 4096} MB`],
    ["Runtimes", `${installedCount} / ${(s.runtimes || []).length}`],
    ["Prefixes / Games", `${state.prefixes.length} / ${state.games.length}`],
  ]
    .map(([k, v]) => `<div class="stat-card"><div class="stat-label">${k}</div><div class="stat-val">${v}</div></div>`)
    .join("");

  const list = [];
  (p.notes || []).forEach((n) => list.push(`<li>${n}</li>`));
  (p.warnings || []).forEach((w) => list.push(`<li class="warn">⚠ ${w}</li>`));
  if (!list.length) list.push(`<li class="muted">Система готова к запуску игр.</li>`);
  $("notesList").innerHTML = list.join("");
}

function renderPerformance() {
  const t = state.telemetry || {
    compiler_threads: 4,
    vram_mb: 8192,
    shader_cache_mb: 0,
    shader_cache_files: 0,
    prefix_count: state.prefixes.length,
    optimizations: [
      "Hardware-tuned compiler threads",
      "Unified/GPU VRAM auto-sizing",
      "Wine staging RT priority + MALLOC_NANO_ZONE",
      "Zero-logging runtime (WINEDEBUG=-all, MVK_LOG=0)",
      "OS page-cache shader pre-warming",
      "caffeinate + taskpolicy -B (macOS)",
    ],
  };

  $("perfTelemetryGrid").innerHTML = [
    ["Shader Compiler Threads", `${t.compiler_threads}`],
    ["Direct3D Auto VRAM", `${t.vram_mb} MB`],
    ["Shader Cache", `${(t.shader_cache_mb || 0).toFixed(2)} MB (${t.shader_cache_files || 0})`],
    ["Managed Prefixes", `${t.prefix_count ?? state.prefixes.length}`],
  ]
    .map(([k, v]) => `<div class="stat-card"><div class="stat-label">${k}</div><div class="stat-val">${v}</div></div>`)
    .join("");

  $("perfTweaksList").innerHTML = (t.optimizations || [])
    .map((item) => `<li>✓ ${item}</li>`)
    .join("");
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
          <div class="item-title">${g.title}</div>
          <span class="rating rating-${g.rating || "unknown"}">${g.rating || "unknown"}</span>
        </div>
        <div class="item-meta">${g.exe_path}</div>
        <div class="hero-badges">
          <span class="chip">prefix: ${g.prefix}</span>
          <span class="chip chip-version">${g.backend}</span>
        </div>
        ${g.notes ? `<div class="muted small">${g.notes}</div>` : ""}
        <div class="item-actions">
          <button class="btn btn-primary btn-sm" onclick="planFromLibrary('${g.id}')">Запуск / План</button>
          <button class="btn btn-ghost btn-sm" onclick="inspectGame('${g.id}')">Детали</button>
          <button class="btn btn-danger btn-sm" onclick="deleteGame('${g.id}')">Удалить</button>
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
          <div class="item-title">${p.name}</div>
          <span class="chip">${p.win_version}</span>
        </div>
        <div class="item-meta">${p.path}</div>
        <div class="hero-badges">
          <span class="chip chip-version">${p.backend}</span>
          <span class="chip">${(p.size_mb ?? 0).toFixed(2)} MB</span>
        </div>
        <div class="item-actions">
          <button class="btn btn-accent btn-sm" onclick="optimizePrefix('${p.name}')">⚡ Оптимизировать</button>
          <button class="btn btn-ghost btn-sm" onclick="backupPrefixSaves('${p.name}')">💾 Бэкап</button>
          <button class="btn btn-danger btn-sm" onclick="deletePrefix('${p.name}')">Удалить</button>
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
        <div class="item-meta">${r.path || (r.manifest && r.manifest.brew) || ""}</div>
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
  renderPerformance();
  renderGames();
  renderFixes();
  renderPrefixes();
  renderRuntimes();
  renderShaders();
  renderSettings();
}

async function loadAllData() {
  const mockParam = state.selectedProfile !== "live" ? `?mock=${encodeURIComponent(state.selectedProfile)}` : "";
  try {
    if (window.location.protocol === "file:") throw new Error("file-preview");
    const dash = await apiFetch(`/api/dashboard${mockParam}`);
    state.demoMode = false;
    state.status = {
      app: dash.app,
      version: dash.version,
      profile: dash.profile,
      runtimes: dash.runtimes,
      config: dash.config,
      paths: dash.paths,
    };
    state.config = dash.config;
    state.games = dash.games || [];
    state.fixes = dash.fixes || [];
    state.prefixes = dash.prefixes || [];
    state.shaders = dash.caches || [];
    state.telemetry = dash.telemetry || null;
    $("modeBadge").textContent = "LIVE API";
    $("modeBadge").classList.remove("demo");
  } catch {
    state.demoMode = true;
    const key = state.selectedProfile === "live" ? "hackintosh-amd" : state.selectedProfile;
    const prof = DEMO_PROFILES[key] || DEMO_PROFILES["apple-silicon"];
    state.status = { version: "3.2.0", profile: prof, runtimes: DEMO_RUNTIMES, config: state.config };
    state.shaders = [{ scope: "total", file_count: 14, size_mb: 84.3 }];
    state.telemetry = {
      compiler_threads: Math.max(2, Math.floor((prof.cpu_cores || 8) / 2)),
      vram_mb: (prof.primary_gpu && prof.primary_gpu.vram_mb) || 8192,
      shader_cache_mb: 84.3,
      shader_cache_files: 14,
      prefix_count: state.prefixes.length || 1,
      optimizations: [
        "Hardware-tuned compiler threads",
        "Unified/GPU VRAM auto-sizing",
        "Wine staging RT priority + MALLOC_NANO_ZONE",
        "Zero-logging runtime (WINEDEBUG=-all, MVK_LOG=0)",
        "OS page-cache shader pre-warming",
        "caffeinate + taskpolicy -B (macOS)",
      ],
    };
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
}

async function generatePlan() {
  const target = $("quickExeInput").value.trim();
  const backend = $("quickBackendSelect").value;
  const preset = $("quickPresetSelect").value;
  if (!target) return;
  if (state.demoMode) {
    const p = state.status.profile;
    const resolved = backend === "auto" ? p.recommended_backend : backend;
    const safe = p.is_hackintosh || preset === "hackintosh-stable" ? "1" : "0";
    $("quickPlanBox").textContent =
      `MACTONIUM_BACKEND_RESOLVED=${resolved} MACTONIUM_PRESET=${preset} MACTONIUM_HACKINTOSH=${safe} WINEMSYNC=${preset === "hackintosh-stable" ? "0" : "1"} WINEESYNC=1 WINEPREFIX=~/Library/Application\\ Support/MAC-TONIUM/prefixes/default wine64 "${target}"`;
    $("quickPlanMeta").textContent = `Resolved: ${resolved.toUpperCase()} · Preset: ${preset} · Hackintosh safe: ${safe === "1" ? "ON" : "OFF"}`;
    return;
  }
  try {
    const data = await apiFetch("/api/launch/plan", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        target,
        backend,
        preset,
        mock: state.selectedProfile !== "live" ? state.selectedProfile : null,
      }),
    });
    $("quickPlanBox").textContent = data.plan.shell_command;
    $("quickPlanMeta").textContent = `Resolved: ${data.plan.backend.toUpperCase()} · Preset: ${preset} · Prefix: ${data.plan.prefix.name}`;
  } catch (err) {
    toast(err.message);
  }
}

window.planFromLibrary = (gameId) => {
  const g = state.games.find((x) => x.id === gameId);
  if (!g) return;
  $("quickExeInput").value = g.exe_path;
  $("quickBackendSelect").value = g.backend || "auto";
  switchTab("overview");
  generatePlan();
};

window.inspectGame = async (gameId) => {
  const g = state.games.find((x) => x.id === gameId);
  if (!g) return;
  $("inspectorTitle").textContent = g.title;
  if (state.demoMode) {
    state.lastInspectorCmd = `wine64 "${g.exe_path}"`;
    $("inspectorBody").innerHTML = `
      <div class="hero-badges">
        <span class="rating rating-${g.rating || "unknown"}">${g.rating || "unknown"}</span>
        <span class="chip">${g.backend}</span>
        <span class="chip">prefix: ${g.prefix}</span>
      </div>
      <div class="item-meta">${g.exe_path}</div>
      <pre class="code-box">${state.lastInspectorCmd}</pre>`;
    $("gameInspectorModal").hidden = false;
    return;
  }
  try {
    const data = await apiFetch("/api/launch/plan", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        target: g.id,
        mock: state.selectedProfile !== "live" ? state.selectedProfile : null,
      }),
    });
    const plan = data.plan;
    state.lastInspectorCmd = plan.shell_command;
    const ac = plan.anticheat || {};
    $("inspectorBody").innerHTML = `
      <div class="hero-badges">
        <span class="rating rating-${g.rating || "unknown"}">${g.rating || "unknown"}</span>
        <span class="chip chip-silicon">Backend: ${plan.backend.toUpperCase()}</span>
        <span class="chip">Engine: ${plan.detected_engine || "Generic"}</span>
        <span class="chip ${ac.status === "blocked" ? "chip-miss" : "chip-ok"}">Anti-Cheat: ${ac.status || "none"}</span>
      </div>
      <div class="item-meta">Prefix: ${plan.prefix.name} · Wine: ${plan.wine_binary}</div>
      ${plan.winetricks_hints && plan.winetricks_hints.length ? `<div class="small muted">Winetricks: ${plan.winetricks_hints.join(", ")}</div>` : ""}
      <pre class="code-box">${plan.shell_command}</pre>`;
    $("gameInspectorModal").hidden = false;
  } catch (err) {
    toast(err.message);
  }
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

window.optimizePrefix = async (name) => {
  if (state.demoMode) return toast(`Префикс '${name}' оптимизирован (Preview)`);
  try {
    const res = await apiFetch("/api/prefixes/optimize", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name,
        mock: state.selectedProfile !== "live" ? state.selectedProfile : null,
      }),
    });
    const opt = res.optimized;
    toast(`Префикс '${opt.prefix}' оптимизирован: VRAM ${opt.vram_mb} MB, очищено ${opt.removed_files} файлов`);
    loadAllData();
  } catch (err) {
    toast(err.message);
  }
};

window.backupPrefixSaves = async (name) => {
  if (state.demoMode) return toast(`Бэкап сохранений '${name}' создан (Preview)`);
  try {
    const res = await apiFetch("/api/saves/backup", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ prefix: name }),
    });
    const b = res.backup;
    toast(`Бэкап сохранён: ${b.file_count || 0} файлов`);
  } catch (err) {
    toast(err.message);
  }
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

async function runFullOptimization() {
  if (state.demoMode) {
    $("benchResultBox").textContent = "Preview mode: Prefix registry optimized + Shader cache pre-warmed in 12.4 ms.";
    return toast("Полная оптимизация завершена (Preview)");
  }
  try {
    const [optRes, warmRes] = await Promise.all([
      apiFetch("/api/prefixes/optimize", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mock: state.selectedProfile !== "live" ? state.selectedProfile : null }),
      }),
      apiFetch("/api/shaders/prewarm", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({}),
      }),
    ]);
    const o = optRes.optimized;
    const w = warmRes.prewarm;
    $("benchResultBox").textContent =
      `[OK] Префикс '${o.prefix}': VRAM=${o.vram_mb} MB, удалено temp-файлов: ${o.removed_files} (${o.freed_mb} MB)\n` +
      `[OK] Шейдерный кэш прогрет: ${w.files_warmed} файлов (${w.size_mb} MB) за ${w.duration_ms} ms`;
    toast("⚡ Оптимизация и прогрев завершены!");
    loadAllData();
  } catch (err) {
    toast(err.message);
  }
}

async function runBenchmark() {
  if (state.demoMode) {
    $("benchResultBox").textContent = "Preview benchmark: 260+ recipes loaded in 1.2 ms · 100 O(1) lookups in 0.4 ms";
    return toast("Бенчмарк завершён (Preview)");
  }
  try {
    const res = await apiFetch("/api/perf/benchmark", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({}),
    });
    const b = res.benchmark;
    $("benchResultBox").textContent =
      `Загружено профилей игр: ${b.recipes_loaded} (${b.load_ms} ms)\n` +
      `Выполнено поисков (O(1) индекс): ${b.lookups} (совпадений: ${b.lookup_hits})\n` +
      `Суммарное время: ${b.lookup_total_ms} ms (${b.avg_lookup_us} µs / запрос)`;
    toast(`Бенчмарк: ${b.avg_lookup_us} µs/запрос`);
  } catch (err) {
    toast(err.message);
  }
}

async function prewarmShaders() {
  if (state.demoMode) return toast("Шейдерный кэш прогрет в RAM (Preview)");
  try {
    const res = await apiFetch("/api/shaders/prewarm", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({}),
    });
    const w = res.prewarm;
    if ($("benchResultBox")) {
      $("benchResultBox").textContent = `Прогрето файлов: ${w.files_warmed} (${w.size_mb} MB) за ${w.duration_ms} ms`;
    }
    toast(`Прогрето ${w.files_warmed} файлов (${w.duration_ms} ms)`);
  } catch (err) {
    toast(err.message);
  }
}

async function prepareCs2() {
  if (state.demoMode) {
    $("quickExeInput").value = "C:\\Program Files (x86)\\Steam\\steamapps\\common\\Counter-Strike Global Offensive\\game\\bin\\win64\\cs2.exe";
    $("quickPresetSelect").value = "competitive";
    switchTab("overview");
    generatePlan();
    return toast("CS2 настроен (Preview): -dx11 + competitive + mac_tonium.cfg");
  }
  try {
    const res = await apiFetch("/api/cs2/prepare", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mock: state.selectedProfile !== "live" ? state.selectedProfile : null }),
    });
    const plan = res.plan;
    $("quickExeInput").value = plan.target;
    $("quickPresetSelect").value = "competitive";
    $("quickPlanBox").textContent = plan.shell_command;
    const vacBadge = res.steam_in_prefix_launch ? "Steam-in-Prefix" : "Direct Mode";
    $("quickPlanMeta").textContent = `CS2 ${vacBadge} · ${plan.backend.toUpperCase()} (${res.readiness.rhi_flag}) · Prefix: ${plan.prefix.name}`;
    switchTab("overview");
    toast("🎯 CS2 готов к запуску! Префикс, Steam LaunchOptions, конфиг и шейдеры настроены.");
    loadAllData();
  } catch (err) {
    toast(err.message);
  }
}

async function prepareFortnite() {
  if (state.demoMode) {
    $("quickExeInput").value = "C:\\Program Files\\Epic Games\\Fortnite\\FortniteGame\\Binaries\\Win64\\FortniteClient-Win64-Shipping.exe";
    $("quickPresetSelect").value = "performance";
    switchTab("overview");
    generatePlan();
    return toast("Fortnite UE5 настроен (Preview): D3DMetal/DXMT + GameUserSettings.ini");
  }
  try {
    const res = await apiFetch("/api/fortnite/prepare", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mock: state.selectedProfile !== "live" ? state.selectedProfile : null }),
    });
    const plan = res.plan;
    $("quickExeInput").value = plan.target;
    $("quickPresetSelect").value = "performance";
    $("quickPlanBox").textContent = `${plan.shell_command}\n\n# ${res.readiness.risk_warning || ""}`;
    $("quickPlanMeta").textContent = `Fortnite UE5 Ready · ${plan.backend.toUpperCase()} · Prefix: ${plan.prefix.name} · EAC Runtime: ${res.readiness.eac_runtime_installed ? "OK" : "missing"}`;
    switchTab("overview");
    toast("🛡 Fortnite префикс и UE5-конфиг настроены! Для онлайн-матчей используйте --cloud.");
    loadAllData();
  } catch (err) {
    toast(err.message);
  }
}

// Command Palette (Ctrl+K / Cmd+K)
function openCmdPalette() {
  $("cmdPaletteModal").hidden = false;
  $("cmdPaletteInput").value = "";
  renderCmdResults("");
  setTimeout(() => $("cmdPaletteInput").focus(), 20);
}
function closeCmdPalette() {
  $("cmdPaletteModal").hidden = true;
}
function renderCmdResults(query) {
  const q = (query || "").trim().toLowerCase();
  const actions = [
    { title: "🎯 Counter-Strike 2: Подготовить и настроить (VAC)", sub: "Action · Native CS2", run: () => prepareCs2() },
    { title: "🛡 Fortnite: Подготовить UE5-префикс и конфиг", sub: "Action · Native Fortnite", run: () => prepareFortnite() },
    { title: "⚡ Полная оптимизация (Префикс + Шейдеры)", sub: "Action · Performance", run: () => { switchTab("performance"); runFullOptimization(); } },
    { title: "⏱ Запустить бенчмарк MAC-TONIUM", sub: "Action · Performance", run: () => { switchTab("performance"); runBenchmark(); } },
    { title: "+ Добавить Windows-игру", sub: "Action · Library", run: () => { $("addGameModal").hidden = false; } },
    { title: "🔍 Открыть базу совместимости игр", sub: "Tab · Fixes DB", run: () => switchTab("fixes") },
    { title: "🧪 Открыть диагностику логов", sub: "Tab · Diagnostics", run: () => switchTab("diagnostics") },
    ...state.games.map((g) => ({
      title: `🎮 ${g.title}`,
      sub: `Library · ${g.backend} · ${g.prefix}`,
      run: () => window.planFromLibrary(g.id),
    })),
    ...state.fixes.slice(0, 40).map((f) => ({
      title: `📘 ${f.title}`,
      sub: `Game DB · ${f.rating.toUpperCase()} · ${f.recommended_backend.toUpperCase()}`,
      run: () => { switchTab("fixes"); $("fixesSearch").value = f.title; renderFixes(); },
    })),
  ];

  const matched = actions.filter((a) => !q || a.title.toLowerCase().includes(q) || a.sub.toLowerCase().includes(q)).slice(0, 14);
  const box = $("cmdPaletteResults");
  box.innerHTML = "";
  matched.forEach((item) => {
    const row = document.createElement("div");
    row.className = "cmd-item";
    row.innerHTML = `<div><div class="cmd-item-title">${item.title}</div><div class="cmd-item-sub">${item.sub}</div></div>`;
    row.addEventListener("click", () => {
      closeCmdPalette();
      item.run();
    });
    box.appendChild(row);
  });
}

// Event wiring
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

// Performance & Command Palette wiring
$("prepareCs2Btn").addEventListener("click", prepareCs2);
$("prepareFortniteBtn").addEventListener("click", prepareFortnite);
$("quickOptimizeBtn").addEventListener("click", runFullOptimization);
$("optimizeAllBtn").addEventListener("click", runFullOptimization);
$("runBenchBtn").addEventListener("click", runBenchmark);
$("prewarmPerfBtn").addEventListener("click", prewarmShaders);
$("prewarmShadersBtn").addEventListener("click", prewarmShaders);

$("cmdPaletteBtn").addEventListener("click", openCmdPalette);
$("cmdPaletteInput").addEventListener("input", (e) => renderCmdResults(e.target.value));
$("cmdPaletteModal").addEventListener("click", (e) => { if (e.target === $("cmdPaletteModal")) closeCmdPalette(); });
document.addEventListener("keydown", (e) => {
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
    e.preventDefault();
    if ($("cmdPaletteModal").hidden) openCmdPalette();
    else closeCmdPalette();
  } else if (e.key === "Escape") {
    closeCmdPalette();
    $("addGameModal").hidden = true;
    $("gameInspectorModal").hidden = true;
  }
});

// Inspector modal
$("closeInspectorBtn").addEventListener("click", () => { $("gameInspectorModal").hidden = true; });
$("closeInspectorFooterBtn").addEventListener("click", () => { $("gameInspectorModal").hidden = true; });
$("copyInspectorCmdBtn").addEventListener("click", async () => {
  try { await navigator.clipboard.writeText(state.lastInspectorCmd || ""); toast("Команда скопирована!"); } catch { toast("Скопируйте вручную"); }
});

// Add Game Modal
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

// Diagnostics handlers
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
      (i) => `<div class="issue-card ${i.severity}"><div class="issue-title">[${i.severity.toUpperCase()}] ${i.title}</div><div class="muted small">${i.evidence || ""}</div><div class="issue-fix">→ ${i.fix}</div></div>`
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
    ? list.map((g) => `<div class="issue-card info"><div class="issue-title">[${g.source}] ${g.title}</div><div class="issue-fix">Rating: ${g.rating} · Backend: ${g.recommended_backend}</div></div>`).join("")
    : `<div class="muted small">Новые игры в Steam/Heroic не найдены.</div>`;
  loadAllData();
});

$("exportReportBtn").addEventListener("click", async () => {
  let md = "";
  if (state.demoMode) {
    const p = state.status.profile;
    md = `# MAC-TONIUM Diagnostic Report v2.7.0\n\n- OS: ${p.os_name} ${p.os_version} (${p.arch})\n- CPU: ${p.cpu_brand}\n- Hackintosh: ${p.is_hackintosh}\n- Backend: ${p.recommended_backend.toUpperCase()}\n`;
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

// ============================================================
// v3.3.0: Snowfall, Liquid Glass FPS Overlay (F9) & Self-Update
// ============================================================

(function initSnowfall() {
  const canvas = $("snowCanvas");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  let snowEnabled = localStorage.getItem("mactonium_snow") !== "off";
  const flakes = [];
  const FLAKE_COUNT = 58;

  function resize() {
    canvas.width = window.innerWidth;
    canvas.height = window.innerHeight;
  }
  window.addEventListener("resize", resize);
  resize();

  for (let i = 0; i < FLAKE_COUNT; i++) {
    flakes.push({
      x: Math.random() * canvas.width,
      y: Math.random() * canvas.height,
      r: 1.2 + Math.random() * 2.4,
      vy: 0.45 + Math.random() * 0.9,
      vx: (Math.random() - 0.5) * 0.45,
      alpha: 0.25 + Math.random() * 0.45,
    });
  }

  function syncSnowUI() {
    canvas.classList.toggle("snow-off", !snowEnabled);
    const btn = $("snowToggleBtn");
    if (btn) btn.textContent = snowEnabled ? "❄️ Снег: ВКЛ" : "❄️ Снег: ВЫКЛ";
    const chk = $("setSnow");
    if (chk) chk.checked = snowEnabled;
  }

  function setSnow(on) {
    snowEnabled = Boolean(on);
    localStorage.setItem("mactonium_snow", snowEnabled ? "on" : "off");
    syncSnowUI();
  }

  if ($("snowToggleBtn")) {
    $("snowToggleBtn").addEventListener("click", () => {
      setSnow(!snowEnabled);
      toast(snowEnabled ? "Снежок включён ❄️" : "Снежок выключен");
    });
  }
  if ($("setSnow")) {
    $("setSnow").addEventListener("change", (e) => setSnow(e.target.checked));
  }
  syncSnowUI();

  function tick() {
    if (snowEnabled && ctx) {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      for (const f of flakes) {
        f.y += f.vy;
        f.x += f.vx + Math.sin(f.y * 0.015) * 0.25;
        if (f.y > canvas.height + 6) {
          f.y = -6;
          f.x = Math.random() * canvas.width;
        }
        if (f.x > canvas.width + 6) f.x = -6;
        if (f.x < -6) f.x = canvas.width + 6;
        ctx.beginPath();
        ctx.arc(f.x, f.y, f.r, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(226, 242, 255, ${f.alpha})`;
        ctx.fill();
      }
    }
    requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);
  if ($("genPlanBtn")) {
    $("genPlanBtn").addEventListener("click", () => {
      const acc = $("planAccordion");
      if (acc && !acc.open) acc.open = true;
    });
  }
})();

// Liquid Glass FPS Overlay (v3.4.0: F9 cycles Mini -> Standard -> Pro -> Off + 60s Benchmark CSV)
(function initFpsOverlay() {
  const overlay = $("fpsOverlay");
  const toggleBtn = $("fpsOverlayToggleBtn");
  if (!overlay) return;

  const MODES = ["off", "mini", "standard", "pro"];
  let modeIdx = 0;
  let frames = 0;
  let lastTick = performance.now();
  const history = new Array(18).fill(8.4);
  let benchRecording = false;
  let benchSamples = [];
  let benchTimer = null;

  function updateBars() {
    const barsEl = $("hudFpsBars");
    if (!barsEl) return;
    barsEl.innerHTML = history
      .map((ms) => {
        const h = Math.max(20, Math.min(100, Math.round((16.8 / Math.max(4, ms)) * 55)));
        return `<div class="fps-bar" style="height:${h}%"></div>`;
      })
      .join("");
  }

  async function applyMode(mode) {
    overlay.hidden = mode === "off";
    overlay.classList.remove("mode-mini", "mode-pro");
    if (mode === "mini") overlay.classList.add("mode-mini");
    if (mode === "pro") overlay.classList.add("mode-pro");

    if ($("hudModeLabel")) $("hudModeLabel").textContent = mode.toUpperCase();
    if ($("hudProPanel")) $("hudProPanel").hidden = mode !== "pro";
    if (toggleBtn) {
      const active = mode !== "off";
      toggleBtn.classList.toggle("btn-accent", active);
      toggleBtn.textContent = active ? `📊 HUD: ${mode.toUpperCase()} (F9)` : "📊 HUD (F9)";
    }
    if (mode !== "off") {
      const p = state.status?.profile;
      if (p) {
        if ($("hudBackendVal")) $("hudBackendVal").textContent = (p.recommended_backend || "dxmt").toUpperCase();
        if ($("hudGpuVal")) $("hudGpuVal").textContent = p.primary_gpu?.metal_version?.toUpperCase() || "Metal 3";
      }
      if (mode === "pro" && !state.demoMode) {
        try {
          const s = await apiFetch("/api/sensors");
          const sens = s.sensors;
          if (sens) {
            if ($("hudTempVal")) $("hudTempVal").textContent = `${sens.cpu_temp_c}°C / ${sens.gpu_temp_c}°C`;
            if ($("hudMemPowerVal")) $("hudMemPowerVal").textContent = `${sens.memory_used_gb} GB · ${sens.power_watts} W`;
          }
        } catch {}
      }
      updateBars();
    }
  }

  function cycleMode() {
    modeIdx = (modeIdx + 1) % MODES.length;
    const m = MODES[modeIdx];
    applyMode(m);
    toast(m === "off" ? "HUD скрыт" : `Liquid Glass HUD: ${m.toUpperCase()} (F9)`);
  }

  if (toggleBtn) toggleBtn.addEventListener("click", cycleMode);

  window.addEventListener("keydown", (e) => {
    const isHotkey = e.key === "F9" || ((e.metaKey || e.ctrlKey) && e.shiftKey && e.key.toLowerCase() === "f");
    if (isHotkey) {
      e.preventDefault();
      cycleMode();
    }
  });

  if ($("hudBenchBtn")) {
    $("hudBenchBtn").addEventListener("click", () => {
      if (benchRecording) return;
      benchRecording = true;
      benchSamples = [];
      let secs = 60;
      $("hudBenchBtn").disabled = true;
      $("hudBenchStatus").textContent = `Запись замера: ${secs}с…`;
      benchTimer = setInterval(async () => {
        secs--;
        if ($("hudBenchStatus")) $("hudBenchStatus").textContent = `Запись замера: ${secs}с… (${benchSamples.length} отсчётов)`;
        if (secs <= 0) {
          clearInterval(benchTimer);
          benchRecording = false;
          $("hudBenchBtn").disabled = false;
          const samples = benchSamples.length ? benchSamples : [60];
          try {
            const res = state.demoMode
              ? { summary: { avg_fps: 60, low_1_pct: 54, low_01_pct: 49, csv: "sample,fps,frametime_ms\n1,60,16.6\n" } }
              : await apiFetch("/api/perf/benchmark-summary", {
                  method: "POST",
                  headers: { "Content-Type": "application/json" },
                  body: JSON.stringify({ fps_samples: samples }),
                });
            const sum = res.summary;
            $("hudBenchStatus").textContent = `Avg: ${sum.avg_fps} | 1% Low: ${sum.low_1_pct} | 0.1% Low: ${sum.low_01_pct}`;
            const blob = new Blob([sum.csv], { type: "text/csv" });
            const a = document.createElement("a");
            a.href = URL.createObjectURL(blob);
            a.download = "mac-tonium-benchmark.csv";
            a.click();
            toast("Бенчмарк завершён! CSV сохранён.");
          } catch (err) {
            toast(`Ошибка замера: ${err.message}`);
          }
        }
      }, 1000);
    });
  }

  // Draggable overlay
  const dragHandle = $("fpsOverlayDrag");
  if (dragHandle) {
    let dragging = false, offX = 0, offY = 0;
    dragHandle.addEventListener("mousedown", (e) => {
      dragging = true;
      const rect = overlay.getBoundingClientRect();
      offX = e.clientX - rect.left;
      offY = e.clientY - rect.top;
    });
    window.addEventListener("mousemove", (e) => {
      if (!dragging) return;
      overlay.style.left = `${Math.max(8, e.clientX - offX)}px`;
      overlay.style.top = `${Math.max(8, e.clientY - offY)}px`;
      overlay.style.right = "auto";
    });
    window.addEventListener("mouseup", () => { dragging = false; });
  }

  function loop(now) {
    frames++;
    const elapsed = now - lastTick;
    if (elapsed >= 500) {
      const fps = Math.round((frames * 1000) / elapsed);
      const ft = Math.max(4.2, Math.min(16.8, Number((1000 / Math.max(1, fps)).toFixed(1))));
      if (benchRecording) benchSamples.push(fps);
      if (MODES[modeIdx] !== "off") {
        if ($("hudFpsVal")) $("hudFpsVal").textContent = String(fps);
        if ($("hudFrametimeVal")) $("hudFrametimeVal").textContent = `${ft} ms`;
        history.shift();
        history.push(ft);
        updateBars();
      }
      frames = 0;
      lastTick = now;
    }
    requestAnimationFrame(loop);
  }
  requestAnimationFrame(loop);
  if ($("genPlanBtn")) {
    $("genPlanBtn").addEventListener("click", () => {
      const acc = $("planAccordion");
      if (acc && !acc.open) acc.open = true;
    });
  }
})();

// v3.4.0: Kill Wine Button, Community Hub & Interactive Changelog
if ($("killWineBtn")) {
  $("killWineBtn").addEventListener("click", async () => {
    if (state.demoMode) return toast("wineserver -k выполнен (Preview)");
    try {
      await apiFetch("/api/wine/kill", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({}),
      });
      toast("Все процессы Wine/Game остановлены (wineserver -k)");
    } catch (err) {
      toast(`Ошибка: ${err.message}`);
    }
  });
}

(function initCommunityHub() {
  const grid = $("communityGrid");
  if (!grid) return;

  async function loadCommunity(tag = "all") {
    try {
      let recipes = [];
      if (state.demoMode) {
        recipes = [
          { title: "Counter-Strike 2 — Low Latency (+14 FPS)", author: "MAC-TONIUM Team", backend: "dxmt", metalfx: "quality", tags: ["Идёт 60+ FPS на M1", "Проверено в v3.4"] },
          { title: "Cyberpunk 2077 — Intel Mac + AMD Radeon Pro", author: "Hackintosh Community", backend: "dxmt", metalfx: "balanced", tags: ["Работает на Intel + AMD", "Проверено в v3.4"] },
        ];
      } else {
        const res = await apiFetch(`/api/community/recipes?tag=${encodeURIComponent(tag)}`);
        recipes = res.recipes || [];
      }
      grid.innerHTML = recipes
        .map(
          (r) => `
          <div class="card">
            <div class="card-head-row">
              <strong>${r.title}</strong>
              <span class="chip chip-ok">${(r.backend || "dxmt").toUpperCase()}</span>
            </div>
            <div class="muted small" style="margin:6px 0">Автор: ${r.author} · MetalFX: ${r.metalfx || "quality"}</div>
            <div class="hero-badges">${(r.tags || []).map((t) => `<span class="chip">${t}</span>`).join("")}</div>
          </div>`
        )
        .join("");
    } catch {}
  }

  document.querySelectorAll("#communityTagFilters .pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("#communityTagFilters .pill").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      loadCommunity(btn.dataset.tag || "all");
    });
  });

  if ($("exportPresetBtn")) {
    $("exportPresetBtn").addEventListener("click", async () => {
      const payload = {
        title: "My MAC-TONIUM Preset",
        backend: $("setBackend")?.value || "auto",
        preset: $("setPreset")?.value || "balanced",
        metalfx: $("setMetalfx")?.value || "quality",
        fps_limit: Number($("setFpsLimit")?.value || 0),
      };
      const res = state.demoMode
        ? { content: JSON.stringify({ format: "mactonium-preset-v1", ...payload }, null, 2) }
        : await apiFetch("/api/community/export", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload),
          });
      const blob = new Blob([res.content], { type: "application/json" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = "preset.mactonium";
      a.click();
      toast("Пресет экспортирован в preset.mactonium!");
    });
  }

  if ($("importPresetInput")) {
    $("importPresetInput").addEventListener("change", async (e) => {
      const file = e.target.files?.[0];
      if (!file) return;
      const text = await file.text();
      try {
        const res = state.demoMode
          ? { preset: JSON.parse(text) }
          : await apiFetch("/api/community/import", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ content: text }),
            });
        toast(`Импортирован пресет: ${res.preset.title || file.name}`);
      } catch (err) {
        toast(`Ошибка импорта: ${err.message}`);
      }
    });
  }

  loadCommunity();
  if ($("genPlanBtn")) {
    $("genPlanBtn").addEventListener("click", () => {
      const acc = $("planAccordion");
      if (acc && !acc.open) acc.open = true;
    });
  }
})();

// Client Self-Update Modal (Checks GitHub latest release, shows Changelog & downloads)
(function initSelfUpdater() {
  const modal = $("selfUpdateModal");
  const openBtn = $("sidebarUpdateBtn");
  const bodyEl = $("selfUpdateBody");
  const dlBtn = $("downloadUpdateBtn");
  if (!modal || !openBtn) return;

  function closeModal() { modal.hidden = true; }
  if ($("closeUpdateModalBtn")) $("closeUpdateModalBtn").addEventListener("click", closeModal);
  if ($("closeUpdateFooterBtn")) $("closeUpdateFooterBtn").addEventListener("click", closeModal);

  openBtn.addEventListener("click", async () => {
    modal.hidden = false;
    dlBtn.disabled = true;
    bodyEl.innerHTML = `<p class="muted small">Поиск последней версии MAC-TONIUM на GitHub…</p>`;
    try {
      let info;
      if (state.demoMode) {
        const resp = await fetch("https://api.github.com/repos/N1rt0nG1thub/MAC-TONIUM/releases/latest");
        const data = await resp.json();
        info = {
          current_version: "3.4.0",
          latest_version: (data.tag_name || "v3.4.0").replace(/^v/i, ""),
          release_name: data.name || "MAC-TONIUM",
          release_notes: data.body || "",
          asset_name: data.assets?.[0]?.name || "MAC-TONIUM.zip",
          download_url: data.assets?.[0]?.browser_download_url || data.zipball_url,
          update_available: false,
        };
      } else {
        const res = await apiFetch("/api/self-update/check");
        info = res.update;
      }
      const notesHtml = (info.release_notes || "Нет описания изменений.")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;");
      bodyEl.innerHTML = `
        <div class="stat-card" style="margin-bottom:10px">
          <div class="stat-label">Текущая версия → Последняя на GitHub</div>
          <div class="stat-value" style="font-size:18px">v${info.current_version} → v${info.latest_version}</div>
          <div class="muted small" style="margin-top:4px">${info.release_name}</div>
        </div>
        <div class="muted small" style="margin-bottom:6px">Список изменений (Changelog):</div>
        <div class="changelog-box">${notesHtml}</div>
        <div class="muted small" style="margin-top:8px">Файл для скачивания: <code>${info.asset_name}</code></div>
      `;
      dlBtn.disabled = false;
      dlBtn.onclick = async () => {
        dlBtn.disabled = true;
        dlBtn.textContent = "Скачивание…";
        try {
          if (state.demoMode) {
            window.open(info.download_url, "_blank");
            toast("Открыта ссылка на скачивание!");
          } else {
            const dlRes = await apiFetch("/api/self-update/download", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({}),
            });
            bodyEl.innerHTML += `<div class="issue-card info" style="margin-top:10px"><div class="issue-title">✅ Скачано!</div><div class="muted small">${dlRes.update.download_path}</div></div>`;
            toast("Последняя версия скачана!");
          }
        } catch (err) {
          toast(`Ошибка скачивания: ${err.message}`);
        } finally {
          dlBtn.textContent = "Скачать последнюю версию";
          dlBtn.disabled = false;
        }
      };
    } catch (err) {
      bodyEl.innerHTML = `<div class="issue-card warning"><div class="issue-title">Не удалось проверить обновления</div><div class="muted small">${err.message}</div></div>`;
    }
  });
  if ($("genPlanBtn")) {
    $("genPlanBtn").addEventListener("click", () => {
      const acc = $("planAccordion");
      if (acc && !acc.open) acc.open = true;
    });
  }
})();
