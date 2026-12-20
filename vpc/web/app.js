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
function notice(message = "") {
    el("notice").textContent = message;
    el("notice").hidden = !message;
}
function status() {
    el("state").textContent = held ? "外部変更あり" : dirty() ? "未保存" : "保存済み";
    el("state").classList.toggle("dirty", held || dirty());
    btn("undo").disabled = !strokes.length || busy;
    btn("redo").disabled = !future.length || busy;
    btn("save").disabled = (!dirty() && !held) || busy;
    btn("saveAs").disabled = palette.disabled = busy;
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
    el("count").textContent = ids.length + " 色";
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
        b.textContent = item.name + (item.visible ? "" : "（非表示）");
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
        palette.replaceChildren(new Option("作品の配色", ""), ...data.palettes.map(p => new Option(p, p)));
        naming.close();
        conflict.close();
        notice();
        draw(data);
    }
    catch (e) {
        if (naming.open)
            el("nameError").textContent = String(e);
        else
            notice(String(e));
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
            notice(String(e));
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
el("form").onsubmit = e => { e.preventDefault(); void commit("saveAs", newName.value); };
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
        notice(String(e));
    }
    finally {
        polling = false;
    }
}, 900);
void commit("load");
export {};
