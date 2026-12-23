#!/usr/bin/env python3
"""Linki YouTube canlı yayımına ötürən sayt. Tələb: Python 3 və FFmpeg."""
import hmac, json, os, subprocess, sys, time
from urllib.parse import urlsplit
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.environ.get("PORT", "8000"))
HOST = os.environ.get("HOST", "127.0.0.1")
SECRET = os.environ.get("GIZLI", "")
LOG = "ffmpeg.log"
proc, key_used = None, ""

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
<label>Video linki (mp4, m3u8, rtmp, rtsp)<input id="url" type="url"></label>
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

def running():
    return proc is not None and proc.poll() is None

def stop():
    if running():
        proc.terminate()
        try: proc.wait(5)
        except subprocess.TimeoutExpired: proc.kill()

def start(url, key):
    global proc, key_used
    if running(): return "Yayım artıq gedir."
    if not url.startswith(("http://", "https://", "rtmp://", "rtsp://")):
        return "Link http, https, rtmp və ya rtsp ilə başlamalıdır."
    if not key: return "Yayım açarını yazın."
    key_used = key
    live = url.startswith(("rtmp://", "rtsp://"))
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "warning", "-stats",
           "-protocol_whitelist", "http,https,tcp,tls,crypto,rtmp,rtsp,rtp,udp",
           *([] if live else ["-re"]), "-i", url,
           "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
           "-vf", "scale=-2:720", "-r", "30", "-g", "60", "-b:v", "2500k", "-maxrate", "2500k", "-bufsize", "5000k",
           "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
           "-f", "flv", "rtmp://a.rtmp.youtube.com/live2/" + key]
    try:
        with open(LOG, "w") as f:
            proc = subprocess.Popen(cmd, stdout=f, stderr=f, stdin=subprocess.DEVNULL)
    except FileNotFoundError:
        return "FFmpeg tapılmadı. Əvvəlcə onu quraşdırın."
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
        prefix = "/" + SECRET + "/"
        if hmac.compare_digest(self.path[:len(prefix)].encode(), prefix.encode()):
            self.path = self.path[len(prefix) - 1:]
            return True
        self.reply("Tapılmadı", "text/plain", 404)
        return False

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
    if len(SECRET) < 16: sys.exit("GIZLI ən azı 16 hərf və rəqəm olmalıdır.")
    print(f"Server işləyir, port {PORT}")
    try: ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
    except KeyboardInterrupt: pass
    finally: stop()
