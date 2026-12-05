(() => {
  "use strict";
  const home = new URL(".", document.currentScript.src);
  const prefix = "kuranpo:azumakagami:v1:";
  const lastKey = prefix + "last";
  const marksKey = prefix + "mark:";
  const status = document.querySelector("[data-status]");
  const article = document.querySelector("[data-episode]");
  const paragraphs = [...document.querySelectorAll("[data-passage]")];
  function message(text) { if (status) status.textContent = text; }
  let db;
  try {
    db = window.localStorage;
    db.setItem(prefix + "probe", "1");
    db.removeItem(prefix + "probe");
  } catch {
    if (status) status.classList.remove("sr");
    message("このブラウザーではしおりを保存できません。");
    return;
  }
  function read(key) {
    try {
      const item = JSON.parse(db.getItem(key));
      if (item && /^\d{3,}\.html$/.test(item.page) && /^p-\d+$/.test(item.id)
          && typeof item.title === "string" && typeof item.sample === "string") return item;
    } catch { /* Ignore an incomplete record. */ }
    return null;
  }
  function write(key, record) {
    try { db.setItem(key, JSON.stringify(record)); return true; }
    catch { message("しおりを保存できませんでした。ブラウザーの空き容量をご確認ください。"); return false; }
  }
  function url(item) { return new URL(item.page + "#" + item.id, home).href; }
  function keyOf(item) { return marksKey + item.page + "#" + item.id; }
  function passageText(p) {
    const copy = p.querySelector(".words").cloneNode(true);
    copy.querySelectorAll("rt, rp").forEach(node => node.remove());
    return copy.textContent.replace(/\s+/g, " ");
  }
  function record(p) {
    return {page: article.dataset.episode, id: p.id, title: article.dataset.title, date: p.closest("[data-entry-date]")?.dataset.entryDate || article.dataset.date,
      sample: passageText(p).slice(0, 45), at: Date.now()};
  }
  function refresh() {
    const last = read(lastKey);
    const resume = document.querySelector("[data-resume]");
    if (resume) {
      resume.hidden = !last;
      if (last) { resume.href = url(last); resume.textContent = ["続きから読む", last.date, last.title].filter(Boolean).join("　"); }
    }
    paragraphs.forEach(p => {
      const b = p.querySelector("button");
      const marked = Boolean(read(keyOf(record(p))));
      b.setAttribute("aria-pressed", String(marked));
      b.textContent = marked ? "しおりを外す" : "しおりを挟む";
      b.setAttribute("aria-label", b.textContent + "　" + passageText(p).slice(0, 15));
    });
    const list = document.querySelector("[data-marks]");
    if (!list) return;
    const marks = Object.keys(db).filter(k => k.startsWith(marksKey)).map(read).filter(Boolean)
      .sort((a,b) => b.at - a.at);
    document.querySelector("[data-empty]").hidden = marks.length > 0;
    list.replaceChildren();
    for (const item of marks) {
      const row = document.createElement("li");
      const a = document.createElement("a"); a.href = url(item);
      const title = document.createElement("strong"); title.textContent = item.title;
      const sample = document.createElement("span"); sample.textContent = item.sample + "…";
      a.append(title, sample);
      const del = document.createElement("button"); del.type = "button"; del.textContent = "外す";
      del.setAttribute("aria-label", item.title + "のしおりを外す　" + item.sample.slice(0,12));
      del.addEventListener("click", () => {
        const next = row.nextElementSibling || row.previousElementSibling;
        const focusId = next?.querySelector("a").href;
        db.removeItem(keyOf(item)); refresh(); message("しおりを外しました。");
        ([...list.querySelectorAll("a")].find(a => a.href === focusId) || document.querySelector("#bookmarks summary"))?.focus();
      });
      row.append(a,del); list.append(row);
    }
  }
  for (const p of paragraphs) {
    const b = document.createElement("button"); b.className = "mark"; b.type = "button";
    p.append(b);
    b.addEventListener("click", () => {
      const item = record(p), key = keyOf(item);
      if (read(key)) { db.removeItem(key); message("しおりを外しました。"); }
      else if (write(key,item)) message("この段落にしおりを挟みました。");
      refresh();
    });
  }
  refresh();
  window.addEventListener("storage", refresh);
  window.addEventListener("pageshow", refresh);
  if (!article) return;
  let active = null;
  function save(p) {
    if (!p || active === p.id) return;
    if (write(lastKey, record(p))) active = p.id;
  }
  const visible = () => paragraphs.filter(p => p.getClientRects().length && !p.closest("details:not([open])"));
  function track() {
    const anchor = window.innerHeight * 0.33;
    const rows = visible();
    const reached = rows.filter(p => p.getBoundingClientRect().top <= anchor);
    const nearest = reached.at(-1) || rows.find(p => p.getBoundingClientRect().top < window.innerHeight);
    if (nearest) save(nearest);
  }
  function reveal(id) {
    const p = paragraphs.find(p => p.id === id);
    if (!p) return false;
    const disclosure = p.closest("details");
    if (disclosure) disclosure.open = true;
    p.scrollIntoView({block:"start"}); save(p);
    return true;
  }
  const last = read(lastKey);
  const onStart = () => {
    if (location.hash) {
      if (!reveal(location.hash.slice(1))) track();
    } else if (last?.page === article.dataset.episode) reveal(last.id);
    else track();
    let queued = false;
    addEventListener("scroll", () => {
      if (queued) return;
      queued = true; requestAnimationFrame(() => { queued = false; track(); });
    }, {passive:true});
    addEventListener("pagehide", track);
    document.addEventListener("visibilitychange", () => { if (document.hidden) track(); });
    addEventListener("hashchange", () => reveal(location.hash.slice(1)));
  };
  if (document.readyState === "complete") onStart(); else addEventListener("load",onStart,{once:true});
})();
