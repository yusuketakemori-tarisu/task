/* ============================================================
   資料ハブ本体（index.html）の動作
   ・データはブラウザの localStorage に保存します（外部への通信はしません）
   ・配布用データは hub-data.js（window.HUB_PRESET）から読み込みます
   ============================================================ */
(function () {
  "use strict";
  const KEY = "shiryo-hub-v1";
  const PKEY = KEY + "-projects";
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const icon = (id, size) => `<svg width="${size || 16}" height="${size || 16}"><use href="#${id}"/></svg>`;
  const pref = (k, v) => { try { if (v === undefined) return localStorage.getItem(KEY + ":" + k); localStorage.setItem(KEY + ":" + k, v); } catch {} return null; };
  // Open a dialog with a fresh returnValue (Esc would otherwise reuse the previous "ok").
  const openDialog = (d) => { d.returnValue = ""; d.showModal(); };

  // ---------- storage ----------
  function load() { try { const a = JSON.parse(localStorage.getItem(KEY) || "[]"); return Array.isArray(a) ? a : []; } catch { return []; } }
  function loadProjects() {
    try {
      const a = JSON.parse(localStorage.getItem(PKEY) || "[]");
      return Array.isArray(a) ? a.filter((p) => p && p.name).map((p) => ({ name: String(p.name), note: String(p.note || "") })) : [];
    } catch { return []; }
  }
  function save() {
    try { localStorage.setItem(KEY, JSON.stringify(items)); localStorage.setItem(PKEY, JSON.stringify(projects)); }
    catch { toast("保存できませんでした（ブラウザの保存領域が使えません）"); }
  }
  let items = load();
  let projects = loadProjects();
  const hasProject = (name) => projects.some((p) => p.name === name);
  function ensureProject(name, note) {
    name = String(name || "").trim();
    if (name && !hasProject(name)) projects.push({ name, note: note || "" });
    return name;
  }
  // Older data has no projects / order fields: fill them in.
  (function normalize() {
    let max = -1;
    items.forEach((i) => { if (typeof i.order === "number") max = Math.max(max, i.order); });
    items.forEach((i) => {
      if (!Array.isArray(i.projects)) i.projects = [];
      if (typeof i.order !== "number") i.order = ++max;
      i.projects.forEach((p) => ensureProject(p));
    });
  })();

  let cur = pref("project") || "";                 // "" = すべてのプロジェクト
  if (cur && !hasProject(cur)) cur = "";
  let filter = pref("group") || "__all";
  let view = pref("view") || "list";
  let sel = -1;
  let editingId = null;
  $("sort").value = pref("sort") || "manual";
  if (!$("sort").value) $("sort").value = "manual";

  // ---------- path parsing ----------
  function clean(raw) {
    let s = String(raw || "").trim();
    if (/^".*"$/.test(s) || /^'.*'$/.test(s)) s = s.slice(1, -1).trim(); // Windows の「パスのコピー」は "" 付き
    return s;
  }
  const encSegs = (segs) => segs.map((p) => encodeURIComponent(p)).join("/");
  function parse(raw) {
    const s = clean(raw);
    let kind = "unknown", href = null;
    if (/^file:/i.test(s)) { kind = "file"; href = s; }
    else if (/^https?:\/\//i.test(s)) { kind = "web"; href = s; }
    else if (/^[a-z]:([\\/]|$)/i.test(s)) {                // C:\foo\bar
      kind = "file";
      href = "file:///" + s[0].toUpperCase() + ":/" + encSegs(s.slice(2).split(/[\\/]+/).filter(Boolean)) + (/[\\/]$/.test(s) ? "/" : "");
    }
    else if (/^(\\\\|\/\/)[^\\/]/.test(s)) {               // \\server\share\foo
      kind = "file";
      const segs = s.slice(2).split(/[\\/]+/).filter(Boolean);
      href = "file://" + segs.shift() + "/" + encSegs(segs) + (/[\\/]$/.test(s) ? "/" : "");
    }
    else if (/^\//.test(s)) {                               // /Users/me/foo
      kind = "file";
      href = "file:///" + encSegs(s.split("/").filter(Boolean)) + (/\/$/.test(s) ? "/" : "");
    }
    else if (/^[a-z][a-z0-9+.-]+:/i.test(s) && !/^(javascript|data|vbscript):/i.test(s)) { kind = "app"; href = s; }
    else if (/^www\.|^[\w-]+(\.[\w-]+)+(\/|$)/i.test(s)) { kind = "web"; href = "https://" + s; }

    let base = "";
    try {
      const u = href ? new URL(href) : null;
      const p = u ? decodeURIComponent(u.pathname) : s;
      base = p.split(/[\\/]/).filter(Boolean).pop() || (u ? u.hostname : s);
      if (kind === "web" && u && (u.pathname === "/" || !u.pathname)) base = u.hostname;
    } catch { base = s.split(/[\\/]/).filter(Boolean).pop() || s; }
    const m = /\.([a-z0-9]{1,6})$/i.exec(base);
    let ext = m ? m[1].toLowerCase() : "";
    const isDir = kind === "file" && (!ext || /[\\/]$/.test(s));
    if (kind === "web" && !/\.(pdf|xlsx?|xlsm|csv|docx?|pptx?)$/i.test(base)) ext = "";
    return { raw: s, kind, href, ext, isDir, base };
  }
  function typeOf(p) {
    if (p.isDir) return { c: "--t-dir", svg: "i-folder-fill", label: "フォルダ" };
    const e = p.ext;
    if (e === "pdf") return { c: "--t-pdf", txt: "PDF", label: "PDF" };
    if (/^(xlsx?|xlsm|csv|tsv)$/.test(e)) return { c: "--t-xls", txt: e === "csv" ? "CSV" : "XLS", label: "Excel" };
    if (/^(docx?|rtf)$/.test(e)) return { c: "--t-doc", txt: "DOC", label: "Word" };
    if (/^pptx?$/.test(e)) return { c: "--t-ppt", txt: "PPT", label: "PowerPoint" };
    if (p.kind === "web") return { c: "--t-web", svg: "i-globe", label: "Web" };
    if (p.kind === "app") return { c: "--t-app", svg: "i-bolt", label: "アプリ" };
    if (e) return { c: "--t-etc", txt: e.slice(0, 4).toUpperCase(), label: e.toUpperCase() };
    return { c: "--t-etc", txt: "?", label: "不明" };
  }
  function ficon(p, cls) {
    const t = typeOf(p);
    return `<span class="ficon ${cls || ""}" style="--c:var(${t.c})" title="${esc(t.label)}">${t.svg ? icon(t.svg, 20) : t.txt}</span>`;
  }
  const stripExt = (name) => name.replace(/\.[a-z0-9]{1,6}$/i, "") || name;

  // ---------- model ----------
  const uid = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 7);
  const nextOrder = () => items.reduce((m, i) => Math.max(m, typeof i.order === "number" ? i.order : -1), -1) + 1;
  function makeItem(target, extra) {
    const p = parse(target);
    return Object.assign({
      id: uid(), target: p.raw, name: stripExt(p.base), group: "", tags: [], note: "", projects: [],
      fav: false, order: nextOrder(), opens: 0, lastOpened: 0, created: Date.now()
    }, extra || {});
  }
  // "表示名 | パス" → {name, target}。行頭が URL スキーム（https:, ms-excel: など。1文字ドライブ C: は除く）なら | は区切りにしない
  function splitLine(line) {
    line = line.trim();
    const bar = line.indexOf("|");
    if (bar > 0 && !/^[a-z][a-z0-9+.-]+:/i.test(line)) return { name: line.slice(0, bar).trim(), target: clean(line.slice(bar + 1)) };
    return { name: "", target: clean(line) };
  }
  const keyOf = (t) => clean(t).toLowerCase();
  const cleanProjects = (arr) => [...new Set((Array.isArray(arr) ? arr : []).map((x) => String(x).trim()).filter(Boolean))];
  function addMany(lines, opts) {
    opts = opts || {};
    const known = new Set(items.map((i) => keyOf(i.target)));
    const projs = cleanProjects(opts.projects);
    projs.forEach((p) => ensureProject(p));
    let added = 0, dup = 0;
    for (const line of lines) {
      if (!line.trim() || line.trim().startsWith("#")) continue;
      const { name, target } = splitLine(line);
      if (!target) continue;
      if (known.has(keyOf(target))) { dup++; continue; }
      known.add(keyOf(target));
      const it = makeItem(target, { group: (opts.group || "").trim(), note: opts.desc || "", projects: projs.slice(), fav: !!opts.fav });
      if (name) it.name = name;
      items.push(it); added++;
    }
    save(); render();
    toast(added ? `${added} 件追加しました` + (dup ? `（重複 ${dup} 件はスキップ）` : "") : "すでに登録済みです");
    return added;
  }

  // ---------- scope (project) & lists ----------
  const isCommon = (i) => !i.projects.length;
  const inScope = (i) => !cur || isCommon(i) || i.projects.includes(cur);
  const scoped = () => items.filter(inScope);
  const byOrder = (a, b) => a.order - b.order;
  const isManual = () => $("sort").value === "manual" && filter !== "__recent";

  function groups(list) {
    const map = new Map();
    for (const i of list) { const g = i.group || ""; map.set(g, (map.get(g) || 0) + 1); }
    return [...map.entries()].sort((a, b) => (a[0] === "") - (b[0] === "") || a[0].localeCompare(b[0], "ja"));
  }
  function visible() {
    const q = $("search").value.trim().toLowerCase().split(/\s+/).filter(Boolean);
    const arr = scoped().filter((i) => {
      if (filter === "__fav" && !i.fav) return false;
      if (filter === "__recent" && !i.lastOpened) return false;
      if (filter === "__only" && !(cur && i.projects.includes(cur))) return false;
      if (filter === "__common" && !isCommon(i)) return false;
      if (filter.startsWith("g:") && (i.group || "") !== filter.slice(2)) return false;
      if (!q.length) return true;
      const hay = [i.name, i.target, i.group, i.note, (i.tags || []).join(" "), i.projects.join(" ")].join(" ").toLowerCase();
      return q.every((w) => hay.includes(w.replace(/^#/, "")));
    });
    if (filter === "__recent") return arr.sort((a, b) => b.lastOpened - a.lastOpened).slice(0, 30);
    const by = {
      manual: byOrder,
      freq: (a, b) => b.opens - a.opens || b.lastOpened - a.lastOpened || byOrder(a, b),
      recent: (a, b) => b.lastOpened - a.lastOpened || b.created - a.created,
      name: (a, b) => a.name.localeCompare(b.name, "ja", { numeric: true }),
      added: (a, b) => b.created - a.created
    }[$("sort").value] || byOrder;
    return arr.sort(by);
  }

  // ---------- render helpers ----------
  function ago(t) {
    if (!t) return "";
    const d = (Date.now() - t) / 1000;
    if (d < 60) return "たった今";
    if (d < 3600) return Math.floor(d / 60) + "分前";
    if (d < 86400) return Math.floor(d / 3600) + "時間前";
    if (d < 86400 * 30) return Math.floor(d / 86400) + "日前";
    return new Date(t).toLocaleDateString("ja-JP");
  }
  function fmtDate(t) { return t ? new Date(t).toLocaleDateString("ja-JP", { year: "numeric", month: "short", day: "numeric" }) : "—"; }
  function linkAttrs(it, p) {
    return p.href ? `href="${esc(p.href)}" target="_blank" rel="noopener" data-open="${it.id}"` : `href="#" data-open="${it.id}"`;
  }
  const folderHref = (p) => esc(p.href.replace(/\/[^/]*$/, "/"));
  function actions(it, p) {
    return `<div class="acts">
      <button class="ibtn" type="button" data-copy="${it.id}" title="パスをコピー" aria-label="パスをコピー">${icon("i-copy")}</button>
      ${p.kind === "file" && !p.isDir ? `<a class="ibtn" href="${folderHref(p)}" target="_blank" rel="noopener" data-folder="${it.id}" title="保存先フォルダを開く" aria-label="保存先フォルダを開く">${icon("i-folder")}</a>` : ""}
      <button class="ibtn" type="button" data-edit="${it.id}" title="編集" aria-label="編集">${icon("i-edit")}</button>
    </div>`;
  }
  function projPills(it) {
    if (cur) {
      if (isCommon(it)) return `<span class="pill c" title="すべてのプロジェクトに表示">共通</span>`;
      return it.projects.filter((p) => p !== cur).map((p) => `<span class="pill p">${esc(p)}</span>`).join("");
    }
    return it.projects.map((p) => `<span class="pill p">${esc(p)}</span>`).join("");
  }
  function metaHtml(it) {
    return [
      projPills(it),
      it.group && !filter.startsWith("g:") ? `<span class="pill g">${esc(it.group)}</span>` : "",
      ...(it.tags || []).map((t) => `<span class="pill tag">#${esc(t)}</span>`),
      it.opens ? `<span class="r-stat">${it.opens}回 · ${ago(it.lastOpened)}</span>` : ""
    ].join("");
  }
  const starBtn = (it) => `<button class="star" type="button" data-fav="${it.id}" aria-pressed="${!!it.fav}" title="${it.fav ? "お気に入りから外す" : "お気に入りに追加"}" aria-label="お気に入り">${icon("i-star", 16)}</button>`;
  const gripBtn = (it) => `<button class="grip" type="button" data-grip title="ドラッグで並べ替え" aria-label="${esc(it.name)} を並べ替え">${icon("i-grip", 16)}</button>`;

  function detailHtml(it, p) {
    const t = typeOf(p);
    const desc = it.note
      ? `<p class="d-desc">${esc(it.note)}</p>`
      : `<p class="d-desc empty-desc">説明はまだありません。<button type="button" class="linkish" data-edit="${it.id}">説明を書く</button></p>`;
    const order = isManual() ? `<span class="d-order"><span>並び順</span>
        <button class="ibtn" type="button" data-move="top" data-mid="${it.id}" title="一番上へ" aria-label="一番上へ">${icon("i-top")}</button>
        <button class="ibtn" type="button" data-move="up" data-mid="${it.id}" title="1つ上へ（Alt+↑）" aria-label="1つ上へ">${icon("i-chev-up")}</button>
        <button class="ibtn" type="button" data-move="down" data-mid="${it.id}" title="1つ下へ（Alt+↓）" aria-label="1つ下へ">${icon("i-chev-down")}</button></span>` : "";
    return `<div class="detail" data-detail>
      <div><p class="d-label">説明</p>${desc}</div>
      <dl class="d-info">
        <div><dt>種類</dt><dd>${esc(t.label)}</dd></div>
        <div><dt>プロジェクト</dt><dd>${it.projects.length ? esc(it.projects.join("、")) : "共通（すべて）"}</dd></div>
        <div><dt>グループ</dt><dd>${esc(it.group || "未分類")}</dd></div>
        <div><dt>開いた回数</dt><dd>${it.opens || 0} 回</dd></div>
        <div><dt>最後に開いた</dt><dd>${it.lastOpened ? ago(it.lastOpened) : "—"}</dd></div>
        <div><dt>登録日</dt><dd>${fmtDate(it.created)}</dd></div>
      </dl>
      <div class="d-path">${esc(it.target)}</div>
      <div class="d-actions">
        <a class="btn" style="text-decoration:none" ${linkAttrs(it, p)}>開く</a>
        <button class="btn ghost" type="button" data-copy="${it.id}">${icon("i-copy")}パスをコピー</button>
        ${p.kind === "file" && !p.isDir ? `<a class="btn ghost" style="text-decoration:none" href="${folderHref(p)}" target="_blank" rel="noopener" data-folder="${it.id}">${icon("i-folder")}保存先フォルダ</a>` : ""}
        <button class="btn ghost${it.fav ? " fav-on" : ""}" type="button" data-fav="${it.id}">${icon("i-star")}${it.fav ? "お気に入り済み" : "お気に入りに追加"}</button>
        <button class="btn ghost" type="button" data-edit="${it.id}">${icon("i-edit")}編集</button>
        ${order}
      </div>
    </div>`;
  }

  // ---------- render ----------
  let shown = [];
  function render() {
    if (cur && !hasProject(cur)) cur = "";
    if ((filter === "__only") && !cur) filter = "__all";
    const sc = scoped();
    const gs = groups(sc);
    if (filter.startsWith("g:") && !gs.some(([g]) => g === filter.slice(2))) filter = "__all";
    const favs = sc.filter((i) => i.fav);
    const weekAgo = Date.now() - 7 * 86400e3;

    // project tabs
    const ptab = (val, label, n) => `<button type="button" class="ptab" data-proj="${esc(val)}" aria-pressed="${cur === val}">${val ? icon("i-case", 14) : icon("i-layers", 14)}${esc(label)}<span class="n">${n}</span></button>`;
    $("projbar").innerHTML = `<span class="plabel">PROJECT</span>` +
      ptab("", "すべて", items.length) +
      projects.map((p) => ptab(p.name, p.name, items.filter((i) => i.projects.includes(p.name)).length) +
        (cur === p.name ? `<button type="button" class="ptab-edit" data-proj-edit title="プロジェクトを編集" aria-label="プロジェクトを編集">${icon("i-edit", 14)}</button>` : "")).join("") +
      `<button type="button" class="ptab new" data-proj-new>${icon("i-plus", 14)}プロジェクト</button>`;
    const P = cur ? projects.find((p) => p.name === cur) : null;
    $("hero-title").innerHTML = P ? `<span class="pj"><small>PROJECT</small></span> ${esc(P.name)}` : `必要な資料に、<em>すぐ届く。</em>`;
    $("hero-desc").textContent = P ? P.note : "";
    $("hero-desc").hidden = !(P && P.note);

    $("st-all").textContent = sc.length;
    $("st-fav").textContent = favs.length;
    $("st-week").textContent = sc.filter((i) => i.lastOpened > weekAgo).length;

    const navBtn = (val, label, n, ic) => `<button type="button" data-f="${esc(val)}" aria-pressed="${filter === val}">${ic}<span class="lbl">${esc(label)}</span><span class="n">${n}</span></button>`;
    $("nav-lib").innerHTML =
      navBtn("__all", "すべて", sc.length, icon("i-layers", 17)) +
      (cur ? navBtn("__only", "専用の資料", sc.filter((i) => i.projects.includes(cur)).length, icon("i-case", 17)) +
             navBtn("__common", "共通の資料", sc.filter(isCommon).length, icon("i-globe", 17)) : "") +
      navBtn("__fav", "お気に入り", favs.length, icon("i-star", 17)) +
      navBtn("__recent", "最近開いた", sc.filter((i) => i.lastOpened).length, icon("i-clock", 17));
    $("nav-grp").innerHTML = gs.length && !(gs.length === 1 && gs[0][0] === "")
      ? gs.map(([g, n]) => navBtn("g:" + g, g || "未分類", n, `<span class="dot"></span>`)).join("")
      : `<p class="hint" style="padding:4px 10px">資料にグループを付けるとここに並びます</p>`;
    $("group-list").innerHTML = groups(items).filter(([g]) => g).map(([g]) => `<option value="${esc(g)}">`).join("");

    // quick access (favorites, in your own order; drag to reorder)
    const q = $("search").value.trim();
    const showTiles = filter === "__all" && !q && favs.length > 0;
    $("quick-panel").hidden = !showTiles;
    if (showTiles) {
      $("tiles").innerHTML = favs.slice().sort(byOrder).slice(0, 12).map((it) => {
        const p = parse(it.target);
        return `<div class="tile" data-id="${it.id}" data-peek="${it.id}">
          <a class="tile-link" ${linkAttrs(it, p)}>${ficon(p, "lg")}<div style="min-width:0"><div class="t-name">${esc(it.name || p.base)}</div><div class="t-sub">${esc(it.group || typeOf(p).label)}</div></div></a>
          <div class="tile-tools">${gripBtn(it)}${starBtn(it)}</div></div>`;
      }).join("");
    }

    // list
    const titles = { __all: "すべての資料", __fav: "お気に入り", __recent: "最近開いた資料", __only: "このプロジェクト専用の資料", __common: "共通の資料" };
    $("list-title").firstChild.textContent = (titles[filter] || (filter.slice(2) || "未分類")) + " ";
    shown = visible();
    if (sel >= shown.length) sel = shown.length - 1;
    $("list-count").textContent = shown.length + " 件";
    document.querySelectorAll(".seg button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.view === view));
    const manual = isManual();

    const list = $("list");
    if (!items.length) {
      list.innerHTML = `<div class="empty"><div class="big">${icon("i-layers", 30)}</div><h4>まだ資料がありません</h4>
        <p>よく使うファイルやフォルダのパス、URL を登録しておくと<br>ここからワンクリックで開けます。</p>
        <button class="btn" type="button" data-act="add">${icon("i-plus")}資料を追加</button>
        <button class="btn ghost" type="button" data-act="sample">サンプルで試す</button></div>`;
    } else if (!shown.length) {
      list.innerHTML = `<div class="empty"><div class="big">${icon("i-search", 28)}</div><h4>見つかりませんでした</h4><p>${cur && !q ? "このプロジェクトにはまだ資料がありません。資料の追加・編集で「使うプロジェクト」を選んでください。" : "別のキーワードやグループで探してみてください。"}</p>
        ${cur && !q ? `<button class="btn" type="button" data-act="add">${icon("i-plus")}このプロジェクトに資料を追加</button>` : ""}</div>`;
    } else if (view === "card") {
      list.innerHTML = `<ul class="cards">` + shown.map((it, idx) => {
        const p = parse(it.target);
        return `<li class="card${idx === sel ? " sel" : ""}" data-id="${it.id}">
          <div class="c-top">${ficon(p, "lg")}<div class="c-tools">${manual ? gripBtn(it) : ""}${starBtn(it)}</div></div>
          <div class="r-main"><a class="r-name" ${linkAttrs(it, p)}>${esc(it.name || p.base)}</a>
          <div class="r-path" title="${esc(it.target)}">${esc(it.target)}</div>
          ${it.note ? `<div class="r-desc">${esc(it.note.split(/\r?\n/)[0])}</div>` : ""}
          <div class="r-meta">${metaHtml(it)}</div></div>
          ${idx === sel ? detailHtml(it, p) : actions(it, p)}</li>`;
      }).join("") + `</ul>`;
    } else {
      list.innerHTML = `<ul class="items">` + shown.map((it, idx) => {
        const p = parse(it.target);
        const meta = metaHtml(it);
        return `<li class="row${manual ? " manual" : ""}${idx === sel ? " sel" : ""}" data-id="${it.id}">
          ${manual ? gripBtn(it) : ""}
          ${ficon(p)}
          <div class="r-main">
            <div class="r-top"><a class="r-name" ${linkAttrs(it, p)}>${esc(it.name || p.base)}</a>${starBtn(it)}</div>
            <div class="r-path" title="${esc(it.target)}">${esc(it.target)}</div>
            ${it.note ? `<div class="r-desc">${esc(it.note.split(/\r?\n/)[0])}</div>` : ""}
            ${meta ? `<div class="r-meta">${meta}</div>` : ""}
          </div>
          ${actions(it, p)}${idx === sel ? detailHtml(it, p) : ""}</li>`;
      }).join("") + `</ul>`;
    }
  }
  const selectedId = () => (sel >= 0 && shown[sel] ? shown[sel].id : null);
  function renderKeep(id) {
    render();
    if (id) { const i = shown.findIndex((x) => x.id === id); if (i !== sel) { sel = i; render(); } }
  }
  const listEl = (id) => document.querySelector(`#list [data-id="${id}"]`);

  // ---------- actions ----------
  const byId = (id) => items.find((i) => i.id === id);
  const isLocalBlocked = (p) => p.kind === "file" && location.protocol !== "file:";
  function touch(it) { it.opens = (it.opens || 0) + 1; it.lastOpened = Date.now(); save(); const k = selectedId(); setTimeout(() => renderKeep(k), 60); }
  async function copyText(text) {
    try { await navigator.clipboard.writeText(text); return true; }
    catch {
      const ta = document.createElement("textarea"); ta.value = text; ta.style.position = "fixed"; ta.style.opacity = "0";
      document.body.appendChild(ta); ta.select();
      let ok = false; try { ok = document.execCommand("copy"); } catch {}
      ta.remove(); return ok;
    }
  }
  async function copyItem(it) {
    const ok = await copyText(clean(it.target));
    toast(ok ? "パスをコピーしました：" + clean(it.target) : "コピーできませんでした");
    if (ok) touch(it);
  }
  function openItem(it) {
    const p = parse(it.target);
    if (!p.href || isLocalBlocked(p)) { copyItem(it); return; }
    window.open(p.href, "_blank", "noopener");
    touch(it);
  }
  function toggleFav(it) {
    const k = selectedId();
    it.fav = !it.fav; save(); renderKeep(k);
    toast(it.fav ? `「${it.name}」をお気に入りに追加しました` : `「${it.name}」をお気に入りから外しました`);
  }
  let toastT;
  function toast(msg) {
    const t = $("toast"); t.querySelector(".msg").textContent = msg; t.classList.add("show");
    clearTimeout(toastT); toastT = setTimeout(() => t.classList.remove("show"), 2600);
  }

  // ---------- your own order ----------
  // Moves item `id` just before / after `targetId` in the global order (shared by every view and the quick-access tiles).
  function moveItem(id, targetId, after) {
    if (!id || id === targetId) return;
    const ids = items.slice().sort(byOrder).map((i) => i.id).filter((x) => x !== id);
    const at = ids.indexOf(targetId);
    if (at < 0) return;
    ids.splice(at + (after ? 1 : 0), 0, id);
    ids.forEach((x, n) => { byId(x).order = n; });
    save();
  }
  function nudge(id, dir) {
    if (!isManual()) { toast("並べ替えは、並び順を「自分で決めた順」にすると使えます"); return; }
    const i = shown.findIndex((x) => x.id === id);
    if (i < 0) return;
    if (dir === "top") { if (i === 0) return; moveItem(id, shown[0].id, false); }
    else {
      const j = i + (dir === "up" ? -1 : 1);
      if (j < 0 || j >= shown.length) return;
      moveItem(id, shown[j].id, dir === "down");
    }
    sel = -2; renderKeep(id);
    const el = listEl(id); if (el) el.scrollIntoView({ block: "nearest" });
  }

  // Drag by the ⋮⋮ handle (mouse and touch). Works in list, card and quick-access views.
  let drag = null;
  document.addEventListener("pointerdown", (e) => {
    const g = e.target.closest("[data-grip]");
    if (!g || e.button > 0) return;
    const el = g.closest("[data-id]");
    if (!el) return;
    e.preventDefault();
    hidePeek();
    drag = { id: el.dataset.id, el, root: el.parentElement, grid: el.parentElement.matches(".cards, .tiles"), target: null, after: false, keep: selectedId() };
    el.classList.add("dragging");
    document.body.classList.add("is-dragging");
    try { g.setPointerCapture(e.pointerId); } catch {}
  });
  document.addEventListener("pointermove", (e) => {
    if (!drag) return;
    const under = document.elementFromPoint(e.clientX, e.clientY);
    let t = under && under.closest("[data-id]");
    if (t && (t.parentElement !== drag.root || t === drag.el)) t = null;
    if (drag.target && drag.target !== t) drag.target.classList.remove("drop-before", "drop-after");
    if (t) {
      const r = t.getBoundingClientRect();
      const after = drag.grid ? e.clientX > r.left + r.width / 2 : e.clientY > r.top + r.height / 2;
      t.classList.toggle("drop-after", after);
      t.classList.toggle("drop-before", !after);
      drag.after = after;
    }
    drag.target = t;
    const edge = 70;
    if (e.clientY < edge) window.scrollBy(0, -14); else if (e.clientY > window.innerHeight - edge) window.scrollBy(0, 14);
  });
  function endDrag(commit) {
    if (!drag) return;
    const d = drag; drag = null;
    d.el.classList.remove("dragging");
    document.body.classList.remove("is-dragging");
    if (d.target) d.target.classList.remove("drop-before", "drop-after");
    if (commit && d.target) {
      moveItem(d.id, d.target.dataset.id, d.after);
      renderKeep(d.keep);
      toast("並び順を保存しました");
    }
  }
  document.addEventListener("pointerup", () => endDrag(true));
  document.addEventListener("pointercancel", () => endDrag(false));

  // ---------- project chips (add / edit dialogs) ----------
  const chipState = { a: new Set(), e: new Set() };
  function renderChips(k) {
    const set = chipState[k];
    const names = [...new Set([...projects.map((p) => p.name), ...set])];
    $(k + "-proj").innerHTML = names.map((n) => `<button type="button" class="chip" data-chip="${esc(n)}" aria-pressed="${set.has(n)}">${esc(n)}</button>`).join("") +
      `<input type="text" class="chip-new" data-chip-new placeholder="＋ 新しいプロジェクト名で Enter" maxlength="40" aria-label="新しいプロジェクト">`;
    $(k + "-proj-hint").textContent = set.size ? "― 選んだプロジェクトでだけ表示されます" : "― どれも選ばないと「共通」（すべてのプロジェクトに表示）";
  }
  ["a", "e"].forEach((k) => {
    $(k + "-proj").addEventListener("click", (e) => {
      const c = e.target.closest("[data-chip]"); if (!c) return;
      const n = c.dataset.chip, set = chipState[k];
      set.has(n) ? set.delete(n) : set.add(n);
      renderChips(k);
    });
    $(k + "-proj").addEventListener("keydown", (e) => {
      if (!e.target.matches("[data-chip-new]") || e.key !== "Enter") return;
      e.preventDefault();
      const n = e.target.value.trim(); if (!n) return;
      chipState[k].add(n); renderChips(k);
      $(k + "-proj").querySelector("[data-chip-new]").focus();
    });
    $(k + "-fav").addEventListener("click", function () { this.setAttribute("aria-pressed", this.getAttribute("aria-pressed") !== "true"); });
  });
  const favOn = (k) => $(k + "-fav").getAttribute("aria-pressed") === "true";

  // ---------- add dialog with live preview ----------
  function renderPreview() {
    const known = new Set(items.map((i) => keyOf(i.target)));
    const seen = new Set();
    const lines = $("a-text").value.split(/\r?\n/).filter((l) => l.trim() && !l.trim().startsWith("#")).slice(0, 50);
    let fresh = 0;
    $("a-preview").innerHTML = lines.map((l) => {
      const { name, target } = splitLine(l);
      const p = parse(target);
      const dup = known.has(keyOf(target)) || seen.has(keyOf(target));
      seen.add(keyOf(target));
      if (!dup) fresh++;
      return `<li>${ficon(p)}<div style="min-width:0"><div class="pn">${esc(name || stripExt(p.base))}</div><div class="pp">${esc(target)}</div></div>
        ${dup ? `<span class="dup">登録済み</span>` : p.kind === "unknown" ? `<span class="dup">形式不明</span>` : `<span class="ok">${esc(typeOf(p).label)}</span>`}</li>`;
    }).join("");
    $("a-ok").textContent = fresh > 1 ? `${fresh} 件を追加する` : "追加する";
    $("a-desc-wrap").hidden = lines.length !== 1;
  }
  function openAdd(prefill) {
    $("a-text").value = prefill || "";
    $("a-desc").value = "";
    $("a-group").value = filter.startsWith("g:") ? filter.slice(2) : "";
    chipState.a = new Set(cur && filter !== "__common" ? [cur] : []);
    renderChips("a");
    $("a-fav").setAttribute("aria-pressed", filter === "__fav");
    renderPreview();
    openDialog($("add"));
    $("a-text").focus();
  }
  $("a-text").addEventListener("input", renderPreview);
  $("a-text").addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); $("add").close("ok"); } });
  $("add").addEventListener("close", function () {
    if (this.returnValue !== "ok" || !$("a-text").value.trim()) return;
    const lines = $("a-text").value.split(/\r?\n/);
    const before = items.length;
    const n = addMany(lines, {
      group: $("a-group").value, desc: $("a-desc-wrap").hidden ? "" : $("a-desc").value.trim(),
      projects: [...chipState.a], fav: favOn("a")
    });
    if (n === 1) { const id = items[before].id; sel = -2; renderKeep(id); }   // show the new item's detail right away
  });

  // ---------- edit dialog ----------
  function openEdit(it) {
    editingId = it.id;
    const p = parse(it.target), t = typeOf(p);
    $("e-icon").outerHTML = ficon(p).replace('class="ficon ', 'id="e-icon" class="ficon ');
    $("e-sub").textContent = `${t.label} · ${it.opens || 0}回開いた` + (it.lastOpened ? ` · 最終 ${ago(it.lastOpened)}` : "");
    $("e-target").value = it.target; $("e-name").value = it.name; $("e-group").value = it.group;
    $("e-tags").value = (it.tags || []).join(" "); $("e-note").value = it.note;
    chipState.e = new Set(it.projects); renderChips("e");
    $("e-fav").setAttribute("aria-pressed", !!it.fav);
    openDialog($("edit"));
  }
  $("edit").addEventListener("close", function () {
    if (this.returnValue !== "ok") return;
    const it = byId(editingId), target = clean($("e-target").value);
    if (!it || !target) return;
    const projs = cleanProjects([...chipState.e]);
    projs.forEach((p) => ensureProject(p));
    Object.assign(it, {
      target, name: $("e-name").value.trim() || stripExt(parse(target).base), group: $("e-group").value.trim(),
      tags: $("e-tags").value.split(/[\s,、]+/).map((t) => t.replace(/^#/, "")).filter(Boolean), note: $("e-note").value.trim(),
      projects: projs, fav: favOn("e")
    });
    save(); renderKeep(it.id); toast("保存しました");
  });
  $("e-delete").addEventListener("click", function () {
    const it = byId(editingId);
    if (!it || !confirm(`「${it.name}」を削除しますか？`)) return;
    items = items.filter((i) => i !== it);
    save(); $("edit").close("cancel"); render(); toast("削除しました");
  });

  // ---------- project dialog ----------
  let editingProject = null;   // null = new
  function openProject(name) {
    editingProject = name || null;
    const P = name ? projects.find((p) => p.name === name) : null;
    $("p-title").textContent = P ? "プロジェクトを編集" : "プロジェクトを追加";
    $("p-name").value = P ? P.name : "";
    $("p-note").value = P ? P.note : "";
    $("p-delete").hidden = !P;
    $("p-err").hidden = true;
    openDialog($("proj"));
    $("p-name").focus();
  }
  $("proj-form").addEventListener("submit", function (e) {
    if (!e.submitter || e.submitter.value !== "ok") return;
    const n = $("p-name").value.trim();
    const err = !n ? "プロジェクト名を入力してください" : (n !== editingProject && hasProject(n)) ? "同じ名前のプロジェクトがすでにあります" : "";
    if (err) { e.preventDefault(); $("p-err").textContent = err; $("p-err").hidden = false; $("p-name").focus(); }
  });
  $("proj").addEventListener("close", function () {
    if (this.returnValue !== "ok") return;
    const n = $("p-name").value.trim(), note = $("p-note").value.trim();
    if (editingProject) {
      const P = projects.find((p) => p.name === editingProject);
      if (!P) return;
      if (n !== P.name) items.forEach((i) => { i.projects = i.projects.map((x) => (x === P.name ? n : x)); });
      P.name = n; P.note = note;
      toast("プロジェクトを保存しました");
    } else {
      projects.push({ name: n, note });
      toast(`プロジェクト「${n}」を作りました。資料の追加・編集で「使うプロジェクト」に選ぶと表示されます`);
    }
    cur = n; pref("project", cur); filter = "__all"; sel = -1;
    save(); render();
  });
  function removeProject(name, mode) {
    if (mode === "delete") items = items.filter((i) => !(i.projects.length === 1 && i.projects[0] === name));
    items.forEach((i) => { i.projects = i.projects.filter((x) => x !== name); });
    projects = projects.filter((p) => p.name !== name);
    if (cur === name) { cur = ""; pref("project", ""); }
    filter = "__all"; sel = -1;
    save(); render();
    toast(`プロジェクト「${name}」を削除しました`);
  }
  $("p-delete").addEventListener("click", function () {
    const name = editingProject; if (!name) return;
    const only = items.filter((i) => i.projects.length === 1 && i.projects[0] === name).length;
    if (!only) {
      if (!confirm(`プロジェクト「${name}」を削除しますか？（資料は消えません）`)) return;
      $("proj").close("cancel"); removeProject(name, "common"); return;
    }
    $("proj").close("cancel");
    $("pdel-sub").textContent = `「${name}」には、このプロジェクト専用の資料が ${only} 件あります。どうしますか？`;
    $("pdel-del").textContent = `専用の資料 ${only} 件も削除します（ほかのプロジェクトや共通の資料は残ります）。`;
    $("pdel").dataset.name = name;
    openDialog($("pdel"));
  });
  $("pdel").addEventListener("close", function () {
    if (this.returnValue === "common" || this.returnValue === "delete") removeProject(this.dataset.name, this.returnValue);
  });

  // ---------- events ----------
  $("btn-add").addEventListener("click", () => openAdd());
  $("btn-bulk").addEventListener("click", () => openAdd());
  $("projbar").addEventListener("click", function (e) {
    const t = e.target.closest("[data-proj],[data-proj-new],[data-proj-edit]"); if (!t) return;
    if (t.hasAttribute("data-proj-new")) return openProject(null);
    if (t.hasAttribute("data-proj-edit")) return openProject(cur);
    cur = t.dataset.proj; pref("project", cur); sel = -1;
    if (filter === "__only" || filter === "__common") filter = "__all";
    render();
  });
  document.querySelector(".main").addEventListener("click", function (e) {
    if (e.target.closest("[data-grip]")) return;
    const t = e.target.closest("[data-fav],[data-copy],[data-edit],[data-open],[data-folder],[data-act],[data-move]");
    if (!t) {
      // Clicking empty space on a row/card selects it and shows its description (click again to close).
      const li = e.target.closest("li[data-id]");
      if (!li || e.target.closest("[data-detail]")) return;
      const idx = shown.findIndex((i) => i.id === li.dataset.id);
      sel = idx === sel ? -1 : idx;
      render();
      return;
    }
    if (t.dataset.act === "add") return openAdd();
    if (t.dataset.act === "sample") return addSamples();
    if (t.dataset.fav) return toggleFav(byId(t.dataset.fav));
    if (t.dataset.move) return nudge(t.dataset.mid, t.dataset.move);
    if (t.dataset.copy) return copyItem(byId(t.dataset.copy));
    if (t.dataset.edit) return openEdit(byId(t.dataset.edit));
    if (t.dataset.folder && location.protocol !== "file:") {
      e.preventDefault();
      const it = byId(t.dataset.folder), dir = clean(it.target).replace(/[\\/][^\\/]*$/, "");
      copyText(dir).then((ok) => toast(ok ? "フォルダのパスをコピーしました：" + dir : "コピーできませんでした"));
      return;
    }
    if (t.dataset.open) {
      const it = byId(t.dataset.open), p = parse(it.target);
      if (!p.href || isLocalBlocked(p)) { e.preventDefault(); copyItem(it); return; }
      touch(it);
    }
  });
  document.querySelector(".side").addEventListener("click", function (e) {
    const b = e.target.closest("button[data-f]"); if (!b) return;
    filter = b.dataset.f; sel = -1; pref("group", filter); render();
  });
  document.querySelector(".seg").addEventListener("click", function (e) {
    const b = e.target.closest("button[data-view]"); if (!b) return;
    view = b.dataset.view; pref("view", view); render();
  });
  $("search").addEventListener("input", () => { sel = $("search").value.trim() ? 0 : -1; render(); });
  $("sort").addEventListener("change", () => { pref("sort", $("sort").value); const k = selectedId(); renderKeep(k); });

  document.addEventListener("keydown", function (e) {
    if (drag && e.key === "Escape") { endDrag(false); return; }
    if (document.querySelector("dialog[open]")) return;
    const ae = document.activeElement;
    const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(ae.tagName);
    const plain = !e.ctrlKey && !e.metaKey && !e.altKey;
    if (e.key === "/" && !typing) { e.preventDefault(); $("search").focus(); $("search").select(); return; }
    if ((e.key === "n" || e.key === "N") && !typing && plain) { e.preventDefault(); openAdd(); return; }
    if (typing && ae !== $("search")) return;
    const cur0 = sel >= 0 && shown[sel] ? shown[sel] : null;
    if ((e.key === "ArrowDown" || e.key === "ArrowUp") && e.altKey && cur0) {
      e.preventDefault(); nudge(cur0.id, e.key === "ArrowUp" ? "up" : "down");
    } else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      if (!shown.length) return;
      e.preventDefault();
      sel = e.key === "ArrowDown" ? Math.min(shown.length - 1, sel + 1) : Math.max(0, sel - 1);
      render();
      const el = listEl(shown[sel].id); if (el) el.scrollIntoView({ block: "nearest" });
    } else if (e.key === "Enter" && cur0) {
      e.preventDefault(); openItem(cur0);
    } else if ((e.key === "c" || e.key === "C") && !typing && plain && cur0) {
      e.preventDefault(); copyItem(cur0);
    } else if ((e.key === "f" || e.key === "F") && !typing && plain && cur0) {
      e.preventDefault(); toggleFav(cur0);
    } else if (e.key === "Escape" && ae === $("search")) {
      $("search").value = ""; sel = -1; render(); $("search").blur();
    } else if (e.key === "Escape" && sel >= 0) {
      sel = -1; render();
    }
  });
  // Paste a path anywhere on the page (outside inputs) → add dialog, prefilled.
  document.addEventListener("paste", function (e) {
    if (document.querySelector("dialog[open]") || /^(INPUT|TEXTAREA)$/.test(document.activeElement.tagName)) return;
    const t = (e.clipboardData || window.clipboardData).getData("text");
    if (t && t.trim()) { e.preventDefault(); openAdd(t.trim()); }
  });
  // Drop a link (from the address bar, Outlook, etc.) anywhere.
  document.addEventListener("dragover", (e) => e.preventDefault());
  document.addEventListener("drop", function (e) {
    e.preventDefault();
    const dt = e.dataTransfer;
    const uri = dt.getData("text/uri-list") || dt.getData("text/plain");
    if (uri) { openAdd(uri.trim()); return; }
    if (dt.files && dt.files.length) toast("ファイルの場所はブラウザから取得できません。右クリック →「パスのコピー」で取得して貼り付けてください");
  });

  // Quick-access tiles: hover (or keyboard focus) shows a small card with the description.
  let peekT;
  function showPeek(tile) {
    if (drag) return;
    const it = byId(tile.dataset.peek); if (!it) return;
    const p = parse(it.target), pk = $("peek");
    pk.innerHTML = `<div class="pk-head">${ficon(p)}<div style="min-width:0"><div class="pk-name">${esc(it.name || p.base)}</div><div class="pk-type">${esc(typeOf(p).label)}${it.group ? " · " + esc(it.group) : ""}${it.projects.length ? " · " + esc(it.projects.join("、")) : ""}</div></div></div>
      <p class="pk-desc${it.note ? "" : " none"}">${it.note ? esc(it.note) : "説明はまだありません"}</p>
      <div class="pk-path">${esc(it.target)}</div>`;
    const r = tile.getBoundingClientRect();
    const w = Math.min(300, window.innerWidth - 32);
    pk.style.left = Math.max(16, Math.min(r.left, window.innerWidth - w - 16)) + "px";
    pk.style.top = "0px";
    pk.classList.add("show");
    const h = pk.offsetHeight;
    pk.style.top = (r.bottom + 8 + h < window.innerHeight ? r.bottom + 8 : Math.max(8, r.top - h - 8)) + "px";
  }
  function hidePeek() { clearTimeout(peekT); $("peek").classList.remove("show"); }
  $("tiles").addEventListener("mouseover", (e) => {
    const t = e.target.closest("[data-peek]"); if (!t) return;
    clearTimeout(peekT); peekT = setTimeout(() => showPeek(t), 250);
  });
  $("tiles").addEventListener("mouseout", (e) => {
    const from = e.target.closest("[data-peek]");
    const to = e.relatedTarget && e.relatedTarget.closest ? e.relatedTarget.closest("[data-peek]") : null;
    if (from !== to) hidePeek();
  });
  $("tiles").addEventListener("focusin", (e) => { const t = e.target.closest("[data-peek]"); if (t && !e.target.closest(".tile-tools")) showPeek(t); });
  $("tiles").addEventListener("focusout", hidePeek);
  window.addEventListener("scroll", hidePeek, { passive: true });

  // ---------- import / export ----------
  function download(text, filename, type) {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([text], { type }));
    a.download = filename;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
  function stamp() {
    const d = new Date(), z = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${z(d.getMonth() + 1)}-${z(d.getDate())} ${z(d.getHours())}:${z(d.getMinutes())}`;
  }
  $("btn-export").addEventListener("click", () => openDialog($("export")));
  $("export").addEventListener("close", function () {
    const ordered = items.slice().sort(byOrder);
    if (this.returnValue === "json") {
      download(JSON.stringify({ app: "shiryo-hub", version: 2, exported: new Date().toISOString(), projects, items: ordered }, null, 2),
        "shiryo-hub-" + stamp().slice(0, 10) + ".json", "application/json");
      toast(`${items.length} 件をバックアップしました`);
    } else if (this.returnValue === "preset") {
      const list = ordered.map((i) => {
        const o = { name: i.name, target: i.target };
        if (i.projects.length) o.projects = i.projects;
        if (i.group) o.group = i.group;
        if ((i.tags || []).length) o.tags = i.tags;
        if (i.note) o.note = i.note;
        if (i.fav) o.fav = true;
        return o;
      });
      const text = `// 資料ハブ 配布用データ（${stamp()} に書き出し）
// このファイルを資料ハブのフォルダの hub-data.js と差し替えて配布してください。
// 内容を変えて配り直すときは version を変えてください（変えないと追加分が反映されません）。
window.HUB_PRESET = {
  version: ${JSON.stringify(stamp())},
  projects: [
${projects.map((p) => "    " + JSON.stringify(p)).join(",\n")}
  ],
  items: [
${list.map((i) => "    " + JSON.stringify(i)).join(",\n")}
  ]
};
`;
      download("\ufeff" + text, "hub-data.js", "text/javascript");
      toast(`${list.length} 件を配布用に書き出しました（hub-data.js）`);
    }
  });
  // Shared by backup import and hub-data.js: add projects and items that are not registered yet.
  function mergeData(projList, arr, keepStats) {
    (Array.isArray(projList) ? projList : []).forEach((p) => {
      if (typeof p === "string") ensureProject(p);
      else if (p && p.name) { const n = ensureProject(p.name, String(p.note || "")); const P = projects.find((x) => x.name === n); if (P && !P.note && p.note) P.note = String(p.note); }
    });
    const known = new Set(items.map((i) => keyOf(i.target)));
    let n = 0;
    for (const r of arr) {
      if (!r || !r.target || known.has(keyOf(r.target))) continue;
      known.add(keyOf(r.target));
      const projs = cleanProjects(r.projects);
      projs.forEach((p) => ensureProject(p));
      const it = makeItem(r.target, Object.assign({
        group: String(r.group || ""), note: String(r.note || ""), tags: Array.isArray(r.tags) ? r.tags.map(String) : [],
        projects: projs, fav: !!r.fav
      }, keepStats ? { opens: +r.opens || 0, lastOpened: +r.lastOpened || 0, created: +r.created || Date.now() } : {}));
      if (r.name) it.name = String(r.name);
      items.push(it); n++;
    }
    return n;
  }
  $("btn-import").addEventListener("click", () => $("import-file").click());
  $("import-file").addEventListener("change", async function () {
    const f = this.files[0]; this.value = "";
    if (!f) return;
    try {
      const data = JSON.parse(await f.text());
      const arr = Array.isArray(data) ? data : data.items;
      if (!Array.isArray(arr)) throw new Error();
      const sorted = arr.slice().sort((a, b) => (a && typeof a.order === "number" ? a.order : 0) - (b && typeof b.order === "number" ? b.order : 0));
      const n = mergeData(Array.isArray(data) ? [] : data.projects, sorted, true);
      save(); render(); toast(`${n} 件読み込みました（重複はスキップ）`);
    } catch { toast("読み込めませんでした。書き出したJSONファイルを選んでください"); }
  });

  function addSamples() {
    ensureProject("A社サイトリニューアル", "2027年3月公開予定のコーポレートサイト刷新。\n要件定義・デザイン・進行管理の資料をまとめています。");
    ensureProject("採用2027", "新卒採用の選考資料と面接日程。");
    const s = [
      ["社内ポータル", "https://example.com/portal", "", [], [], true, 15, "申請・お知らせ・各種マニュアルの入口。"],
      ["見積書テンプレート", "C:\\Users\\you\\Documents\\テンプレート\\見積書.xlsx", "テンプレ", ["見積"], [], true, 12, "見積を作るときの最新ひな形。\nコピーしてから使い、元ファイルは上書きしないこと。"],
      ["就業規則", "C:\\Users\\you\\Documents\\社内規程\\就業規則.pdf", "社内規程", [], [], false, 2, "2026年4月改定版。休暇・勤怠の確認はここ。"],
      ["要件定義書", "\\\\fileserver\\共有\\案件\\A社\\要件定義書_v3.docx", "設計", [], ["A社サイトリニューアル"], true, 9, "最新は v3。変更点は末尾の改訂履歴を参照。"],
      ["進行管理表", "\\\\fileserver\\共有\\案件\\A社\\進行管理.xlsx", "進行", [], ["A社サイトリニューアル"], false, 7, "毎週月曜の定例前に更新。"],
      ["A社 案件フォルダ", "\\\\fileserver\\共有\\案件\\A社\\", "", [], ["A社サイトリニューアル"], false, 5, ""],
      ["面接評価シート", "\\\\fileserver\\共有\\人事\\採用2027\\面接評価シート.xlsx", "選考", [], ["採用2027"], true, 4, "面接官は面接後24時間以内に記入。"],
      ["会社説明会資料", "\\\\fileserver\\共有\\人事\\採用2027\\会社説明会.pptx", "広報", [], ["採用2027"], false, 3, ""]
    ];
    s.forEach(([name, target, group, tags, projs, fav, opens, note], i) =>
      items.push(makeItem(target, { name, group, tags, projects: projs, fav, opens, note, lastOpened: Date.now() - i * 5400e3 })));
    save(); render(); toast("サンプルを入れました。上の PROJECT でプロジェクトを切り替えてみてください");
  }

  // 配布用データ（hub-data.js）の取り込み。version が変わったときだけ、未登録のものを追加する。
  (function applyPreset() {
    const P = window.HUB_PRESET;
    if (!P || ((!Array.isArray(P.items) || !P.items.length) && (!Array.isArray(P.projects) || !P.projects.length))) return;
    const ver = String(P.version || "1");
    if (pref("preset") === ver) return;
    const before = projects.length;
    const n = mergeData(P.projects, Array.isArray(P.items) ? P.items : [], false);
    pref("preset", ver);
    if (n || projects.length !== before) {
      save();
      setTimeout(() => toast(`配布データから ${n} 件の資料を登録しました`), 300);
    }
  })();

  if (location.protocol !== "file:") $("web-notice").hidden = false;
  render();
})();
