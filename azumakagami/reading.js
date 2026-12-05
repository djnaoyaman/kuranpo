(() => {
  "use strict";
  const home = new URL(".", document.currentScript.src);
  const prefix = "kuranpo:azumakagami:v1:";
  const lastKey = prefix + "last";
  const marksKey = prefix + "mark:";
  const progressKey = page => prefix + "progress:" + page;
  const returnKey = prefix + "return";
  const article = document.querySelector("[data-episode]");
  const paragraphs = [...document.querySelectorAll("[data-passage]")];
  const pageName = article?.dataset.episode;
  if (article && "scrollRestoration" in history) history.scrollRestoration = "manual";
  let db = null, session = null, storageProblem = "", reference = null;
  let active = null, awaitingChoice = false, ready = false, moving = false;
  let timer, undoItem = null, lock = null, opener = null, autoSaveFailed = false, restoringHistory = false;

  function valid(item) {
    return item && /^\d{3,}\.html$/.test(item.page) && /^p-\d+$/.test(item.id)
      && typeof item.title === "string" && typeof item.sample === "string";
  }
  function read(key, storage = db) {
    try { const item = JSON.parse(storage?.getItem(key) || "null"); return valid(item) ? item : null; }
    catch { return null; }
  }
  try {
    db = window.localStorage;
    db.getItem(lastKey);
    db.setItem(prefix + "probe", "1");
    db.removeItem(prefix + "probe");
  } catch {
    storageProblem = "このブラウザーでは現在、読みかけとしおりを保存できません。ブラウザーの保存設定や空き容量をご確認ください。";
  }
  try { session = window.sessionStorage; reference = read(returnKey, session); } catch { /* Reading does not require session storage. */ }
  const make = (tag, className, text) => {
    const el = document.createElement(tag);
    if (className) el.className = className;
    if (text) el.textContent = text;
    return el;
  };
  function link(item, mode) {
    const url = new URL(item.page, home);
    if (mode) url.searchParams.set("reading", mode);
    if (mode !== "start") url.hash = item.id;
    return url.href;
  }
  function same(a, b) { return a && b && a.page === b.page && a.id === b.id; }
  const keyOf = item => marksKey + item.page + "#" + item.id;
  function passageText(p) {
    const copy = p.querySelector(".words").cloneNode(true);
    copy.querySelectorAll("rt, rp").forEach(node => node.remove());
    return copy.textContent.replace(/\s+/g, " ").trim();
  }
  function record(p) {
    return {page: pageName, id: p.id, title: article.dataset.title,
      date: p.closest("[data-entry-date]")?.dataset.entryDate || article.dataset.date,
      sample: passageText(p).slice(0, 45), at: Date.now()};
  }

  // Existing v1 bookmarks and the primary reading position keep their original keys.
  const initialLast = read(lastKey);
  const initialProgress = pageName ? (initialLast?.page === pageName ? initialLast : read(progressKey(pageName))) : null;
  const initialHash = location.hash.slice(1);
  const mode = new URL(location.href).searchParams.get("reading");
  function setReference(item) {
    reference = valid(item) ? item : null;
    try {
      if (reference) session?.setItem(returnKey, JSON.stringify(reference));
      else session?.removeItem(returnKey);
    } catch { /* Retain the return position in this page's memory. */ }
  }
  if (article) {
    if (mode === "resume" || mode === "start") setReference(null);
    else if (initialHash.startsWith("p-") && initialLast && !same(initialLast, {page:pageName,id:initialHash})) {
      if (!reference) setReference(initialLast);
    } else if (reference?.page === pageName && mode !== "bookmark") setReference(null);
  }

  const toast = document.querySelector("[data-status]") || make("p");
  toast.className = "reader-toast";
  toast.setAttribute("role", "status");
  toast.setAttribute("aria-live", "polite");
  toast.setAttribute("aria-atomic", "true");
  toast.hidden = true;
  const toastText = make("span", "reader-message");
  const undo = make("button", "reader-undo", "元に戻す"); undo.type = "button"; undo.hidden = true;
  const dismiss = make("button", "reader-dismiss", "閉じる");
  dismiss.type = "button"; dismiss.setAttribute("aria-label", "通知を閉じる");
  toast.replaceChildren(toastText, undo, dismiss);
  document.body.append(toast);
  function hideMessage() { clearTimeout(timer); toast.hidden = true; }
  dismiss.addEventListener("click", hideMessage);
  function message(text, options = {}) {
    clearTimeout(timer);
    toastText.textContent = text;
    undo.hidden = !options.undo;
    toast.hidden = false;
    if (!options.sticky && !options.undo) timer = setTimeout(hideMessage, 5000);
  }
  function write(key, value, quiet = false) {
    try {
      if (!db) throw new Error("storage unavailable");
      db.setItem(key, JSON.stringify(value));
      return true;
    } catch {
      if (!quiet) message("保存できませんでした。ブラウザーの保存設定や空き容量をご確認ください。", {sticky:true});
      return false;
    }
  }
  function remove(key) {
    try {
      if (!db) throw new Error("storage unavailable");
      db.removeItem(key); return true;
    } catch {
      message("しおりを外せませんでした。ブラウザーの保存設定をご確認ください。", {sticky:true});
      return false;
    }
  }
  if (initialLast && !read(progressKey(initialLast.page))) write(progressKey(initialLast.page), initialLast, true);

  const dialog = make("dialog", "reader-dialog");
  dialog.id = "reader-bookmarks";
  dialog.setAttribute("aria-labelledby", "reader-bookmarks-title");
  const dialogHead = make("header", "reader-dialog-head");
  const dialogTitle = make("h2", "", "しおり"); dialogTitle.id = "reader-bookmarks-title"; dialogTitle.tabIndex = -1;
  const close = make("button", "reader-close", "閉じる");
  close.type = "button"; close.setAttribute("aria-label", "しおり一覧を閉じる");
  dialogHead.append(dialogTitle, close);
  const storageNote = make("p", "reader-storage-note", "しおりは、この端末のこのブラウザーに保存されます。ブラウザーの保存データを消すと、しおりも消えます。");
  const marks = make("div", "reader-marks");
  const empty = make("p", "reader-empty", "まだしおりはありません。本文の段落にある「しおり」で、気になる文章を残せます。");
  dialog.append(dialogHead, storageNote, empty, marks);
  document.body.append(dialog);

  const bar = make("nav", "reader-bar"); bar.setAttribute("aria-label", "読書の操作");
  const back = make("div", "reader-return"); back.hidden = true;
  const backTitle = make("span", "reader-return-title");
  const backLink = make("a", "reader-return-link", "元の読みかけへ戻る");
  const adopt = make("button", "reader-adopt", "ここから読み進める"); adopt.type = "button";
  back.append(backTitle, backLink, adopt);
  const barActions = make("div", "reader-bar-actions");
  const contents = make("a", "", "目次"); contents.href = home.href;
  const openButton = make("button", "", "しおり"); openButton.type = "button";
  openButton.dataset.openBookmarks = "";
  openButton.setAttribute("aria-haspopup", "dialog"); openButton.setAttribute("aria-controls", dialog.id);
  barActions.append(contents, openButton); bar.append(back, barActions);
  document.body.append(bar);
  const topOpen = document.querySelector('.series-tools a[href$="#bookmarks"]');
  if (topOpen) {
    topOpen.dataset.openBookmarks = "";
    topOpen.setAttribute("aria-haspopup", "dialog"); topOpen.setAttribute("aria-controls", dialog.id);
  }

  const resume = make("section", "reader-resume"); resume.setAttribute("aria-label", "前回の読みかけ");
  const resumeKicker = make("p", "reader-kicker", "前回の読みかけ");
  const resumeTitle = make("p", "reader-title");
  const resumeSample = make("p", "reader-sample");
  const resumeActions = make("div", "reader-actions");
  const resumeLink = make("a", "reader-primary", "続きから読む");
  const startLink = make("a", "reader-secondary", "この話の冒頭から");
  resumeActions.append(resumeLink, startLink);
  resume.append(resumeKicker, resumeTitle, resumeSample, resumeActions);
  if (article) article.querySelector(".headline").after(resume);
  else document.querySelector(".series-cover > div")?.append(resume);
  document.querySelector("[data-resume]")?.remove();
  const firstEpisode = document.querySelector(".toc a");
  function showResume() {
    const item = article ? initialProgress : read(lastKey);
    resume.hidden = Boolean(article && (!item || initialHash.startsWith("p-") || mode === "start"));
    if (item) {
      resumeKicker.textContent = "前回の読みかけ";
      resumeTitle.textContent = item.title;
      resumeSample.textContent = item.sample + (item.sample.length >= 45 ? "…" : "");
      resumeLink.href = link(item, "resume"); resumeLink.textContent = "続きから読む";
      startLink.href = link(item, "start");
      resumeTitle.hidden = resumeSample.hidden = startLink.hidden = false;
    } else if (!article && firstEpisode) {
      resumeKicker.textContent = "ここから読み始める";
      resumeLink.textContent = "第一話から読む"; resumeLink.href = firstEpisode.href;
      resumeTitle.hidden = resumeSample.hidden = startLink.hidden = true;
    }
  }
  showResume();
  function sizeBar() {
    document.body.style.setProperty("--reader-bar-height", Math.ceil(bar.getBoundingClientRect().height) + "px");
  }
  function updateReturn() {
    back.hidden = !reference;
    if (reference) {
      backTitle.textContent = reference.title + "の読みかけを保持しています";
      backLink.href = link(reference, "resume");
    }
    adopt.hidden = !article;
    sizeBar();
  }
  if (typeof ResizeObserver !== "undefined") new ResizeObserver(sizeBar).observe(bar);
  addEventListener("resize", sizeBar);

  function allMarks() {
    try {
      return Object.keys(db || {}).filter(k => k.startsWith(marksKey)).map(k => read(k)).filter(Boolean)
        .sort((a,b) => Number.parseInt(a.page,10) - Number.parseInt(b.page,10) || Number(a.id.slice(2))-Number(b.id.slice(2)));
    } catch { return []; }
  }
  function updateButtons() {
    for (const p of paragraphs) {
      const b = p.querySelector(".mark");
      if (!b) continue;
      const marked = Boolean(read(keyOf(record(p))));
      b.setAttribute("aria-pressed", String(marked));
      b.setAttribute("aria-label", (marked ? "しおりを外す　" : "しおりを挟む　") + passageText(p).slice(0, 24));
      b.querySelector(".mark-label").textContent = marked ? "しおり済み" : "しおり";
    }
  }
  function focusMark(item) {
    if (dialog.open) ([...marks.querySelectorAll("a")].find(a => a.dataset.markKey === keyOf(item)) || dialogTitle).focus({preventScroll:true});
    else {
      const target = paragraphs.find(p => p.id === item.id && item.page === pageName)?.querySelector(".mark")
        || [...document.querySelectorAll("[data-marks] a")].find(a => a.dataset.markKey === keyOf(item));
      target?.focus({preventScroll:true});
    }
  }
  function deleteMark(item) {
    if (!remove(keyOf(item))) return;
    undoItem = item; autoSaveFailed = false; refresh(); message("しおりを外しました。", {undo:true});
    undo.focus({preventScroll:true});
  }
  undo.addEventListener("click", () => {
    if (!undoItem || !write(keyOf(undoItem), undoItem)) return;
    const restored = undoItem; undoItem = null;
    refresh(); message("しおりを元に戻しました。"); focusMark(restored);
  });
  function makeRow(item, showTitle = false) {
    const row = make("li", "reader-mark-row");
    const a = make("a"); a.href = link(item, "bookmark"); a.dataset.markKey = keyOf(item);
    if (showTitle) a.append(make("span", "reader-mark-title", item.title));
    a.append(make("span", "reader-mark-number", "段落 " + Number(item.id.slice(2))),
      make("span", "reader-mark-sample", item.sample + (item.sample.length >= 45 ? "…" : "")));
    a.addEventListener("click", event => visitBookmark(event, item));
    const del = make("button", "reader-remove", "外す"); del.type = "button";
    del.setAttribute("aria-label", item.title + "のしおりを外す　" + item.sample.slice(0,12));
    del.addEventListener("click", () => deleteMark(item));
    row.append(a, del); return row;
  }
  function refresh() {
    updateButtons();
    const items = allMarks();
    for (const control of document.querySelectorAll("[data-open-bookmarks]")) control.textContent = "しおり " + items.length + "件";
    dialogTitle.textContent = "しおり " + items.length + "件";
    empty.hidden = items.length > 0; marks.replaceChildren();
    let list, currentPage;
    for (const item of items) {
      if (item.page !== currentPage) {
        const group = make("section", "reader-mark-group"); list = make("ul");
        group.append(make("h3", "", item.title), list); marks.append(group); currentPage = item.page;
      }
      list.append(makeRow(item));
    }
    // Keep the old #bookmarks destination and static fallback useful.
    const legacy = document.querySelector("[data-marks]");
    if (legacy) {
      legacy.replaceChildren(...items.map(item => makeRow(item, true)));
      document.querySelector("[data-empty]").hidden = items.length > 0;
      const summary = document.querySelector("#bookmarks summary");
      if (summary) summary.textContent = "自分のしおり " + items.length + "件";
    }
    updateReturn();
    if (!article) showResume();
  }
  for (const p of paragraphs) {
    const button = make("button", "mark"); button.type = "button";
    button.innerHTML = '<svg class="mark-icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M6 3h12v18l-6-4-6 4z"/></svg><span class="mark-label"></span>';
    p.append(button);
    button.addEventListener("click", () => {
      const item = record(p);
      if (read(keyOf(item))) deleteMark(item);
      else if (write(keyOf(item), item)) { autoSaveFailed = false; refresh(); message("この段落にしおりを挟みました。"); }
    });
  }

  function openPanel(event) {
    event?.preventDefault();
    if (dialog.open) return;
    if (typeof dialog.showModal !== "function") { location.href = new URL("#bookmarks", home).href; return; }
    track();
    opener = event?.currentTarget || document.activeElement;
    lock = {x:scrollX,y:scrollY,position:document.body.style.position,top:document.body.style.top,width:document.body.style.width};
    document.body.style.position = "fixed"; document.body.style.top = -lock.y + "px"; document.body.style.width = "100%";
    document.body.classList.add("reader-panel-open");
    dialog.append(toast); dialog.showModal(); dialogTitle.focus({preventScroll:true});
  }
  function restorePanel() {
    if (!lock) return;
    document.body.append(toast); document.body.classList.remove("reader-panel-open");
    const previous = lock; lock = null;
    document.body.style.position = previous.position; document.body.style.top = previous.top; document.body.style.width = previous.width;
    moving = true; window.scrollTo({left:previous.x,top:previous.y,behavior:"instant"});
    requestAnimationFrame(() => { moving = false; });
    if (opener?.isConnected) opener.focus({preventScroll:true});
  }
  close.addEventListener("click", () => dialog.close());
  dialog.addEventListener("close", restorePanel);
  dialog.addEventListener("click", event => {
    if (event.target !== dialog) return;
    const r = dialog.getBoundingClientRect();
    if (event.clientX < r.left || event.clientX > r.right || event.clientY < r.top || event.clientY > r.bottom) dialog.close();
  });
  for (const control of document.querySelectorAll("[data-open-bookmarks]")) control.addEventListener("click", openPanel);

  function visible() { return paragraphs.filter(p => p.getClientRects().length && !p.closest("details:not([open])")); }
  function readingEdge() {
    const header = document.querySelector(".topbar")?.getBoundingClientRect().bottom || 0;
    return Math.max(100, header + 40);
  }
  function currentPassage() {
    const rows = visible(), anchor = readingEdge();
    return rows.filter(p => p.getBoundingClientRect().top <= anchor).at(-1)
      || rows.find(p => p.getBoundingClientRect().top < innerHeight - bar.getBoundingClientRect().height);
  }
  function rememberHistoryPosition(p = currentPassage()) {
    if (!article) return;
    const state = history.state && typeof history.state === "object" ? history.state : {};
    history.replaceState({...state, azumaReader:{page:pageName, view:p ? record(p) : null,
      reference, awaitingChoice, y:lock?.y ?? scrollY}}, "", location.href);
  }
  function restoreHistoryPosition(state) {
    if (!state || state.page !== pageName) return false;
    setReference(state.reference); awaitingChoice = Boolean(state.awaitingChoice); updateReturn();
    moving = restoringHistory = true;
    // Complete the history traversal before restoring our paragraph. The browser
    // may otherwise restore the modal's fixed-body scroll position after popstate.
    setTimeout(() => {
      if (!awaitingChoice && valid(state.view)) reveal(state.view.id);
      else scrollTo({top:Number.isFinite(state.y) ? state.y : 0,behavior:"instant"});
      requestAnimationFrame(() => { moving = false; restoringHistory = false; });
    }, 0);
    return true;
  }
  function save(p) {
    if (!p || !article || active === p.id || autoSaveFailed) return;
    const item = record(p);
    if (!write(progressKey(pageName), item) || (!reference && !write(lastKey, item))) { autoSaveFailed = true; return; }
    active = p.id; rememberHistoryPosition(p);
  }
  function track() {
    if (!ready || awaitingChoice || moving || restoringHistory || lock || dialog.open || !article) return;
    save(currentPassage());
  }
  function reveal(id) {
    const p = paragraphs.find(p => p.id === id);
    if (!p) return false;
    for (let el = p.parentElement; el && el !== article; el = el.parentElement) if (el.tagName === "DETAILS") el.open = true;
    moving = true; p.scrollIntoView({block:"start",behavior:"instant"});
    const words = p.querySelector(".words"); words.tabIndex = -1; words.focus({preventScroll:true});
    paragraphs.forEach(row => row.classList.remove("reader-target")); p.classList.add("reader-target");
    setTimeout(() => p.classList.remove("reader-target"), 3000);
    active = null; save(p);
    requestAnimationFrame(() => { moving = false; });
    return true;
  }
  function rememberBeforeReference(item) {
    if (reference) return;
    track();
    const last = read(lastKey);
    if (last && !same(last,item)) setReference(last);
    updateReturn();
  }
  function visitBookmark(event, item) {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button !== 0) return;
    rememberHistoryPosition();
    rememberBeforeReference(item);
    if (item.page !== pageName) return;
    event.preventDefault();
    if (dialog.open) { dialog.close(); restorePanel(); }
    awaitingChoice = false;
    history.pushState(null, "", link(item,"bookmark"));
    requestAnimationFrame(() => reveal(item.id));
  }
  adopt.addEventListener("click", () => {
    const p = currentPassage();
    if (!p) return;
    const item = record(p);
    if (!write(progressKey(pageName), item) || !write(lastKey, item)) return;
    setReference(null); active = p.id; awaitingChoice = false; autoSaveFailed = false;
    rememberHistoryPosition(p);
    updateReturn(); message("ここからの読みかけを保存しました。");
  });
  for (const control of [backLink,resumeLink,startLink]) control.addEventListener("click", event => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button !== 0) return;
    if (control.href === location.href) {
      event.preventDefault(); setReference(null); awaitingChoice = false;
      const id = new URL(control.href).hash.slice(1);
      if (id) reveal(id);
      updateReturn(); return;
    }
    // Do not let pagehide replace the chosen destination with the outgoing viewport.
    moving = true;
  });
  for (const a of document.querySelectorAll('a[href^="#p-"]')) {
    const p = paragraphs.find(row => row.id === a.hash.slice(1));
    if (!p) continue;
    // Copying or opening a citation in a new tab keeps the canonical paragraph URL.
    a.href = link(record(p));
    a.addEventListener("click", event => visitBookmark(event, record(p)));
  }

  if (article) {
    let seen = false;
    try { seen = db?.getItem(prefix + "help") === "seen"; } catch { /* The help is still readable. */ }
    if (!seen) {
      const help = make("aside", "reader-help");
      help.append(make("p", "", "読みかけは自動保存。気になる段落には、しおりを挟めます。"));
      const dismissHelp = make("button", "", "わかりました"); dismissHelp.type = "button";
      help.append(dismissHelp); resume.after(help);
      dismissHelp.addEventListener("click", () => help.remove());
      try { db?.setItem(prefix + "help", "seen"); } catch { /* Nonessential preference. */ }
    }
  }
  document.body.classList.add("reader-ready"); refresh();
  if (storageProblem) { storageNote.textContent = storageProblem; message(storageProblem, {sticky:true}); }

  window.addEventListener("storage", refresh);
  window.addEventListener("pageshow", event => {
    if (!event.persisted) return;
    if (dialog.open) { dialog.close(); restorePanel(); }
    if (restoreHistoryPosition(history.state?.azumaReader)) { refresh(); return; }
    reference = read(returnKey, session);
    if (reference?.page === pageName && new URL(location.href).searchParams.get("reading") !== "bookmark") {
      const origin = reference; setReference(null); write(lastKey, origin, true);
    }
    moving = false; refresh();
  });
  function onLocationChange(event) {
    if (!article) return;
    if (event.type === "hashchange" && restoringHistory) return;
    if (event.type === "popstate" && restoreHistoryPosition(event.state?.azumaReader)) return;
    const id = location.hash.slice(1), selectedMode = new URL(location.href).searchParams.get("reading");
    if (selectedMode === "resume" || selectedMode === "start"
      || (event.type === "popstate" && selectedMode !== "bookmark"
        && (!id || same(reference, {page:pageName,id})))) setReference(null);
    else {
      const p = paragraphs.find(row => row.id === id);
      if (p) rememberBeforeReference(record(p));
    }
    awaitingChoice = false;
    if (id) reveal(id);
    else if (event.type === "popstate") {
      active = null; moving = true;
      requestAnimationFrame(() => { moving = false; track(); });
    }
    updateReturn();
  }
  addEventListener("hashchange", onLocationChange);
  addEventListener("popstate", onLocationChange);
  function onStart() {
    ready = true;
    if (!article) { if (location.hash === "#bookmarks") openPanel(); return; }
    const historyRestore = performance.getEntriesByType("navigation")[0]?.type === "back_forward"
      && restoreHistoryPosition(history.state?.azumaReader);
    if (historyRestore) { /* The history entry knows where reading actually stopped. */ }
    else if (initialHash.startsWith("p-")) {
      if (!reveal(initialHash)) message("この段落が見つかりませんでした。この話の冒頭からお読みいただけます。", {sticky:true});
    } else if (mode === "start") { awaitingChoice = false; active = null; save(paragraphs[0]); }
    else if (initialProgress) { awaitingChoice = true; rememberHistoryPosition(null); }
    else track();
    let queued = false;
    addEventListener("scroll", () => {
      if (moving || restoringHistory || lock || dialog.open || queued) return;
      if (awaitingChoice && visible()[0]?.getBoundingClientRect().top <= readingEdge()) awaitingChoice = false;
      queued = true; requestAnimationFrame(() => { queued = false; track(); });
    }, {passive:true});
    addEventListener("pagehide", track);
    document.addEventListener("visibilitychange", () => { if (document.hidden) track(); });
  }
  if (document.readyState === "complete") onStart(); else addEventListener("load",onStart,{once:true});
})();
