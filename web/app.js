/* BrandLoom SPA — vanilla JS, no dependencies, no build step. */
(() => {
  "use strict";

  const SVG_NS = "http://www.w3.org/2000/svg";
  const $ = (id) => document.getElementById(id);
  const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));
  const reducedMotion = Boolean(
    window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches
  );

  const state = {
    meta: null,
    config: {
      name: "",
      tagline: "",
      family: "monogram",
      style: "minimal",
      mood: "ember",
      seed: "",
    },
    brand: null,
    variant: "primary",
    exampleIndex: -1,
    requestSeq: 0,
    debounceTimer: 0,
    toastTimer: 0,
    toastHideTimer: 0,
    busy: false,
    exporting: false,
  };

  // ---------------------------------------------------------------------
  // Small DOM helpers: text and SVG nodes are always created through safe DOM APIs.
  // ---------------------------------------------------------------------

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function svgIcon(id, className) {
    const svg = document.createElementNS(SVG_NS, "svg");
    if (className) svg.setAttribute("class", className);
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("focusable", "false");
    const use = document.createElementNS(SVG_NS, "use");
    use.setAttribute("href", "#" + id);
    svg.appendChild(use);
    return svg;
  }

  function svgToDataUrl(svg) {
    return "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg);
  }

  function readInputs() {
    state.config.name = $("brand-name").value;
    state.config.tagline = $("brand-tagline").value;
    state.config.seed = $("seed-input").value;
  }

  function pad2(value) {
    return String(value).padStart(2, "0");
  }

  // ---------------------------------------------------------------------
  // Network
  // ---------------------------------------------------------------------

  async function apiJson(path, options) {
    let response;
    try {
      response = await fetch(path, options);
    } catch (networkError) {
      const error = new Error("无法连接本地服务。");
      error.network = true;
      throw error;
    }
    let payload;
    const type = response.headers.get("content-type") || "";
    if (type.includes("application/json")) {
      try {
        payload = await response.json();
      } catch (parseError) {
        payload = undefined;
      }
    }
    if (!response.ok) {
      const message =
        payload && payload.error && payload.error.message
          ? payload.error.message
          : "请求没有成功（" + response.status + "）。";
      const error = new Error(message);
      error.status = response.status;
      error.code = payload && payload.error ? payload.error.code : "request_failed";
      throw error;
    }
    if (payload === undefined) throw new Error("服务返回了无法解析的数据。");
    return payload;
  }

  // ---------------------------------------------------------------------
  // Status, placeholder, toast
  // ---------------------------------------------------------------------

  function setStatus(text, tone) {
    $("status-text").textContent = text;
    $("status-light").dataset.state = tone || "ok";
  }

  function showPlaceholder(kicker, title, text, withSpinner) {
    $("placeholder-kicker").textContent = kicker;
    $("placeholder-title").textContent = title;
    $("placeholder-text").textContent = text;
    $("stage-spinner").hidden = !withSpinner;
    $("stage-placeholder").hidden = false;
  }

  function showToast(message) {
    const toast = $("toast");
    window.clearTimeout(state.toastTimer);
    window.clearTimeout(state.toastHideTimer);
    toast.textContent = message;
    toast.hidden = false;
    window.requestAnimationFrame(() => toast.classList.add("is-visible"));
    state.toastTimer = window.setTimeout(() => {
      toast.classList.remove("is-visible");
      state.toastHideTimer = window.setTimeout(() => {
        toast.hidden = true;
      }, 240);
    }, 2800);
  }

  // ---------------------------------------------------------------------
  // Example + option state
  // ---------------------------------------------------------------------

  function updateExamplePos() {
    const label = $("example-pos");
    if (!state.meta) {
      label.textContent = "准备就绪";
      return;
    }
    if (state.exampleIndex >= 0) {
      label.textContent =
        "示例 " + pad2(state.exampleIndex + 1) + " / " + pad2(state.meta.examples.length);
    } else {
      label.textContent = "自定义";
    }
  }

  function markCustom() {
    if (state.exampleIndex !== -1) {
      state.exampleIndex = -1;
      updateExamplePos();
    }
  }

  function presetTop(item) {
    const top = element("span", "preset-top");
    top.appendChild(element("span", "preset-name", item.label));
    top.appendChild(element("span", "preset-en", item.en));
    return top;
  }

  function buildChoiceControls() {
    const familyRoot = $("family-options");
    familyRoot.replaceChildren();
    for (const item of state.meta.families) {
      const button = element("button", "family-option");
      button.type = "button";
      button.dataset.value = item.id;
      button.setAttribute("role", "radio");
      button.setAttribute("aria-checked", "false");
      button.title = item.longDescription || item.description;
      button.appendChild(svgIcon("i-family-" + item.id, "family-icon"));
      button.appendChild(element("span", "family-title", item.label));
      button.appendChild(element("span", "family-desc", item.description));
      button.addEventListener("click", () => chooseOption("family", item.id));
      familyRoot.appendChild(button);
    }

    const styleRoot = $("style-options");
    styleRoot.replaceChildren();
    for (const item of state.meta.styles) {
      const button = element("button", "preset-option");
      button.type = "button";
      button.dataset.value = item.id;
      button.setAttribute("role", "radio");
      button.setAttribute("aria-checked", "false");
      button.title = item.longDescription || item.description;
      button.appendChild(presetTop(item));
      button.appendChild(element("span", "preset-desc", item.description));
      button.addEventListener("click", () => chooseOption("style", item.id));
      styleRoot.appendChild(button);
    }

    const moodRoot = $("mood-options");
    moodRoot.replaceChildren();
    for (const item of state.meta.moods) {
      const button = element("button", "preset-option");
      button.type = "button";
      button.dataset.value = item.id;
      button.setAttribute("role", "radio");
      button.setAttribute("aria-checked", "false");
      button.title = item.description;
      button.appendChild(presetTop(item));
      const dots = element("span", "mood-dots");
      dots.setAttribute("aria-hidden", "true");
      for (const hex of item.swatches || []) {
        const dot = document.createElement("i");
        if (typeof hex === "string" && /^#[0-9a-fA-F]{6}$/.test(hex)) dot.style.backgroundColor = hex;
        dots.appendChild(dot);
      }
      button.appendChild(dots);
      button.appendChild(element("span", "preset-desc", item.description));
      button.addEventListener("click", () => chooseOption("mood", item.id));
      moodRoot.appendChild(button);
    }
    syncChoiceControls();
  }

  function syncChoiceControls() {
    for (const key of ["family", "style", "mood"]) {
      const current = state.config[key];
      for (const button of $$("#" + key + "-options [role='radio']")) {
        button.setAttribute("aria-checked", button.dataset.value === current ? "true" : "false");
      }
    }
  }

  function chooseOption(key, value) {
    if (!state.meta || state.config[key] === value) return;
    state.config[key] = value;
    markCustom();
    syncChoiceControls();
    if (state.config.name.trim()) {
      flushGenerate({ silentEmpty: true });
    }
  }

  // ---------------------------------------------------------------------
  // Variant tabs
  // ---------------------------------------------------------------------

  function buildVariantTabs() {
    const root = $("variant-tabs");
    root.replaceChildren();
    state.meta.variants.forEach((variant, index) => {
      const button = element("button", "variant-tab");
      button.type = "button";
      button.id = "variant-tab-" + variant.id;
      button.dataset.variant = variant.id;
      button.setAttribute("role", "tab");
      button.setAttribute("aria-controls", "logo-stage");
      button.setAttribute("aria-selected", "false");
      button.tabIndex = -1;
      button.disabled = true;
      button.title = variant.description;
      button.appendChild(element("span", "tab-index", pad2(index + 1)));
      button.appendChild(element("span", "tab-label", variant.label));
      button.addEventListener("click", () => selectVariant(variant.id));
      button.addEventListener("keydown", onVariantKeydown);
      root.appendChild(button);
    });
    syncVariantTabs();
  }

  function syncVariantTabs() {
    const hasBrand = Boolean(state.brand);
    for (const tab of $$(".variant-tab", $("variant-tabs"))) {
      const active = hasBrand && tab.dataset.variant === state.variant;
      tab.setAttribute("aria-selected", active ? "true" : "false");
      tab.tabIndex = active ? 0 : -1;
      tab.disabled = !hasBrand;
    }
  }

  function selectVariant(id) {
    if (!state.brand) return;
    if (!state.brand.logos.some((item) => item.id === id)) return;
    if (state.variant === id) return;
    state.variant = id;
    updateVariant();
  }

  function onVariantKeydown(event) {
    const handled = ["ArrowRight", "ArrowLeft", "Home", "End"].includes(event.key);
    if (!handled) return;
    event.preventDefault();
    if (!state.brand) return;
    const tabs = $$(".variant-tab", $("variant-tabs"));
    if (!tabs.length) return;
    const current = tabs.indexOf(event.currentTarget);
    let next = current;
    if (event.key === "ArrowRight") next = (current + 1) % tabs.length;
    else if (event.key === "ArrowLeft") next = (current - 1 + tabs.length) % tabs.length;
    else if (event.key === "Home") next = 0;
    else if (event.key === "End") next = tabs.length - 1;
    selectVariant(tabs[next].dataset.variant);
    tabs[next].focus();
  }

  // ---------------------------------------------------------------------
  // Action state
  // ---------------------------------------------------------------------

  function updateActionButtons() {
    const hasBrand = Boolean(state.brand);
    const blocked = state.busy || state.exporting;
    $("download-svg-btn").disabled = !hasBrand || blocked;
    $("export-btn").disabled = !hasBrand || blocked;
    $("export-label").textContent = state.exporting ? "正在打包…" : "导出整套 ZIP";
    $("export-btn").setAttribute("aria-busy", state.exporting ? "true" : "false");
    syncVariantTabs();
  }

  function setBusy(busy) {
    state.busy = Boolean(busy);
    const workbench = $("workbench");
    workbench.setAttribute("aria-busy", state.busy ? "true" : "false");
    workbench.classList.toggle("is-busy", state.busy);
    $("logo-stage").classList.toggle("is-busy", state.busy);
    if (state.busy && !state.brand) {
      showPlaceholder(
        "WEAVING YOUR BRAND",
        "正在织入第一套品牌…",
        "标志、色板、字体与样机正在本机生成。",
        true
      );
    }
    updateActionButtons();
  }

  function invalidateEmpty() {
    cancelScheduled();
    state.requestSeq += 1;
    state.brand = null;
    state.busy = false;
    const workbench = $("workbench");
    workbench.setAttribute("aria-busy", "false");
    workbench.classList.remove("is-busy");
    const stage = $("logo-stage");
    stage.classList.remove("is-icon", "is-transparent", "is-busy");
    const image = $("logo-preview");
    image.hidden = true;
    image.removeAttribute("src");
    image.alt = "";
    showPlaceholder(
      "START WITH A NAME",
      "写下一个名字，开始织造。",
      "或者在左侧点击「换个示例」，立刻看一整套品牌。",
      false
    );
    $("preview-family").textContent = "等待输入品牌";
    $("preview-style").textContent = "—";
    $("preview-seed").textContent = "SEED —";
    $("variant-label").textContent = "品牌标志预览";
    $("variant-description").textContent = "输入品牌名称后，这里会实时显示可下载的 SVG。";
    $("variant-spec").textContent = "SVG · 矢量";
    $("kit-grid").hidden = true;
    $("applications").hidden = true;
    setStatus("等待品牌名称…", "idle");
    $("status-tail").textContent = "先写下一个名字";
    updateActionButtons();
  }

  // ---------------------------------------------------------------------
  // Generating + rendering
  // ---------------------------------------------------------------------

  function cancelScheduled() {
    if (state.debounceTimer) {
      window.clearTimeout(state.debounceTimer);
      state.debounceTimer = 0;
    }
  }

  function scheduleGenerate(delay) {
    readInputs();
    cancelScheduled();
    // Any response still in flight belongs to an older version of the brief.
    state.requestSeq += 1;
    state.debounceTimer = window.setTimeout(() => {
      state.debounceTimer = 0;
      generateBrand({ silentEmpty: true });
    }, delay);
  }

  function flushGenerate(options) {
    cancelScheduled();
    generateBrand(options || {});
  }

  async function generateBrand(options) {
    const opts = options || {};
    cancelScheduled();
    readInputs();
    if (!state.config.name.trim()) {
      if (!opts.silentEmpty) showNameError("请先填写品牌名称。");
      invalidateEmpty();
      return;
    }
    hideNameError();
    const seq = ++state.requestSeq;
    const payload = {
      name: state.config.name,
      tagline: state.config.tagline,
      family: state.config.family,
      style: state.config.style,
      mood: state.config.mood,
      seed: state.config.seed,
    };
    setBusy(true);
    setStatus("正在织入新的形态与色板…", "busy");
    $("status-tail").textContent = "本地生成中";
    try {
      const data = await apiJson("/api/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (seq !== state.requestSeq) return;
      state.brand = data;
      if (!state.config.seed.trim()) {
        state.config.seed = data.config.seed;
        $("seed-input").value = data.config.seed;
      }
      if (!data.logos.some((item) => item.id === state.variant)) state.variant = "primary";
      renderBrand(data);
      setStatus("已生成「" + data.brand.name + "」的整套品牌视觉。", "ok");
      $("status-tail").textContent = "实时预览 · 自动更新";
    } catch (error) {
      if (seq !== state.requestSeq) return;
      if (error && error.status === 400) {
        showNameError(error.message || "这份简报还需要调整。");
        setStatus("未生成：" + (error.message || "请检查输入。"), "error");
        $("status-tail").textContent = "输入校验未通过";
        if (!state.brand) {
          showPlaceholder("CHECK THE BRIEF", "这份简报还需要调整。", error.message || "请检查输入后重试。", false);
        }
      } else {
        setStatus("生成失败：请确认本地服务仍在运行。", "error");
        $("status-tail").textContent = "连接中断";
        showToast("生成失败，请确认本地服务仍在运行。");
        if (!state.brand) {
          showPlaceholder(
            "CONNECTION LOST",
            "本地服务暂时没有响应。",
            "请回到终端确认 BrandLoom 仍在运行，然后刷新页面。",
            false
          );
        }
      }
    } finally {
      if (seq === state.requestSeq) setBusy(false);
    }
  }

  function renderBrand(data) {
    $("preview-family").textContent = data.family.kicker || data.family.en;
    $("preview-style").textContent = data.style.label + " / " + data.style.en;
    $("preview-seed").textContent = "SEED " + data.config.seed;
    renderPalette(data);
    renderTypography(data);
    renderMockups(data);
    $("kit-grid").hidden = false;
    $("applications").hidden = false;
    updateVariant();
  }

  function updateVariant() {
    const brand = state.brand;
    if (!brand) return;
    let logo = brand.logos.find((item) => item.id === state.variant);
    if (!logo) {
      state.variant = "primary";
      logo = brand.logos.find((item) => item.id === "primary") || brand.logos[0];
    }
    if (!logo) return;
    const stage = $("logo-stage");
    const image = $("logo-preview");
    stage.classList.toggle("is-icon", logo.id === "icon");
    stage.classList.toggle("is-transparent", logo.id === "transparent");
    image.src = svgToDataUrl(logo.svg);
    image.alt = brand.brand.name + " " + logo.label + " 标志预览";
    image.width = logo.width;
    image.height = logo.height;
    image.hidden = false;
    $("stage-placeholder").hidden = true;
    $("variant-label").textContent = logo.label;
    $("variant-description").textContent = logo.description;
    $("variant-spec").textContent = logo.width + " × " + logo.height + " px · SVG";
    syncVariantTabs();
  }

  function renderPalette(data) {
    const palette = data.palette;
    $("palette-note").textContent =
      palette.moodName + " · 变体 " + pad2(palette.variation) + "/" + pad2(palette.variationCount);

    const swatchRoot = $("swatch-grid");
    swatchRoot.replaceChildren();
    for (const color of palette.colors) {
      const button = element("button", "swatch");
      button.type = "button";
      button.title = "点击复制 " + color.label + " " + color.hex;
      button.setAttribute("aria-label", "复制" + color.label + "色值 " + color.hex);
      const block = element("span", "swatch-color");
      block.style.backgroundColor = color.hex;
      const info = element("span", "swatch-info");
      info.appendChild(element("span", "swatch-role", color.label));
      info.appendChild(element("span", "swatch-hex", color.hex));
      button.appendChild(block);
      button.appendChild(info);
      button.addEventListener("click", () => copyHex(color.hex, color.label));
      swatchRoot.appendChild(button);
    }

    const contrastRoot = $("contrast-list");
    contrastRoot.replaceChildren();
    for (const check of palette.checks) {
      const row = document.createElement("li");
      const label = element("span", "contrast-label");
      const chips = element("span", "mini-chips");
      chips.setAttribute("aria-hidden", "true");
      const bgChip = element("span", "mini-chip");
      bgChip.style.backgroundColor = check.background;
      const fgChip = element("span", "mini-chip");
      fgChip.style.backgroundColor = check.foreground;
      chips.appendChild(bgChip);
      chips.appendChild(fgChip);
      label.appendChild(chips);
      label.appendChild(document.createTextNode(check.label));
      const ratio = element("span", "contrast-ratio", Number(check.ratio).toFixed(2) + ":1");
      const grade = element("span", "contrast-grade", check.grade);
      grade.dataset.pass = String(Boolean(check.normalAA));
      grade.title =
        "前景 " + check.foreground + " / 背景 " + check.background + " · WCAG " + check.grade;
      row.appendChild(label);
      row.appendChild(ratio);
      row.appendChild(grade);
      contrastRoot.appendChild(row);
    }
    $("palette-footnote").textContent = palette.advisory ? palette.advisory.note : "";
  }

  function renderTypography(data) {
    const type = data.typography;
    const sem = data.palette.semantic;
    const card = $("type-card");
    card.style.setProperty("--type-accent", sem.primary);
    card.style.setProperty("--type-muted", sem.muted);
    card.style.setProperty("--type-line", sem.line);
    $("type-note").textContent = data.style.en + " / " + data.style.label;

    const sample = $("type-sample");
    sample.textContent = data.brand.name + " Aa";
    sample.style.fontFamily = type.display.stack;
    const displayWeight = Number.parseInt(type.display.weights, 10);
    if (!Number.isNaN(displayWeight)) sample.style.fontWeight = String(displayWeight);
    $("type-display-name").textContent = type.display.name;
    $("type-display-usage").textContent = type.display.usage;

    const body = $("type-body-sample");
    body.textContent = "让标题有性格，正文只负责清楚。";
    body.style.fontFamily = type.body.stack;
    $("type-body-name").textContent = type.body.name;
    $("type-weights").textContent = "展示 " + type.display.weights + " · 正文 " + type.body.weights;
    $("type-pairing").textContent = type.pairingNote;
  }

  function renderMockups(data) {
    const rows = $("mockup-rows");
    rows.replaceChildren();
    const groups = [
      ["avatar", "social", "row-a"],
      ["card", "poster", "row-b"],
    ];
    let number = 1;
    for (const group of groups) {
      const row = element("div", "mockup-row " + group[2]);
      for (const id of [group[0], group[1]]) {
        const item = data.mockups.find((mockup) => mockup.id === id);
        if (!item) continue;
        const card = element("article", "mockup-card");
        card.dataset.mockup = id;
        const frame = element("div", "mockup-frame");
        const image = document.createElement("img");
        image.src = svgToDataUrl(item.svg);
        image.alt = data.brand.name + " " + item.label + "应用样机";
        image.width = item.width;
        image.height = item.height;
        image.decoding = "async";
        frame.appendChild(image);
        const meta = element("div", "mockup-meta");
        const title = element("div", "mockup-title");
        title.appendChild(element("span", "mockup-kicker", pad2(number) + " / " + item.en));
        title.appendChild(element("span", "mockup-name", item.label));
        title.appendChild(
          element("span", "mockup-desc", item.width + " × " + item.height + " · " + item.description)
        );
        const button = element("button", "mockup-download");
        button.type = "button";
        button.title = "下载" + item.label + " SVG";
        button.setAttribute("aria-label", "下载" + item.label + " SVG");
        button.appendChild(svgIcon("i-download"));
        button.addEventListener("click", () => {
          downloadBlob(
            item.svg,
            "image/svg+xml;charset=utf-8",
            item.filename,
            "已下载 " + item.label + " SVG"
          );
        });
        meta.appendChild(title);
        meta.appendChild(button);
        card.appendChild(frame);
        card.appendChild(meta);
        row.appendChild(card);
        number += 1;
      }
      rows.appendChild(row);
    }
  }

  // ---------------------------------------------------------------------
  // Input handlers + examples
  // ---------------------------------------------------------------------

  function hideNameError() {
    $("name-error").hidden = true;
    $("name-error").textContent = "";
    $("brand-name").classList.remove("is-invalid");
    $("brand-name").removeAttribute("aria-invalid");
  }

  function showNameError(message) {
    $("name-error").textContent = message;
    $("name-error").hidden = false;
    $("brand-name").classList.add("is-invalid");
    $("brand-name").setAttribute("aria-invalid", "true");
  }

  function handleNameInput() {
    state.config.name = $("brand-name").value;
    markCustom();
    hideNameError();
    if (!state.config.name.trim()) {
      cancelScheduled();
      invalidateEmpty();
      return;
    }
    scheduleGenerate(230);
  }

  function handleNameBlur() {
    if (!state.config.name.trim() && !$("brand-name").value.trim()) {
      showNameError("请先填写品牌名称。");
    }
  }

  function handleTaglineInput() {
    state.config.tagline = $("brand-tagline").value;
    markCustom();
    if (state.config.name.trim()) scheduleGenerate(260);
  }

  function handleSeedInput() {
    state.config.seed = $("seed-input").value;
    markCustom();
    if (state.config.name.trim()) scheduleGenerate(280);
  }

  function randomSeedString() {
    let value;
    if (window.crypto && typeof window.crypto.getRandomValues === "function") {
      const bucket = new Uint32Array(1);
      window.crypto.getRandomValues(bucket);
      value = bucket[0] % 100000;
    } else {
      value = Math.floor(Math.random() * 100000);
    }
    let text = String(value).padStart(5, "0");
    if (text === state.config.seed.trim()) {
      text = String((value + 137) % 100000).padStart(5, "0");
    }
    return text;
  }

  function newSeedAndGenerate() {
    readInputs();
    if (!state.config.name.trim()) {
      showNameError("请先填写品牌名称，再换一组形态。");
      $("brand-name").focus();
      return;
    }
    state.config.seed = randomSeedString();
    $("seed-input").value = state.config.seed;
    markCustom();
    hideNameError();
    flushGenerate();
  }

  function loadExample(index, options) {
    if (!state.meta || !state.meta.examples.length) return;
    const opts = options || {};
    const total = state.meta.examples.length;
    const chosen = ((index % total) + total) % total;
    const example = state.meta.examples[chosen];
    state.exampleIndex = chosen;
    state.variant = "primary";
    state.config = {
      name: example.name,
      tagline: example.tagline,
      family: example.family,
      style: example.style,
      mood: example.mood,
      seed: example.seed,
    };
    $("brand-name").value = example.name;
    $("brand-tagline").value = example.tagline;
    $("seed-input").value = example.seed;
    hideNameError();
    syncChoiceControls();
    updateExamplePos();
    if (opts.scroll) {
      $("studio").scrollIntoView({
        behavior: reducedMotion ? "auto" : "smooth",
        block: "start",
      });
    }
    generateBrand();
  }

  // ---------------------------------------------------------------------
  // Clipboard + downloads
  // ---------------------------------------------------------------------

  async function copyText(text) {
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(text);
        return true;
      }
    } catch (error) {
      // Fall through to the legacy path.
    }
    const area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.style.position = "fixed";
    area.style.top = "-1000px";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.select();
    let okay = false;
    try {
      okay = document.execCommand("copy");
    } catch (error) {
      okay = false;
    }
    area.remove();
    return okay;
  }

  async function copyHex(hex, label) {
    const okay = await copyText(hex);
    showToast(okay ? "已复制 " + label + " " + hex : "复制失败，请手动选择色值。");
  }

  function downloadBlob(content, mime, filename, successMessage) {
    try {
      const blob = content instanceof Blob ? content : new Blob([content], { type: mime });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = filename;
      link.rel = "noopener";
      link.style.display = "none";
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 2200);
      if (successMessage) showToast(successMessage);
      return true;
    } catch (error) {
      showToast("下载失败，请重试。");
      return false;
    }
  }

  function downloadCurrentSvg() {
    if (!state.brand || state.busy) return;
    const logo =
      state.brand.logos.find((item) => item.id === state.variant) || state.brand.logos[0];
    if (!logo) return;
    downloadBlob(
      logo.svg,
      "image/svg+xml;charset=utf-8",
      logo.filename,
      "已下载 " + logo.label + " · " + logo.filename
    );
  }

  async function exportZip() {
    if (!state.brand || state.exporting || state.busy) return;
    readInputs();
    if (!state.config.name.trim()) {
      showNameError("请先填写品牌名称。");
      $("brand-name").focus();
      return;
    }
    state.exporting = true;
    updateActionButtons();
    setStatus("正在把整套品牌打包成 ZIP…", "busy");
    $("status-tail").textContent = "本地打包中";
    try {
      const response = await fetch("/api/export", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: state.config.name,
          tagline: state.config.tagline,
          family: state.config.family,
          style: state.config.style,
          mood: state.config.mood,
          seed: state.config.seed,
        }),
      });
      if (!response.ok) {
        let message = "导出失败（" + response.status + "）。";
        try {
          const payload = await response.json();
          if (payload && payload.error && payload.error.message) message = payload.error.message;
        } catch (parseError) {
          // Keep the generic message.
        }
        throw new Error(message);
      }
      const blob = await response.blob();
      const disposition = response.headers.get("Content-Disposition") || "";
      const match = /filename="([^"]+)"/.exec(disposition);
      const filename =
        match && match[1] ? match[1] : state.brand && state.brand.brand.zipName
          ? state.brand.brand.zipName
          : "brandloom-brand.zip";
      const okay = downloadBlob(blob, "application/zip", filename, "已打包 " + filename);
      if (okay) {
        setStatus("ZIP 已生成并开始下载。", "ok");
        $("status-tail").textContent = "标志 / 样机 / 令牌 / 手册";
      }
    } catch (error) {
      showToast("导出失败：" + (error.message || "请重试。"));
      setStatus("导出失败：" + (error.message || "请重试。"), "error");
      $("status-tail").textContent = "导出未完成";
    } finally {
      state.exporting = false;
      updateActionButtons();
    }
  }

  // ---------------------------------------------------------------------
  // Boot
  // ---------------------------------------------------------------------

  function bindEvents() {
    $("brand-form").addEventListener("submit", (event) => {
      event.preventDefault();
      flushGenerate();
    });
    $("brand-name").addEventListener("input", handleNameInput);
    $("brand-name").addEventListener("blur", handleNameBlur);
    $("brand-tagline").addEventListener("input", handleTaglineInput);
    $("seed-input").addEventListener("input", handleSeedInput);
    $("seed-input").addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        event.preventDefault();
        flushGenerate();
      }
    });
    $("dice-btn").addEventListener("click", newSeedAndGenerate);
    $("regenerate-btn").addEventListener("click", newSeedAndGenerate);
    $("hero-example").addEventListener("click", () => {
      loadExample(state.exampleIndex + 1, { scroll: true });
    });
    $("brief-example").addEventListener("click", () => {
      loadExample(state.exampleIndex + 1, { scroll: false });
    });
    $("download-svg-btn").addEventListener("click", downloadCurrentSvg);
    $("export-btn").addEventListener("click", exportZip);
  }

  function applyLimits(limits) {
    if (!limits || typeof limits !== "object") return;
    const mapping = [
      ["brand-name", limits.name],
      ["brand-tagline", limits.tagline],
      ["seed-input", limits.seed],
    ];
    for (const [id, value] of mapping) {
      if (Number.isInteger(value) && value > 0) $(id).maxLength = value;
    }
  }

  async function init() {
    bindEvents();
    updateActionButtons();
    try {
      const meta = await apiJson("/api/meta");
      if (!meta || !Array.isArray(meta.families) || !Array.isArray(meta.examples)) {
        throw new Error("元数据格式不正确。");
      }
      state.meta = meta;
      applyLimits(meta.limits);
      buildChoiceControls();
      buildVariantTabs();
      updateExamplePos();
      loadExample(0, { scroll: false });
    } catch (error) {
      const workbench = $("workbench");
      workbench.setAttribute("aria-busy", "false");
      workbench.classList.remove("is-busy");
      setStatus("初始化失败：请确认本地服务仍在运行，然后刷新页面。", "error");
      $("status-tail").textContent = "本地服务未连接";
      showPlaceholder(
        "CANNOT REACH LOCAL SERVER",
        "本地服务暂不可用。",
        "请通过 start.cmd 或 start.sh 启动 BrandLoom，再打开终端里显示的本地地址。",
        false
      );
    }
  }

  init();
})();
