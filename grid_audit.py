#!/usr/bin/env python3
import os, glob, json, shutil, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE = "/home/cameronlgreen/cockatoo_project/dataset/train"
SPECIES = ["cockatoo", "galah", "pigeon", "rosella", "king_parrot", "lorikeet", "kookaburra", "magpie"]

HTML = """<!DOCTYPE html><html><head><meta charset="utf-8"><title>16-Grid Dataset Audit</title>
<style>
*{box-sizing:border-box}
body{font-family:sans-serif;background:#111;color:#eee;margin:12px}
.bar{display:flex;gap:10px;align-items:center;justify-content:space-between;background:#222;padding:10px 14px;border-radius:8px;margin-bottom:10px;flex-wrap:wrap}
select,button{padding:7px 12px;font-size:14px;border-radius:6px;border:1px solid #444;background:#333;color:#fff;cursor:pointer}
button.primary{background:#16a34a;border:none;font-weight:bold}
button.mode-del{background:#dc2626;border:none;font-weight:bold}
button.mode-mv{background:#2563eb;border:none;font-weight:bold}
.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}
.cell{position:relative;background:#1d1d1d;border:2px solid #333;border-radius:6px;overflow:hidden;cursor:pointer;transition:opacity .15s,border-color .15s}
.cell:hover{border-color:#f59e0b}
.cell.gone{opacity:0.18;pointer-events:none;border-color:#dc2626}
.cell img{width:100%;height:145px;object-fit:contain;background:#000;display:block}
.tag{position:absolute;top:4px;left:4px;background:rgba(0,0,0,.78);color:#4ee8;font-size:11px;font-weight:bold;padding:2px 6px;border-radius:4px}
.fn{font-size:10px;color:#aaa;padding:3px 6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
</style></head><body>
<div class="bar">
  <div style="display:flex;gap:8px;align-items:center">
    <strong>Folder:</strong>
    <select id="sp" onchange="load(0)">
      <option value="ALL">ALL SPECIES (Unaugmented)</option>
      <option value="cockatoo">cockatoo</option>
      <option value="galah">galah</option>
      <option value="pigeon">pigeon</option>
      <option value="rosella">rosella</option>
      <option value="king_parrot">king_parrot</option>
      <option value="lorikeet">lorikeet</option>
      <option value="kookaburra">kookaburra</option>
      <option value="magpie">magpie</option>
    </select>
    <span id="info" style="color:#aaa;font-size:13px"></span>
  </div>
  <div style="display:flex;gap:8px;align-items:center">
    <span>Click action:</span>
    <select id="actMode" onchange="styleMode()">
      <option value="d">🗑️ Discard Photo</option>
      <option value="cockatoo">→ Move to COCKATOO</option>
      <option value="galah">→ Move to GALAH</option>
      <option value="pigeon">→ Move to PIGEON</option>
      <option value="rosella">→ Move to ROSELLA</option>
      <option value="king_parrot">→ Move to KING_PARROT</option>
      <option value="lorikeet">→ Move to LORIKEET</option>
      <option value="kookaburra">→ Move to KOOKABURRA</option>
      <option value="magpie">→ Move to MAGPIE</option>
    </select>
    <button onclick="prev()">◀ Prev 16</button>
    <button class="primary" onclick="next()">Next 16 (Space / →) ▶</button>
  </div>
</div>
<div class="grid" id="grid"></div>
<script>
let L = [], page = 0;
const PAGE_SIZE = 16;

async function load(p){
  const sp = document.getElementById("sp").value;
  L = await (await fetch("/list?sp=" + encodeURIComponent(sp))).json();
  page = p; render();
}
function render(){
  const g = document.getElementById("grid");
  const start = page * PAGE_SIZE;
  const slice = L.slice(start, start + PAGE_SIZE);
  const totalPages = Math.max(1, Math.ceil(L.length / PAGE_SIZE));
  document.getElementById("info").textContent = `Page ${page + 1} of ${totalPages} (${L.length} unaugmented photos)`;
  g.innerHTML = slice.map((x, idx) => `
    <div class="cell" id="c_${idx}" onclick="clickCell(${idx}, '${x.f}')">
      <span class="tag">${x.sp.toUpperCase()}</span>
      <img src="/img?f=${encodeURIComponent(x.f)}">
      <div class="fn">${x.f.split('/')[1]}</div>
    </div>`).join("");
}
async function clickCell(idx, f){
  const el = document.getElementById("c_" + idx);
  if(!el || el.classList.contains("gone")) return;
  el.classList.add("gone");
  const mode = document.getElementById("actMode").value;
  const payload = mode === "d" ? {f, a: "d", d: ""} : {f, a: "m", d: mode};
  await fetch("/act", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(payload)});
}
function next(){ if((page + 1) * PAGE_SIZE < L.length){ page++; render(); } }
function prev(){ if(page > 0){ page--; render(); } }
document.addEventListener("keydown", e => {
  if(e.key === "ArrowRight" || e.key === " ") { e.preventDefault(); next(); }
  else if(e.key === "ArrowLeft") prev();
});
load(0);
</script></body></html>"""

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        if u.path == "/":
            self.send_response(200); self.send_header("Content-Type","text/html"); self.end_headers()
            self.wfile.write(HTML.encode())
        elif u.path == "/list":
            sp_filter = urllib.parse.parse_qs(u.query).get("sp", ["ALL"])[0]
            targets = SPECIES if sp_filter == "ALL" else [sp_filter]
            out = []
            for sp in targets:
                for p in sorted(glob.glob(f"{BASE}/{sp}/*.jpg")):
                    bn = os.path.basename(p)
                    if not bn.startswith("aug_"):
                        out.append({"f": f"{sp}/{bn}", "sp": sp})
            self.send_response(200); self.send_header("Content-Type","application/json"); self.end_headers()
            self.wfile.write(json.dumps(out).encode())
        elif u.path == "/img":
            rel = urllib.parse.parse_qs(u.query).get("f", [""])[0]
            fp = os.path.normpath(os.path.join(BASE, rel))
            if fp.startswith(BASE + os.sep) and os.path.isfile(fp):
                self.send_response(200); self.send_header("Content-Type","image/jpeg"); self.end_headers()
                with open(fp, "rb") as f: self.wfile.write(f.read())
            else:
                self.send_error(404)
    def do_POST(self):
        if self.path == "/act":
            d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            fp = os.path.normpath(os.path.join(BASE, d["f"]))
            if fp.startswith(BASE + os.sep) and os.path.isfile(fp):
                if d["a"] == "d":
                    os.remove(fp)
                elif d["a"] == "m" and d["d"] in SPECIES:
                    os.makedirs(f"{BASE}/{d['d']}", exist_ok=True)
                    shutil.move(fp, f"{BASE}/{d['d']}/{os.path.basename(fp)}")
            self.send_response(200); self.send_header("Content-Type","application/json"); self.end_headers()
            self.wfile.write(b'{"ok":1}')

print("READY_8084", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8084), H).serve_forever()
