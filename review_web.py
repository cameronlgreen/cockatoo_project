#!/usr/bin/env python3
import os, shutil, json, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

REVIEW_DIR = "/home/cameronlgreen/cockatoo_project/review_captures"
DS_DIR = "/home/cameronlgreen/cockatoo_project/dataset/train"
SPECIES = ["rosella", "king_parrot", "lorikeet", "kookaburra", "magpie", "cockatoo", "galah"]

HTML = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Bird Review</title>
<style>
body{font-family:sans-serif;background:#111;color:#eee;margin:20px}
.card{background:#222;padding:16px;border-radius:10px;max-width:680px;margin:auto}
img{width:100%;max-height:420px;object-fit:contain;background:#000;border-radius:6px}
.guess{font-size:1.2em;margin:12px 0;color:#4ee8}
.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}
button{padding:12px 8px;font-size:14px;border:none;border-radius:6px;cursor:pointer;background:#3741eb;color:#fff}
button.accept{background:#16a34a;grid-column:span 4;font-weight:bold;font-size:16px}
button.del{background:#dc2626}
.muted{color:#9aa;font-size:0.9em}
</style></head><body>
<div class="card">
<div style="display:flex;justify-content:space-between"><strong>Live Bird Review</strong><span id="count" class="muted"></span></div>
<div id="view" style="margin-top:12px">Loading...</div>
</div>
<script>
const SP = ["rosella","king_parrot","lorikeet","kookaburra","magpie","cockatoo","galah"];
let cur = null;
async function load(){
  try {
    const r = await fetch("/api/next");
    const d = await r.json();
    document.getElementById("count").textContent = d.total + " queued";
    const v = document.getElementById("view");
    if(!d.file){ cur=null; v.innerHTML="<p>No pending crops. Checking every 3s...</p>"; return; }
    if(cur && cur.file === d.file) return;
    cur = d;
    let btns = "";
    for(let i=0; i<SP.length; i++){
      btns += `<button onclick="label('${SP[i]}')">${i+1}. ${SP[i].toUpperCase()}</button>`;
    }
    v.innerHTML = `<img src="/img/${encodeURIComponent(d.file)}">` +
      `<div class="guess">Model guess: <strong>${d.guess}</strong> <span class="muted">(${d.file})</span></div>` +
      `<div class="grid"><button class="accept" onclick="label('${d.guess_sp}')">Accept ${d.guess_sp.toUpperCase()} (Enter)</button>` +
      btns + `<button class="del" onclick="label('_DISCARD')">Discard (Del)</button></div>`;
  } catch(err) {
    document.getElementById("view").textContent = "Error: " + err;
  }
}
async function label(sp){
  if(!cur) return;
  const f = cur.file; cur = null;
  await fetch("/api/label", {method:"POST", body:JSON.stringify({file:f, species:sp})});
  load();
}
document.addEventListener("keydown", e=>{
  if(!cur) return;
  if(e.key==="Enter") label(cur.guess_sp);
  else if(e.key==="Backspace"||e.key==="Delete") label("_DISCARD");
  else if(e.key>="1" && e.key<="7") label(SP[e.key-1]);
});
load(); setInterval(load, 3000);
</script></body></html>"""

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path == "/":
            self.send_response(200); self.send_header("Content-Type","text/html"); self.end_headers()
            self.wfile.write(HTML.encode())
        elif self.path == "/api/next":
            os.makedirs(REVIEW_DIR, exist_ok=True)
            files = sorted([f for f in os.listdir(REVIEW_DIR) if f.endswith(".jpg")], key=lambda x: os.path.getmtime(os.path.join(REVIEW_DIR, x)), reverse=True)
            pay = {"total": len(files), "file": None, "guess": "", "guess_sp": "rosella"}
            if files:
                fn = files[0]
                parts = fn.replace(".jpg","").split("_")
                sp = parts[3] if len(parts)>3 else "rosella"
                if sp in ("king", "rainbow") and len(parts)>4: sp = f"{sp}_{parts[4]}"
                prob = parts[5] if sp=="king_parrot" and len(parts)>5 else (parts[4] if len(parts)>4 else "")
                pay.update({"file": fn, "guess": f"{sp.upper()} ({prob}%)", "guess_sp": sp})
            self.send_response(200); self.send_header("Content-Type","application/json"); self.end_headers()
            self.wfile.write(json.dumps(pay).encode())
        elif self.path.startswith("/img/"):
            fn = os.path.basename(urllib.parse.unquote(self.path[5:]))
            p = os.path.join(REVIEW_DIR, fn)
            if os.path.exists(p):
                self.send_response(200); self.send_header("Content-Type","image/jpeg"); self.end_headers()
                with open(p,"rb") as f: self.wfile.write(f.read())
            else: self.send_error(404)
    def do_POST(self):
        if self.path == "/api/label":
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            fn = os.path.basename(data["file"])
            src = os.path.join(REVIEW_DIR, fn)
            sp = data["species"]
            if os.path.exists(src):
                if sp in SPECIES:
                    dst = os.path.join(DS_DIR, sp)
                    os.makedirs(dst, exist_ok=True)
                    shutil.move(src, os.path.join(dst, fn))
                else:
                    os.remove(src)
            self.send_response(200); self.send_header("Content-Type","application/json"); self.end_headers()
            self.wfile.write(b'{"ok":true}')

print("Review web ui listening on http://0.0.0.0:8080", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8080), H).serve_forever()
