const el = (id) => document.getElementById(id);
const btn = (id) => el(id);
const art = el("art"), mini = el("mini");
const palette = el("palette"), viewport = el("viewport");
const conflict = el("conflict"), naming = el("naming");
const newName = el("newName");
let doc, ink = "", layer = 0, zoom = 0, scale = 1, grid = true, erase = false;
let strokes = [], future = [], stroke = [];
let busy = false, held = false, polling = false, previewId = 0;
const dirty = () => !!(strokes.length || stroke.length || palette.value);
let language = navigator.language.toLowerCase().startsWith("ja") ? "ja" : "en";
try {
    const saved = sessionStorage.getItem("vpc.language");
    if (saved === "ja" || saved === "en")
        language = saved;
}
catch { /* Storage may be unavailable in private browsing. */ }
const tr = (ja, en) => language === "ja" ? ja : en;
const labels = Array.from(document.querySelectorAll("[data-en],[data-title],[data-label]"), node => ({
    node, text: node.textContent, title: node.title, label: node.getAttribute("aria-label")
}));
const paletteLabel = () => tr("作品の配色", "Original palette");
const colorCount = (n) => tr(n + " 色", n + (n === 1 ? " color" : " colors"));
const layerName = (item) => item.name + (item.visible ? "" : tr("（非表示）", " (hidden)"));
function translate() {
    document.documentElement.lang = language;
    for (const { node, text, title, label } of labels) {
        if (node.dataset.en)
            node.textContent = tr(text ?? "", node.dataset.en);
        if (node.dataset.title)
            node.title = tr(title, node.dataset.title);
        if (node.dataset.label)
            node.setAttribute("aria-label", tr(label ?? "", node.dataset.label));
    }
    for (const id of ["ja", "en"])
        btn(id).setAttribute("aria-pressed", String(id === language));
    if (doc) {
        palette.options[0].text = paletteLabel();
        el("count").textContent = colorCount(Object.keys(doc.colors).length);
        el("layers").querySelectorAll("button").forEach((b, i) => b.textContent = layerName(doc.layers[doc.layers.length - 1 - i]));
    }
    else
        el("scale").textContent = tr("自動", "Auto");
    status();
    notice(lastError);
}
function selectLanguage(value) {
    language = value;
    try {
        sessionStorage.setItem("vpc.language", language);
    }
    catch { /* Keep the in-memory choice. */ }
    translate();
}
btn("ja").onclick = () => selectLanguage("ja");
btn("en").onclick = () => selectLanguage("en");
const filenameError = () => tr("ファイル名を入力し、末尾に .pasc を付けてください。", "Enter a file name ending in .pasc.");
function errorMessage(error) {
    const message = error instanceof Error ? error.message : String(error);
    switch (message) {
        case "Expected a new sibling .pasc filename": return filenameError();
        case "Destination already exists or is outside the folder":
            return tr("同じフォルダー内で、既存のファイルと異なる名前を指定してください。", "Choose an unused file name in the same folder.");
        case "Unknown or incompatible palette": return tr("このパレットは使用できません。", "This palette is unavailable or incompatible.");
        case "Invalid pixel coordinate or color": return tr("画素の座標または色が無効です。", message);
        case "Failed to fetch": return tr("Studioに接続できません。起動中か確認してください。", "Cannot reach Studio. Check that it is running.");
        case "Request too large": return tr("編集データが大きすぎます。", "The edit is too large.");
        case "Session changed. Reload or save a copy.":
        case "Source or palette changed. Reload or save a copy.":
        case "The source path changed.":
        case "File changed during load. Please reload.":
            return tr("作品またはパレットが変更されました。再読込するか、別名で保存してください。", message);
        default: return tr("処理できませんでした。詳細: ", "Operation failed: ") + message;
    }
}
let lastError;
function notice(error) {
    lastError = error;
    const message = error ? errorMessage(error) : "";
    el("notice").textContent = message;
    el("notice").hidden = !message;
}
function status() {
    el("state").textContent = !doc ? tr("読込中", "Loading") : held ? tr("外部変更あり", "Changed externally") : dirty() ? tr("未保存", "Unsaved") : tr("保存済み", "Saved");
    el("state").classList.toggle("dirty", held || dirty());
    btn("undo").disabled = !strokes.length || busy;
    btn("redo").disabled = !future.length || busy;
    btn("save").disabled = (!dirty() && !held) || busy;
    btn("saveAs").disabled = palette.disabled = busy || !doc;
}
async function request(action, name) {
    const payload = { action, revision: doc?.revision, name, palette: palette.value,
        points: ["load", "poll"].includes(action) ? undefined : strokes.flat() };
    const response = await fetch("api", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload) });
    const data = await response.json();
    if (!response.ok) {
        if (response.status === 409 && action !== "saveAs" && !naming.open)
            showConflict();
        throw Error(data.error);
    }
    return data;
}
function layout() {
    if (!doc)
        return;
    const fit = Math.min((viewport.clientWidth - 48) / doc.width, (viewport.clientHeight - 48) / doc.height);
    scale = zoom || Math.max(.02, fit < 1 ? fit : Math.floor(fit));
    art.style.width = doc.width * scale + "px";
    art.style.height = doc.height * scale + "px";
    el("surface").style.setProperty("--step", scale + "px");
    el("surface").classList.toggle("grid", grid && scale >= 6);
    el("scale").textContent = Number(scale.toFixed(2)) + "×";
}
function tools() {
    btn("pen").setAttribute("aria-pressed", String(!erase));
    btn("erase").setAttribute("aria-pressed", String(erase));
    el("colors").querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.id === ink)));
    el("chip").style.setProperty("--color", doc.colors[ink]);
    el("hex").textContent = doc.colors[ink];
    el("inkId").textContent = "ID " + ink;
}
function draw(data) {
    doc = data;
    const rgba = Uint8ClampedArray.from(atob(doc.rgba), c => c.charCodeAt(0));
    const pixels = new ImageData(rgba, doc.width, doc.height);
    for (const target of [art, mini]) {
        target.width = doc.width;
        target.height = doc.height;
        target.getContext("2d").putImageData(pixels, 0, 0);
    }
    el("file").textContent = doc.name;
    document.title = doc.name + " · VOLC Pixel Code";
    el("dimensions").textContent = doc.width + " × " + doc.height + " px";
    const ids = Object.keys(doc.colors);
    const transparent = ids.find(id => doc.colors[id].length === 9 && doc.colors[id].endsWith("00"));
    btn("erase").disabled = transparent === undefined;
    if (!doc.colors[ink])
        ink = ids.find(id => id !== transparent) ?? ids[0];
    el("count").textContent = colorCount(ids.length);
    el("colors").replaceChildren(...ids.map(id => {
        const b = document.createElement("button");
        b.dataset.id = id;
        b.title = "ID " + id + " · " + doc.colors[id];
        b.setAttribute("aria-label", b.title);
        b.style.setProperty("--color", doc.colors[id]);
        b.onclick = () => { ink = id; erase = false; tools(); };
        return b;
    }));
    if (!doc.layers[layer]?.visible)
        layer = doc.layers.findIndex(item => item.visible);
    el("layerCount").textContent = String(doc.layers.length);
    el("layers").replaceChildren(...doc.layers.map((item, index) => {
        const b = document.createElement("button");
        b.textContent = layerName(item);
        b.disabled = !item.visible;
        b.setAttribute("aria-pressed", String(layer === index));
        b.onclick = () => { layer = index; draw(doc); };
        return b;
    }).reverse());
    tools();
    layout();
    status();
}
async function commit(action, name) {
    if (busy)
        return;
    busy = true;
    previewId++;
    status();
    try {
        const data = await request(action, name);
        held = false;
        strokes = [];
        future = [];
        stroke = [];
        erase = false;
        palette.replaceChildren(new Option(paletteLabel(), ""), ...data.palettes.map(p => new Option(p, p)));
        naming.close();
        conflict.close();
        notice();
        draw(data);
    }
    catch (e) {
        if (naming.open)
            el("nameError").textContent = errorMessage(e);
        else
            notice(e);
    }
    finally {
        busy = false;
        status();
    }
}
async function preview() {
    const id = ++previewId;
    status();
    try {
        const data = await request("preview");
        if (id === previewId) {
            notice();
            draw(data);
        }
    }
    catch (e) {
        if (id === previewId) {
            palette.value = doc.palette;
            notice(e);
            draw(doc);
        }
    }
}
function showConflict() {
    if (!conflict.open && !naming.open)
        conflict.showModal();
}
function saveAs() {
    conflict.close();
    newName.value = doc.name.replace(/\.pasc$/i, "") + "-copy.pasc";
    el("nameError").textContent = "";
    naming.showModal();
    newName.select();
}
function coords(e) {
    const box = art.getBoundingClientRect();
    return [Math.floor((e.clientX - box.left) * doc.width / box.width),
        Math.floor((e.clientY - box.top) * doc.height / box.height)];
}
function point(e) {
    const [x, y] = coords(e);
    if (x < 0 || x >= doc.width || y < 0 || y >= doc.height)
        return;
    el("coords").textContent = "X " + x + "  Y " + y;
    if (!art.hasPointerCapture(e.pointerId) || busy || layer < 0)
        return;
    const id = erase ? Object.keys(doc.colors).find(i => doc.colors[i].length === 9 && doc.colors[i].endsWith("00")) : ink;
    if (id === undefined)
        return;
    const last = stroke.at(-1), x0 = last?.[1] ?? x, y0 = last?.[2] ?? y;
    const steps = Math.max(Math.abs(x - x0), Math.abs(y - y0)) || 1;
    const ctx = art.getContext("2d");
    for (let i = 1; i <= steps; i++) {
        const px = Math.round(x0 + (x - x0) * i / steps), py = Math.round(y0 + (y - y0) * i / steps);
        if (last && px === x0 && py === y0)
            continue;
        stroke.push([layer, px, py, id]);
        ctx.clearRect(px, py, 1, 1);
        ctx.fillStyle = doc.colors[id];
        ctx.fillRect(px, py, 1, 1);
    }
}
art.onpointerdown = e => {
    if (!doc || busy || e.button !== 0 || !e.isPrimary || layer < 0)
        return;
    previewId++;
    art.setPointerCapture(e.pointerId);
    point(e);
};
art.onpointermove = e => { if (doc)
    point(e); };
art.onlostpointercapture = () => {
    if (!stroke.length)
        return;
    strokes.push(stroke);
    stroke = [];
    future = [];
    void preview();
};
btn("pen").onclick = () => { erase = false; tools(); };
btn("erase").onclick = () => { erase = true; tools(); };
btn("grid").onclick = () => { grid = !grid; btn("grid").setAttribute("aria-pressed", String(grid)); layout(); };
btn("less").onclick = () => { zoom = Math.max(.02, scale > 1 ? Math.floor(scale / 1.25) : scale / 1.25); layout(); };
btn("more").onclick = () => { zoom = Math.min(256, scale >= 1 ? Math.ceil(scale * 1.25) : scale * 1.25); layout(); };
btn("scale").onclick = () => { zoom = 0; layout(); };
btn("undo").onclick = () => { if (strokes.length) {
    future.push(strokes.pop());
    void preview();
} };
btn("redo").onclick = () => { if (future.length) {
    strokes.push(future.pop());
    void preview();
} };
btn("save").onclick = () => { if (held)
    showConflict();
else
    void commit("save"); };
btn("saveAs").onclick = saveAs;
btn("copy").onclick = () => { held = true; saveAs(); };
btn("reload").onclick = () => { conflict.close(); void commit("load"); };
btn("hold").onclick = () => { held = true; conflict.close(); status(); };
conflict.oncancel = () => { held = true; status(); };
btn("cancel").onclick = () => { naming.close(); status(); };
el("form").onsubmit = e => {
    e.preventDefault();
    if (!newName.validity.valid) {
        el("nameError").textContent = filenameError();
        newName.focus();
        return;
    }
    void commit("saveAs", newName.value);
};
palette.onchange = () => void preview();
new ResizeObserver(layout).observe(viewport);
window.onbeforeunload = e => { if (dirty())
    e.preventDefault(); };
window.onkeydown = e => {
    if (!doc || conflict.open || naming.open || e.target === palette || stroke.length)
        return;
    const keys = e.ctrlKey || e.metaKey ? { z: e.shiftKey ? "redo" : "undo", y: "redo", s: "save" } : { b: "pen", e: "erase" };
    const action = keys[e.key.toLowerCase()];
    if (action) {
        e.preventDefault();
        btn(action).click();
    }
};
setInterval(async () => {
    if (!doc || busy || polling || held || naming.open || conflict.open || stroke.length)
        return;
    polling = true;
    const revision = doc.revision;
    try {
        const { changed } = await request("poll");
        if (!changed || busy || revision !== doc.revision || naming.open || stroke.length)
            return;
        if (dirty())
            showConflict();
        else
            await commit("load");
    }
    catch (e) {
        notice(e);
    }
    finally {
        polling = false;
    }
}, 900);
translate();
void commit("load");
export {};
