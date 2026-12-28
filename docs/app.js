(() => {
  "use strict";

  const PREFS_KEY = "qacn_reader_prefs_v1";
  const STATE_KEY = "qacn_reader_state_v1";

  const FONT_STACKS = {
    "source-serif": '"Source Serif 4", Georgia, "Times New Roman", serif',
    lora: '"Lora", Georgia, "Times New Roman", serif',
    merriweather: '"Merriweather", Georgia, serif',
    "be-vietnam": '"Be Vietnam Pro", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif',
    palatino: '"Palatino Linotype", "Book Antiqua", Palatino, Georgia, serif',
  };

  const DEFAULT_PREFS = {
    theme: "light",
    lastLightTheme: "light",
    font: "source-serif",
    fontSize: 20,
    lineHeight: 1.85,
    width: 780,
    align: "left",
  };

  const AUTHOR_NOTE_PATTERNS = [
    /^Ngày mai (?:ba|hai|bốn|năm|nhiều|sẽ)/i,
    /viết đến mức|trạng thái hơi không ổn|cúi đầu tạ lỗi|cầu nguyệt phiếu|cập nhật|nghỉ ngơi một chút.*tình tiết cao trào/i,
  ];

  const els = {
    progressBar: document.getElementById("progressBar"),
    topbar: document.getElementById("topbar"),
    brandBtn: document.getElementById("brandBtn"),
    topbarChapterLabel: document.getElementById("topbarChapterLabel"),
    tocToggleBtn: document.getElementById("tocToggleBtn"),
    settingsToggleBtn: document.getElementById("settingsToggleBtn"),
    quickThemeBtn: document.getElementById("quickThemeBtn"),
    chapterTitle: document.getElementById("chapterTitle"),
    chapterMeta: document.getElementById("chapterMeta"),
    chapterBody: document.getElementById("chapterBody"),
    prevBtnTop: document.getElementById("prevBtnTop"),
    nextBtnTop: document.getElementById("nextBtnTop"),
    tocBtnTop: document.getElementById("tocBtnTop"),
    prevBtnBottom: document.getElementById("prevBtnBottom"),
    nextBtnBottom: document.getElementById("nextBtnBottom"),
    tocBtnBottom: document.getElementById("tocBtnBottom"),
    scrollTopBtn: document.getElementById("scrollTopBtn"),
    backdrop: document.getElementById("backdrop"),
    tocDrawer: document.getElementById("tocDrawer"),
    tocCloseBtn: document.getElementById("tocCloseBtn"),
    tocCountLabel: document.getElementById("tocCountLabel"),
    tocSearchInput: document.getElementById("tocSearchInput"),
    tocSortBtn: document.getElementById("tocSortBtn"),
    tocList: document.getElementById("tocList"),
    settingsPanel: document.getElementById("settingsPanel"),
    settingsCloseBtn: document.getElementById("settingsCloseBtn"),
    fontSelect: document.getElementById("fontSelect"),
    fontDecBtn: document.getElementById("fontDecBtn"),
    fontIncBtn: document.getElementById("fontIncBtn"),
    fontSizeVal: document.getElementById("fontSizeVal"),
    lhDecBtn: document.getElementById("lhDecBtn"),
    lhIncBtn: document.getElementById("lhIncBtn"),
    lineHeightVal: document.getElementById("lineHeightVal"),
    resetSettingsBtn: document.getElementById("resetSettingsBtn"),
  };

  let manifest = null;
  let currentIndex = 0;
  let tocReversed = false;
  let prefs = loadPrefs();
  let readerState = loadState();
  const chapterCache = new Map();

  function loadPrefs() {
    try {
      const parsed = JSON.parse(localStorage.getItem(PREFS_KEY) || "{}");
      return { ...DEFAULT_PREFS, ...parsed };
    } catch {
      return { ...DEFAULT_PREFS };
    }
  }

  function savePrefs() {
    try {
      localStorage.setItem(PREFS_KEY, JSON.stringify(prefs));
    } catch {
      // Ignore storage quota errors
    }
  }

  function loadState() {
    try {
      const parsed = JSON.parse(localStorage.getItem(STATE_KEY) || "{}");
      return {
        lastSlug: parsed.lastSlug || null,
        lastRatio: Number(parsed.lastRatio) || 0,
        readSlugs: Array.isArray(parsed.readSlugs) ? parsed.readSlugs : [],
      };
    } catch {
      return { lastSlug: null, lastRatio: 0, readSlugs: [] };
    }
  }

  function saveState() {
    try {
      localStorage.setItem(STATE_KEY, JSON.stringify(readerState));
    } catch {
      // Ignore storage quota errors
    }
  }

  function applyPrefs() {
    const root = document.documentElement;
    root.setAttribute("data-theme", prefs.theme);
    root.style.setProperty("--reader-font", FONT_STACKS[prefs.font] || FONT_STACKS["source-serif"]);
    root.style.setProperty("--reader-size", `${prefs.fontSize}px`);
    root.style.setProperty("--reader-lh", String(prefs.lineHeight));
    root.style.setProperty("--reader-width", `${prefs.width}px`);
    root.style.setProperty("--reader-align", prefs.align);

    // Sync controls
    document.querySelectorAll("[data-theme-pick]").forEach((btn) => {
      btn.setAttribute("aria-pressed", String(btn.dataset.themePick === prefs.theme));
    });
    document.querySelectorAll("[data-width-pick]").forEach((btn) => {
      btn.setAttribute("aria-pressed", String(Number(btn.dataset.widthPick) === prefs.width));
    });
    document.querySelectorAll("[data-align-pick]").forEach((btn) => {
      btn.setAttribute("aria-pressed", String(btn.dataset.alignPick === prefs.align));
    });

    els.fontSelect.value = prefs.font;
    els.fontSizeVal.textContent = `${prefs.fontSize}px`;
    els.fontDecBtn.disabled = prefs.fontSize <= 15;
    els.fontIncBtn.disabled = prefs.fontSize >= 30;

    els.lineHeightVal.textContent = prefs.lineHeight.toFixed(2);
    els.lhDecBtn.disabled = prefs.lineHeight <= 1.5;
    els.lhIncBtn.disabled = prefs.lineHeight >= 2.2;
  }

  function setTheme(theme) {
    prefs.theme = theme;
    if (theme !== "dark") {
      prefs.lastLightTheme = theme;
    }
    savePrefs();
    applyPrefs();
  }

  function toggleDarkTheme() {
    if (prefs.theme === "dark") {
      setTheme(prefs.lastLightTheme || "light");
    } else {
      setTheme("dark");
    }
  }

  let overlayOpener = null;

  function isOverlayOpen() {
    return !els.tocDrawer.hidden || !els.settingsPanel.hidden;
  }

  function closeOverlays() {
    els.tocDrawer.hidden = true;
    els.settingsPanel.hidden = true;
    els.backdrop.hidden = true;
    els.tocToggleBtn.setAttribute("aria-expanded", "false");
    els.settingsToggleBtn.setAttribute("aria-expanded", "false");
    document.body.style.overflow = "";
    if (overlayOpener) {
      overlayOpener.focus({ preventScroll: true });
      overlayOpener = null;
    }
  }

  // Keep Tab inside the open dialog
  function trapFocus(e) {
    const dialog = els.tocDrawer.hidden ? els.settingsPanel : els.tocDrawer;
    const items = dialog.querySelectorAll("button:not(:disabled), input, select");
    const first = items[0];
    const last = items[items.length - 1];
    if (!dialog.contains(document.activeElement)) {
      e.preventDefault();
      first.focus();
    } else if (e.shiftKey && document.activeElement === first) {
      e.preventDefault();
      last.focus();
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault();
      first.focus();
    }
  }

  function openToc() {
    const opener = document.activeElement;
    closeOverlays();
    overlayOpener = opener;
    els.tocDrawer.hidden = false;
    els.backdrop.hidden = false;
    els.tocToggleBtn.setAttribute("aria-expanded", "true");
    document.body.style.overflow = "hidden";
    renderTocList(els.tocSearchInput.value);
    const activeItem = els.tocList.querySelector(".is-current");
    if (activeItem) {
      activeItem.scrollIntoView({ block: "center" });
    }
    requestAnimationFrame(() => els.tocSearchInput.focus());
  }

  function openSettings() {
    const alreadyOpen = !els.settingsPanel.hidden;
    const opener = document.activeElement;
    closeOverlays();
    if (alreadyOpen) return;
    overlayOpener = opener;
    els.settingsPanel.hidden = false;
    els.backdrop.hidden = false;
    els.settingsToggleBtn.setAttribute("aria-expanded", "true");
    els.settingsCloseBtn.focus();
  }

  function isAuthorNote(text, index, total) {
    if (index < total - 2) return false;
    return AUTHOR_NOTE_PATTERNS.some((rx) => rx.test(text));
  }

  function updateNavButtons() {
    if (!manifest) return;
    const hasPrev = currentIndex > 0;
    const hasNext = currentIndex < manifest.chapters.length - 1;
    els.prevBtnTop.disabled = !hasPrev;
    els.prevBtnBottom.disabled = !hasPrev;
    els.nextBtnTop.disabled = !hasNext;
    els.nextBtnBottom.disabled = !hasNext;
  }

  // "thanh uy" also matches "Thánh Uy"
  function foldText(text) {
    return text.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/đ/g, "d");
  }

  function renderTocList(query = "") {
    if (!manifest) return;
    const q = foldText(query.trim());
    const list = tocReversed ? [...manifest.chapters].reverse() : manifest.chapters;
    const filtered = q
      ? list.filter((ch) => {
          const numStr = ch.qidian_chapter_number ? String(ch.qidian_chapter_number) : "";
          return (
            foldText(ch.title_vi).includes(q) ||
            ch.title_zh.toLowerCase().includes(q) ||
            numStr.includes(q) ||
            String(ch.sequence) === q
          );
        })
      : list;

    els.tocList.innerHTML = "";
    if (filtered.length === 0) {
      const li = document.createElement("li");
      li.className = "toc-empty";
      li.textContent = "Không tìm thấy chương phù hợp.";
      els.tocList.appendChild(li);
      return;
    }

    const currentSlug = manifest.chapters[currentIndex]?.slug;
    const readSet = new Set(readerState.readSlugs);
    const frag = document.createDocumentFragment();

    filtered.forEach((ch) => {
      const li = document.createElement("li");
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "toc-item-btn";
      if (ch.slug === currentSlug) {
        btn.classList.add("is-current");
        btn.setAttribute("aria-current", "page");
      } else if (readSet.has(ch.slug)) {
        btn.classList.add("is-read");
      }

      const titleSpan = document.createElement("span");
      titleSpan.className = "toc-item-title";
      titleSpan.textContent = ch.title_vi;

      const metaSpan = document.createElement("span");
      metaSpan.className = "toc-item-meta";
      metaSpan.textContent = ch.slug === currentSlug ? "Đang đọc" : `${ch.reading_minutes} phút`;

      btn.append(titleSpan, metaSpan);
      btn.addEventListener("click", () => {
        const targetIdx = manifest.chapters.findIndex((item) => item.slug === ch.slug);
        closeOverlays();
        if (targetIdx !== -1) {
          loadChapter(targetIdx, true);
        }
      });

      li.appendChild(btn);
      frag.appendChild(li);
    });

    els.tocList.appendChild(frag);
  }

  async function fetchChapterData(chMeta) {
    if (chapterCache.has(chMeta.slug)) {
      return chapterCache.get(chMeta.slug);
    }
    const res = await fetch(chMeta.file);
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`);
    }
    const data = await res.json();
    chapterCache.set(chMeta.slug, data);
    return data;
  }

  function prefetchNeighbor(index) {
    if (!manifest) return;
    const next = manifest.chapters[index + 1];
    if (next && !chapterCache.has(next.slug)) {
      fetchChapterData(next).catch(() => {});
    }
  }

  async function loadChapter(index, pushHash = false, startRatio = 0) {
    if (!manifest || index < 0 || index >= manifest.chapters.length) return;
    currentIndex = index;
    const meta = manifest.chapters[index];

    if (pushHash) {
      const targetHash = `#${meta.slug}`;
      if (location.hash !== targetHash) {
        history.pushState(null, "", targetHash);
      }
    }

    updateNavButtons();
    els.chapterTitle.textContent = meta.title_vi;
    els.topbarChapterLabel.textContent = meta.qidian_chapter_number
      ? `Chương ${meta.qidian_chapter_number}`
      : meta.title_vi;
    document.title = `${meta.title_vi} — ${manifest.book_title_vi}`;
    els.chapterMeta.textContent = "";
    loadedSlug = null;
    els.chapterBody.innerHTML = '<p class="status-msg">Đang tải nội dung chương...</p>';

    window.scrollTo({ top: 0, behavior: "instant" });
    updateScrollProgress();

    try {
      const data = await fetchChapterData(meta);
      if (currentIndex !== index) return;

      els.chapterMeta.textContent = `${data.reading_minutes} phút đọc · ${data.word_count.toLocaleString("vi-VN")} từ · Chương ${index + 1}/${manifest.translated_count}`;

      const frag = document.createDocumentFragment();
      const total = data.paragraphs.length;
      data.paragraphs.forEach((text, i) => {
        const p = document.createElement("p");
        if (isAuthorNote(text, i, total)) {
          p.className = "author-note";
        }
        p.textContent = text;
        frag.appendChild(p);
      });

      els.chapterBody.innerHTML = "";
      els.chapterBody.appendChild(frag);

      loadedSlug = meta.slug;
      readerState.lastSlug = meta.slug;
      readerState.lastRatio = startRatio;
      if (!readerState.readSlugs.includes(meta.slug)) {
        readerState.readSlugs.push(meta.slug);
      }
      saveState();
      prefetchNeighbor(index);
      if (startRatio > 0) {
        await document.fonts.ready;
        if (currentIndex !== index) return;
        // Skip if the reader already started scrolling
        if (window.scrollY === 0) window.scrollTo({ top: startRatio * maxScrollY(), behavior: "instant" });
      }
      updateScrollProgress();
    } catch (err) {
      if (currentIndex !== index) return;
      els.chapterBody.innerHTML = `<p class="status-msg">Không thể tải chương (${err.message}). Vui lòng tải lại trang.</p>`;
    }
  }

  function resolveInitialChapterIndex() {
    const hashSlug = location.hash.replace(/^#/, "").trim();
    if (hashSlug) {
      const byHash = manifest.chapters.findIndex((c) => c.slug === hashSlug);
      if (byHash !== -1) return byHash;
    }
    if (readerState.lastSlug) {
      const bySaved = manifest.chapters.findIndex((c) => c.slug === readerState.lastSlug);
      if (bySaved !== -1) return bySaved;
    }
    return 0;
  }

  function maxScrollY() {
    return document.documentElement.scrollHeight - window.innerHeight;
  }

  let loadedSlug = null;
  let saveTimer = 0;
  function rememberPosition() {
    clearTimeout(saveTimer);
    saveTimer = 0;
    const max = maxScrollY();
    if (!loadedSlug || loadedSlug !== readerState.lastSlug || max <= 0) return;
    readerState.lastRatio = Math.min(1, window.scrollY / max);
    saveState();
  }

  let lastScrollY = 0;
  function updateScrollProgress() {
    const scrollY = window.scrollY;
    const maxScroll = maxScrollY();
    const ratio = maxScroll > 0 ? Math.min(100, Math.max(0, (scrollY / maxScroll) * 100)) : 0;
    els.progressBar.style.width = `${ratio}%`;

    // Show scroll-to-top FAB after 420px
    els.scrollTopBtn.classList.toggle("is-visible", scrollY > 420);

    // Gently auto-hide topbar while reading downward, reveal immediately on scroll up
    if (isOverlayOpen() || scrollY < 80) {
      els.topbar.classList.remove("is-hidden");
    } else if (scrollY > lastScrollY + 12) {
      els.topbar.classList.add("is-hidden");
    } else if (scrollY < lastScrollY - 8) {
      els.topbar.classList.remove("is-hidden");
    }
    lastScrollY = scrollY;
  }

  function bindEvents() {
    els.brandBtn.addEventListener("click", openToc);
    els.tocToggleBtn.addEventListener("click", openToc);
    els.tocBtnTop.addEventListener("click", openToc);
    els.tocBtnBottom.addEventListener("click", openToc);
    els.tocCloseBtn.addEventListener("click", closeOverlays);

    els.settingsToggleBtn.addEventListener("click", openSettings);
    els.settingsCloseBtn.addEventListener("click", closeOverlays);
    els.backdrop.addEventListener("click", closeOverlays);
    els.quickThemeBtn.addEventListener("click", toggleDarkTheme);

    els.prevBtnTop.addEventListener("click", () => loadChapter(currentIndex - 1, true));
    els.prevBtnBottom.addEventListener("click", () => loadChapter(currentIndex - 1, true));
    els.nextBtnTop.addEventListener("click", () => loadChapter(currentIndex + 1, true));
    els.nextBtnBottom.addEventListener("click", () => loadChapter(currentIndex + 1, true));

    els.scrollTopBtn.addEventListener("click", () => {
      window.scrollTo({ top: 0, behavior: "smooth" });
    });

    els.tocSearchInput.addEventListener("input", (e) => {
      renderTocList(e.target.value);
    });

    els.tocSortBtn.addEventListener("click", () => {
      tocReversed = !tocReversed;
      els.tocSortBtn.textContent = tocReversed ? "Mới → Cũ" : "Cũ → Mới";
      renderTocList(els.tocSearchInput.value);
    });

    document.querySelectorAll("[data-theme-pick]").forEach((btn) => {
      btn.addEventListener("click", () => setTheme(btn.dataset.themePick));
    });

    els.fontSelect.addEventListener("change", (e) => {
      prefs.font = e.target.value;
      savePrefs();
      applyPrefs();
    });

    els.fontDecBtn.addEventListener("click", () => {
      prefs.fontSize = Math.max(15, prefs.fontSize - 1);
      savePrefs();
      applyPrefs();
    });

    els.fontIncBtn.addEventListener("click", () => {
      prefs.fontSize = Math.min(30, prefs.fontSize + 1);
      savePrefs();
      applyPrefs();
    });

    els.lhDecBtn.addEventListener("click", () => {
      prefs.lineHeight = Math.max(1.5, Math.round((prefs.lineHeight - 0.1) * 100) / 100);
      savePrefs();
      applyPrefs();
    });

    els.lhIncBtn.addEventListener("click", () => {
      prefs.lineHeight = Math.min(2.2, Math.round((prefs.lineHeight + 0.1) * 100) / 100);
      savePrefs();
      applyPrefs();
    });

    document.querySelectorAll("[data-width-pick]").forEach((btn) => {
      btn.addEventListener("click", () => {
        prefs.width = Number(btn.dataset.widthPick);
        savePrefs();
        applyPrefs();
      });
    });

    document.querySelectorAll("[data-align-pick]").forEach((btn) => {
      btn.addEventListener("click", () => {
        prefs.align = btn.dataset.alignPick;
        savePrefs();
        applyPrefs();
      });
    });

    els.resetSettingsBtn.addEventListener("click", () => {
      prefs = { ...DEFAULT_PREFS };
      savePrefs();
      applyPrefs();
    });

    window.addEventListener("scroll", () => {
      updateScrollProgress();
      if (!saveTimer) saveTimer = setTimeout(rememberPosition, 400);
    }, { passive: true });
    window.addEventListener("pagehide", rememberPosition);

    window.addEventListener("hashchange", () => {
      if (!manifest) return;
      const hashSlug = location.hash.replace(/^#/, "").trim();
      const idx = manifest.chapters.findIndex((c) => c.slug === hashSlug);
      if (idx !== -1 && idx !== currentIndex) {
        loadChapter(idx, false);
      }
    });

    document.addEventListener("keydown", (e) => {
      const tag = document.activeElement?.tagName;
      const typing = tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT";

      if (e.key === "Escape") {
        closeOverlays();
        return;
      }
      if (e.key === "Tab" && isOverlayOpen()) {
        trapFocus(e);
        return;
      }
      if (typing || e.metaKey || e.ctrlKey || e.altKey) return;
      if (isOverlayOpen() && e.key.startsWith("Arrow")) return;

      if (e.key === "ArrowLeft" && currentIndex > 0) {
        e.preventDefault();
        loadChapter(currentIndex - 1, true);
      } else if (e.key === "ArrowRight" && manifest && currentIndex < manifest.chapters.length - 1) {
        e.preventDefault();
        loadChapter(currentIndex + 1, true);
      } else if (e.key === "m" || e.key === "M") {
        e.preventDefault();
        if (els.tocDrawer.hidden) openToc();
        else closeOverlays();
      } else if (e.key === "s" || e.key === "S") {
        e.preventDefault();
        openSettings();
      } else if (e.key === "d" || e.key === "D") {
        e.preventDefault();
        toggleDarkTheme();
      }
    });
  }

  async function init() {
    applyPrefs();
    bindEvents();

    try {
      const res = await fetch("data/manifest.json");
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      manifest = await res.json();

      els.tocCountLabel.textContent = `${manifest.translated_count} / ${manifest.total_raw_chapters} chương đã dịch`;
      const startIdx = resolveInitialChapterIndex();
      const resume = manifest.chapters[startIdx]?.slug === readerState.lastSlug;
      await loadChapter(startIdx, false, resume ? readerState.lastRatio : 0);
      if (!location.hash && manifest.chapters[startIdx]) {
        history.replaceState(null, "", `#${manifest.chapters[startIdx].slug}`);
      }
    } catch (err) {
      els.chapterTitle.textContent = "Không tải được mục lục truyện";
      els.chapterBody.innerHTML = `<p class="status-msg">Lỗi tải dữ liệu (${err.message}). Hãy chạy qua máy chủ tĩnh (VD: <code>python3 -m http.server</code> trong thư mục <code>docs/</code> hoặc GitHub Pages).</p>`;
    }
  }

  init();
})();
