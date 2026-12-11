#!/usr/bin/env python3
import os, glob, json
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

BASE = "/home/cameronlgreen/cockatoo_project/detector_dataset"
IMG_DIR = os.path.join(BASE, "images")
LBL_DIR = os.path.join(BASE, "labels")
CLASSES = ["cockatoo", "galah", "pigeon", "rosella", "king_parrot", "lorikeet"]

HTML = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>Feeder Detector Labeler</title>
<style>
  body { font-family: sans-serif; background: #1e1e1e; color: #eee; margin: 16px; }
  .bar { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; margin-bottom: 12px; }
  button, select { padding: 8px 12px; font-size: 14px; cursor: pointer; }
  #wrap { position: relative; display: inline-block; border: 2px solid #555; }
  canvas { display: block; cursor: crosshair; }
  .box-item { display: inline-block; background: #333; padding: 4px 8px; margin: 4px; border-radius: 4px; }
</style>
</head>
<body>
<div class="bar">
  <button onclick="prev()">◀ Prev</button>
  <span id="counter">0 / 0</span>
  <button onclick="next()">Next ▶</button>
  <button onclick="nextEmpty()">Next Empty (0 boxes)</button>
  <label>New Box Species:
    <select id="clsSel"></select>
  </label>
  <button onclick="clearBoxes()" style="background:#722;color:#fff;">Clear Boxes</button>
  <button onclick="saveLabels()" style="background:#272;color:#fff;font-weight:bold;">Save (S)</button>
  <span id="status" style="color:#8f8;"></span>
</div>
<div id="boxList" style="margin-bottom:8px;"></div>
<div id="wrap"><canvas id="cv"></canvas></div>

<script>
const CLASSES = """ + json.dumps(CLASSES) + """;
const COLORS = ["#00ffff", "#ff66cc", "#cccccc", "#ff3333", "#00ff44", "#ffaa00"];
let files = [], idx = 0, boxes = [], img = new Image(), dragging = false, sx = 0, sy = 0, cx = 0, cy = 0;

const sel = document.getElementById("clsSel");
CLASSES.forEach((c, i) => {
  const o = document.createElement("option");
  o.value = i; o.textContent = `${i}: ${c}`;
  if (c === "rosella") o.selected = true;
  sel.appendChild(o);
});

const cv = document.getElementById("cv"), ctx = cv.getContext("2d");

fetch("/list").then(r => r.json()).then(d => { files = d; load(0); });

function load(i) {
  if (!files.length) return;
  idx = (i + files.length) % files.length;
  document.getElementById("counter").textContent = `${idx + 1} / ${files.length} (${files[idx].name})`;
  document.getElementById("status").textContent = "";
  fetch("/labels?name=" + encodeURIComponent(files[idx].name)).then(r => r.json()).then(b => {
    boxes = b;
    img.onload = () => { cv.width = img.width; cv.height = img.height; draw(); };
    img.src = "/img?name=" + encodeURIComponent(files[idx].name);
  });
}

function draw() {
  ctx.clearRect(0, 0, cv.width, cv.height);
  ctx.drawImage(img, 0, 0);
  boxes.forEach((b, i) => {
    const x = (b.xc - b.bw / 2) * cv.width, y = (b.yc - b.bh / 2) * cv.height;
    const w = b.bw * cv.width, h = b.bh * cv.height;
    ctx.strokeStyle = COLORS[b.cid % COLORS.length];
    ctx.lineWidth = 3;
    ctx.strokeRect(x, y, w, h);
    ctx.fillStyle = COLORS[b.cid % COLORS.length];
    ctx.font = "bold 16px sans-serif";
    ctx.fillText(`#${i+1} ${CLASSES[b.cid]}`, x + 4, Math.max(18, y - 5));
  });
  if (dragging) {
    ctx.strokeStyle = "#fff"; ctx.lineWidth = 2;
    ctx.strokeRect(Math.min(sx, cx), Math.min(sy, cy), Math.abs(cx - sx), Math.abs(cy - sy));
  }
  renderList();
}

function renderList() {
  const div = document.getElementById("boxList");
  div.innerHTML = boxes.length ? "" : "<i>No boxes (Empty / Background frame)</i>";
  boxes.forEach((b, i) => {
    const span = document.createElement("span");
    span.className = "box-item";
    const s = document.createElement("select");
    CLASSES.forEach((c, ci) => {
      const o = document.createElement("option");
      o.value = ci; o.textContent = c; if (ci === b.cid) o.selected = true;
      s.appendChild(o);
    });
    s.onchange = () => { b.cid = parseInt(s.value); draw(); };
    const del = document.createElement("button");
    del.textContent = "X"; del.style.marginLeft = "6px";
    del.onclick = () => { boxes.splice(i, 1); draw(); };
    span.append(`#${i+1} `, s, del);
    div.appendChild(span);
  });
}

cv.onmousedown = e => { dragging = true; sx = cx = e.offsetX; sy = cy = e.offsetY; };
cv.onmousemove = e => { if (dragging) { cx = e.offsetX; cy = e.offsetY; draw(); } };
cv.onmouseup = e => {
  if (!dragging) return;
  dragging = false;
  const x1 = Math.min(sx, e.offsetX), y1 = Math.min(sy, e.offsetY);
  const w = Math.abs(e.offsetX - sx), h = Math.abs(e.offsetY - sy);
  if (w > 15 && h > 15) {
    boxes.push({
      cid: parseInt(sel.value),
      xc: (x1 + w / 2) / cv.width,
      yc: (y1 + h / 2) / cv.height,
      bw: w / cv.width,
      bh: h / cv.height
    });
  }
  draw();
};

function clearBoxes() { boxes = []; draw(); }
function saveLabels(cb) {
  fetch("/save?name=" + encodeURIComponent(files[idx].name), {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(boxes)
  }).then(() => {
    files[idx].count = boxes.length;
    document.getElementById("status").textContent = "Saved!";
    if (cb) cb();
  });
}
function prev() { saveLabels(() => load(idx - 1)); }
function next() { saveLabels(() => load(idx + 1)); }
function nextEmpty() {
  for (let step = 1; step <= files.length; step++) {
    const j = (idx + step) % files.length;
    if (files[j].count === 0) { load(j); return; }
  }
  alert("No 0-box images left!");
}
document.addEventListener("keydown", e => {
  if (e.key === "ArrowRight") next();
  if (e.key === "ArrowLeft") prev();
  if (e.key.toLowerCase() === "s") saveLabels();
});
</script>
</body>
</html>"""

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args): pass
    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if u.path == "/":
            self.send_response(200); self.send_header("Content-Type", "text/html"); self.end_headers()
            self.wfile.write(HTML.encode())
        elif u.path == "/list":
            out = []
            for p in sorted(glob.glob(os.path.join(IMG_DIR, "*.jpg"))):
                name = os.path.basename(p)
                lp = os.path.join(LBL_DIR, os.path.splitext(name)[0] + ".txt")
                cnt = len([l for l in open(lp).read().splitlines() if l.strip()]) if os.path.exists(lp) else 0
                out.append({"name": name, "count": cnt})
            self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers()
            self.wfile.write(json.dumps(out).encode())
        elif u.path == "/img":
            p = os.path.join(IMG_DIR, os.path.basename(q["name"][0]))
            self.send_response(200); self.send_header("Content-Type", "image/jpeg"); self.end_headers()
            self.wfile.write(open(p, "rb").read())
        elif u.path == "/labels":
            stem = os.path.splitext(os.path.basename(q["name"][0]))[0]
            lp = os.path.join(LBL_DIR, stem + ".txt")
            boxes = []
            if os.path.exists(lp):
                for line in open(lp):
                    parts = line.strip().split()
                    if len(parts) == 5:
                        boxes.append({"cid": int(parts[0]), "xc": float(parts[1]), "yc": float(parts[2]), "bw": float(parts[3]), "bh": float(parts[4])})
            self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers()
            self.wfile.write(json.dumps(boxes).encode())
    def do_POST(self):
        u = urlparse(self.path)
        if u.path == "/save":
            q = parse_qs(u.query)
            stem = os.path.splitext(os.path.basename(q["name"][0]))[0]
            lp = os.path.join(LBL_DIR, stem + ".txt")
            length = int(self.headers.get("Content-Length", 0))
            boxes = json.loads(self.rfile.read(length))
            with open(lp, "w") as f:
                for b in boxes:
                    f.write(f"{b['cid']} {b['xc']:.6f} {b['yc']:.6f} {b['bw']:.6f} {b['bh']:.6f}\n")
            self.send_response(200); self.end_headers()

print("Open http://localhost:8765 (or http://<Pi-IP>:8765) in your browser. Press Ctrl+C when done.")
HTTPServer(("0.0.0.0", 8765), Handler).serve_forever()
