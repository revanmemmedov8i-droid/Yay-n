#!/usr/bin/env python3
"""Linki YouTube canlı yayımına ötürən sayt. Tələb: Python 3 və FFmpeg."""
import json, os, subprocess, tempfile, time
from urllib.parse import urlsplit
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.environ.get("PORT", "8000"))
HOST = os.environ.get("HOST", "127.0.0.1")
LOG = "ffmpeg.log"
proc, key_used = None, ""
helpers = []

PAGE = """<!doctype html><html lang="az"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Canlı yayım</title>
<style>
:root{color-scheme:light dark}
body{font:16px/1.5 system-ui,sans-serif;max-width:32rem;margin:auto;padding:1.5rem}
input,button{box-sizing:border-box;width:100%;font:inherit;padding:.8rem;margin:.35rem 0 1rem;border-radius:.4rem;border:1px solid gray}
button{background:#c4001a;color:#fff;border:0;font-weight:600}
#stop{background:#555}
pre{white-space:pre-wrap;word-break:break-all;font-size:.75rem}
</style>
<h1>YouTube-a canlı yayım</h1>
<label>Sayt linki<input id="url" type="url"></label>
<label>YouTube yayım açarı (stream key)<input id="key" type="password"></label>
<button id="start">Yayımı başlat</button><button id="stop">Yayımı dayandır</button>
<p id="state" role="status"></p><pre id="log"></pre>
<script>
const $=id=>document.getElementById(id);
async function send(path,data){
  const r=await fetch(path,{method:"POST",body:JSON.stringify(data||{})});
  $("state").textContent=(await r.json()).msg;
}
$("start").onclick=()=>send("start",{url:$("url").value.trim(),key:$("key").value.trim()});
$("stop").onclick=()=>send("stop");
setInterval(async()=>{
  const s=await (await fetch("status")).json();
  $("state").textContent=s.msg; $("log").textContent=s.log;
},2000);
</script></html>"""

JS = """setInterval(() => document.querySelectorAll("video, audio").forEach(m => {
  m.muted = false; m.volume = 1;
  if (m.paused && !m.ended) m.play().catch(() => {});
}), 2000);"""

def extension():
    folder = tempfile.mkdtemp()
    manifest = {"manifest_version": 3, "name": "ses", "version": "1", "content_scripts": [
        {"matches": ["<all_urls>"], "js": ["ses.js"], "all_frames": True}]}
    with open(os.path.join(folder, "manifest.json"), "w") as f: json.dump(manifest, f)
    with open(os.path.join(folder, "ses.js"), "w") as f: f.write(JS)
    return folder

def running():
    return proc is not None and proc.poll() is None

def stop():
    global proc
    for p in reversed(helpers + ([proc] if proc else [])):
        if p.poll() is None:
            p.terminate()
            try: p.wait(5)
            except subprocess.TimeoutExpired: p.kill()
    helpers.clear()
    proc = None

def start(url, key):
    global proc, key_used
    if running(): return "Yayım artıq gedir."
    if not url.startswith(("http://", "https://")): return "Sayt linki http və ya https ilə başlamalıdır."
    if not key: return "Yayım açarını yazın."
    stop()
    key_used = key
    env = dict(os.environ, DISPLAY=":99", PULSE_SINK="v")
    profile = tempfile.mkdtemp()
    try:
        with open(LOG, "w") as f:
            def run(cmd):
                return subprocess.Popen(cmd, env=env, stdout=f, stderr=f, stdin=subprocess.DEVNULL)
            helpers.append(run(["Xvfb", ":99", "-screen", "0", "1280x720x24", "-nolisten", "tcp"]))
            helpers.append(run(["pulseaudio", "-n", "--exit-idle-time=-1",
                "-L", "module-null-sink sink_name=v", "-L", "module-native-protocol-unix"]))
            time.sleep(2)
            helpers.append(run(["chromium", "--kiosk", "--no-sandbox", "--test-type", "--no-first-run",
                "--disable-gpu", "--disable-dev-shm-usage", "--autoplay-policy=no-user-gesture-required",
                "--load-extension=" + extension(), "--window-position=0,0", "--window-size=1280,720", "--user-data-dir=" + profile, url]))
            time.sleep(8)
            proc = run(["ffmpeg", "-hide_banner", "-loglevel", "warning", "-stats",
                "-thread_queue_size", "512", "-f", "x11grab", "-draw_mouse", "0",
                "-framerate", "30", "-video_size", "1280x720", "-i", ":99",
                "-thread_queue_size", "512", "-f", "pulse", "-i", "v.monitor",
                "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-g", "60",
                "-b:v", "2500k", "-maxrate", "2500k", "-bufsize", "5000k",
                "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
                "-f", "flv", "rtmp://a.rtmp.youtube.com/live2/" + key])
    except FileNotFoundError as e:
        stop()
        return f"Proqram tapılmadı: {e.filename}"
    return "Yayım başladılır..."

def status():
    try:
        with open(LOG, errors="replace") as f: log = f.read()[-1200:]
    except FileNotFoundError: log = ""
    if key_used: log = log.replace(key_used, "***")
    msg = "Yayım gedir." if running() else "Yayım dayanıb."
    return {"msg": msg, "log": log}

class Handler(BaseHTTPRequestHandler):
    def reply(self, body, kind="application/json", code=200):
        data = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def allowed(self):
        origin = self.headers.get("Origin")
        if origin and urlsplit(origin).netloc != self.headers.get("Host"):
            self.reply("{}", code=403)
            return False
        return True

    def do_GET(self):
        if not self.allowed(): return
        if self.path == "/status": return self.reply(json.dumps(status()))
        self.reply(PAGE, "text/html")

    def do_POST(self):
        if not self.allowed(): return
        data = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or "{}")
        if self.path == "/start":
            msg = start(data.get("url", ""), data.get("key", ""))
        else:
            stop(); msg = "Yayım dayandırıldı."
        self.reply(json.dumps({"msg": msg}))

    def log_message(self, *args): pass

if __name__ == "__main__":
    print(f"Server işləyir, port {PORT}")
    try: ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
    except KeyboardInterrupt: pass
    finally: stop()
