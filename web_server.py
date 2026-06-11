"""
DodgeBall Arena - WEB SERVER TANPA FASTAPI
Cukup pakai dependency:
    pip install websockets

Run:
    python web_server.py

Buka:
    http://127.0.0.1:8000

Catatan:
- HTTP pakai library bawaan Python.
- Realtime pakai websockets.
"""

import asyncio
import json
import math
import socket
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from typing import Optional

try:
    import websockets
except ImportError:
    print("Install dulu: py -m pip install websockets")
    raise

GAME_SERVER_IP_DEFAULT = "127.0.0.1"
GAME_TCP_PORT = 5000
GAME_UDP_PORT = 5001

HTTP_HOST = "0.0.0.0"
HTTP_PORT = 8000
WS_HOST = "0.0.0.0"
WS_PORT = 8765

HTML_PAGE = r"""
<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="UTF-8">
<title>DodgeBall Web Client</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#0b1020;color:#fff;font-family:Arial}
.wrap{width:min(1150px,calc(100vw - 28px));margin:auto;padding:22px 0}
h1{margin:0 0 6px;font-size:30px}
p{color:#9aa4bf;margin:0 0 16px}
.grid{display:grid;grid-template-columns:1fr 310px;gap:16px}
.card{background:rgba(18,25,48,.94);border:1px solid rgba(255,255,255,.14);border-radius:22px;padding:14px;box-shadow:0 18px 60px rgba(0,0,0,.32)}
canvas{width:100%;aspect-ratio:4/3;background:#0f0f1e;border:1px solid rgba(255,255,255,.16);border-radius:16px;display:block}
label{display:block;font-size:12px;color:#9aa4bf;margin:10px 0 6px}
input{width:100%;padding:11px;border-radius:12px;border:1px solid rgba(255,255,255,.16);background:rgba(0,0,0,.22);color:white}
button{width:100%;padding:11px;margin-top:9px;border:0;border-radius:12px;background:#3278dc;color:white;font-weight:bold;cursor:pointer}
button.ready{background:#32c864}
button.danger{background:#dc3232}
.status{display:grid;grid-template-columns:1fr auto;gap:8px;border-bottom:1px solid rgba(255,255,255,.08);padding:9px 0;font-size:13px}
.status span:first-child{color:#9aa4bf}
#log{height:190px;overflow:auto;border:1px solid rgba(255,255,255,.14);border-radius:14px;padding:10px;background:rgba(0,0,0,.18);font-size:12px;color:#f0c832;line-height:1.45}
.help{font-size:12px;color:#9aa4bf;margin-top:10px;line-height:1.45}
@media(max-width:900px){.grid{grid-template-columns:1fr}}
</style>
</head>
<body>
<div class="wrap">
<h1>DodgeBall Arena — Web Client</h1>
<p>Versi tanpa FastAPI. Browser jadi player dan nyambung ke server.py via bridge WebSocket.</p>
<div class="grid">
<div class="card"><canvas id="game" width="800" height="600" tabindex="0"></canvas></div>
<div class="card">
<label>IP Server Game</label>
<input id="serverIp" value="127.0.0.1">
<label>UDP Port Lokal Web</label>
<input id="udpLocal" value="5010">
<button id="connect">Connect</button>
<button id="ready" class="ready">Ready / Restart</button>

<div style="height:12px"></div>
<div class="status"><span>Connection</span><b id="conn">OFF</b></div>
<div class="status"><span>Player</span><b id="pid">-</b></div>
<div class="status"><span>Phase</span><b id="phase">-</b></div>
<div class="status"><span>HP</span><b id="hp">-</b></div>
<div class="status"><span>Throw CD</span><b id="throwCd">-</b></div>
<div class="status"><span>Dash CD</span><b id="dashCd">-</b></div>
<div style="height:12px"></div>
<div id="log"></div>
<div class="help">Kontrol: WASD/Arrow gerak, klik arena lempar, SHIFT dash, R ready/restart.</div>
</div>
</div>
</div>

<script>
const canvas=document.getElementById("game"),ctx=canvas.getContext("2d");
let ws=null,connected=false,myId=null,state=null,phase="waiting",gameOverText="",msgs=[],keys={};

const C={bg:"#0f0f1e",border:"#646464",mid:"#28283c",white:"#fff",gray:"#9aa4bf",red:"#dc3232",blue:"#3278dc",green:"#32c864",yellow:"#f0c832",orange:"#e6821e",purple:"#aa50dc",cyan:"#32dcdc"};
const PC={1:C.blue,2:C.red}, PUC={heal:C.green,speed:C.cyan,shield:C.purple}, PUL={heal:"H",speed:"S",shield:"P"};

function log(m){msgs.push(m);msgs=msgs.slice(-80);document.getElementById("log").innerHTML=msgs.slice(-18).map(x=>`<div>${esc(x)}</div>`).join("");document.getElementById("log").scrollTop=99999}
function esc(s){return String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}
function send(o){if(ws&&ws.readyState===1)ws.send(JSON.stringify(o))}
function getMy(){if(!state||!state.players)return null;return Object.values(state.players).find(p=>p.id===myId)||null}

function connect(){
 if(connected)return;
 ws=new WebSocket("ws://"+location.hostname+":8765");
 ws.onopen=()=>{
  connected=true;document.getElementById("conn").textContent="ON";log("WebSocket bridge tersambung.");
  send({type:"connect_game",server_ip:document.getElementById("serverIp").value.trim()||"127.0.0.1",udp_local:parseInt(document.getElementById("udpLocal").value.trim()||"5010")});
  canvas.focus();
 };
 ws.onmessage=e=>{let d;try{d=JSON.parse(e.data)}catch{return}handle(d)};
 ws.onclose=()=>{connected=false;document.getElementById("conn").textContent="OFF";log("WebSocket putus.")};
 ws.onerror=()=>log("WebSocket error.");
}

function handle(d){
 if(d.type==="init"){myId=d.your_id;log("Kamu Player "+myId)}
 else if(d.type==="state"){state=d;phase=d.phase||phase}
 else if(d.type==="message"){log(d.message||"-");if(d.phase)phase=d.phase}
 else if(d.type==="gameover"){phase="gameover";gameOverText=d.text||"GAME OVER";log(gameOverText)}
 else if(d.type==="error"){log("ERROR: "+(d.message||"-"))}
 else if(d.message)log(d.message)
}

function drawCircle(x,y,r,f,s=null,lw=2){ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fillStyle=f;ctx.fill();if(s){ctx.strokeStyle=s;ctx.lineWidth=lw;ctx.stroke()}}
function text(t,x,y,c=C.white,size=14,align="center",bold=false){ctx.font=(bold?"700 ":"")+size+"px Arial";ctx.fillStyle=c;ctx.textAlign=align;ctx.fillText(t,x,y)}
function stats(){
 const p=getMy();
 document.getElementById("pid").textContent=myId||"-";
 document.getElementById("phase").textContent=(phase||"-").toUpperCase();
 document.getElementById("hp").textContent=p?`${p.hp}/${state.max_hp||5}`:"-";
 document.getElementById("throwCd").textContent=p?`${(p.throw_cd||0).toFixed(1)}s`:"-";
 document.getElementById("dashCd").textContent=p?`${(p.dash_cd||0).toFixed(1)}s`:"-";
}

function render(){
 const w=canvas.width,h=canvas.height;
 ctx.fillStyle=C.bg;ctx.fillRect(0,0,w,h);
 ctx.strokeStyle=C.border;ctx.lineWidth=2;ctx.strokeRect(0,0,w,h);
 ctx.strokeStyle=C.mid;ctx.beginPath();ctx.moveTo(w/2,0);ctx.lineTo(w/2,h);ctx.stroke();

 if(!state){text("Klik Connect dulu.",w/2,h/2,C.white,18);stats();requestAnimationFrame(render);return}

 const sx=x=>x*w/(state.arena_w||800), sy=y=>y*h/(state.arena_h||600);

 for(const pu of state.powerups||[]){drawCircle(sx(pu.x),sy(pu.y),15,PUC[pu.kind]||C.yellow,C.white);text(PUL[pu.kind]||"?",sx(pu.x),sy(pu.y)+5,"#111",14,"center",true)}
 for(const b of state.balls||[]){drawCircle(sx(b.x),sy(b.y),10,C.yellow,C.orange)}

 const players=Object.values(state.players||{}).sort((a,b)=>a.id-b.id);
 for(const p of players){
  const x=sx(p.x),y=sy(p.y);
  if(p.shield){ctx.beginPath();ctx.arc(x,y,32,0,Math.PI*2);ctx.strokeStyle=C.purple;ctx.lineWidth=4;ctx.stroke()}
  if(p.speed_boost>0){ctx.beginPath();ctx.arc(x,y,28,0,Math.PI*2);ctx.strokeStyle=C.cyan;ctx.lineWidth=3;ctx.stroke()}
  drawCircle(x,y,22,PC[p.id]||C.white,C.white);
  text("Player "+p.id+(p.id===myId?" (You)":""),x,y-40,C.white,13);
  if(phase==="lobby")text(p.ready?"READY":"WAIT",x,y-58,p.ready?C.green:C.red,12,"center",true);
  if(phase==="gameover")text(p.restart?"RESTART":"NO RESTART",x,y-58,p.restart?C.green:C.red,12,"center",true);

  const max=state.max_hp||5,hp=p.hp??max,bw=54,bh=7,bx=x-bw/2,by=y+30;
  ctx.fillStyle="#646464";ctx.fillRect(bx,by,bw,bh);
  ctx.fillStyle=hp>2?C.green:C.red;ctx.fillRect(bx,by,bw*hp/max,bh);
  ctx.strokeStyle=C.white;ctx.strokeRect(bx,by,bw,bh);
 }
 text("Phase: "+(phase||"-").toUpperCase(),12,24,C.yellow,14,"left",true);

 if(["waiting","lobby"].includes(phase)){
  ctx.fillStyle="rgba(0,0,0,.58)";ctx.fillRect(0,0,w,h);
  text(phase==="lobby"?"LOBBY":"WAITING ROOM",w/2,h/2-95,C.yellow,34,"center",true);
  players.forEach((p,i)=>text(`Player ${p.id}: ${p.ready?"READY":"BELUM READY"}`,w/2,h/2-35+i*30,p.ready?C.green:C.red,18,"center",true));
  text(phase==="lobby"?"Tekan R / tombol Ready":"Menunggu 2 player...",w/2,h/2+65,C.white,16);
 }
 if(phase==="gameover"){
  ctx.fillStyle="rgba(0,0,0,.66)";ctx.fillRect(0,0,w,h);
  text(gameOverText||"GAME OVER",w/2,h/2-25,C.yellow,34,"center",true);
  text("Tekan R / tombol Ready untuk restart tanpa tutup server.",w/2,h/2+25,C.white,15);
 }
 stats();requestAnimationFrame(render);
}

function moveLoop(){
 if(connected&&phase==="playing"){
  let dx=0,dy=0;
  if(keys.w||keys.arrowup)dy--; if(keys.s||keys.arrowdown)dy++; if(keys.a||keys.arrowleft)dx--; if(keys.d||keys.arrowright)dx++;
  if(dx||dy){let l=Math.hypot(dx,dy)||1;send({type:"move",dx:dx/l,dy:dy/l})}
 }
 setTimeout(moveLoop,1000/60)
}

document.getElementById("connect").onclick=connect;
document.getElementById("ready").onclick=()=>send({type:phase==="gameover"?"restart":"ready"});
window.addEventListener("keydown",e=>{
 keys[e.key.toLowerCase()]=true;
 if(e.key.toLowerCase()==="r")send({type:phase==="gameover"?"restart":"ready"});
 if(e.key==="Shift"){
  let dx=0,dy=0;if(keys.w||keys.arrowup)dy--; if(keys.s||keys.arrowdown)dy++; if(keys.a||keys.arrowleft)dx--; if(keys.d||keys.arrowright)dx++;
  if(!dx&&!dy)dx=1;let l=Math.hypot(dx,dy)||1;send({type:"dash",dx:dx/l,dy:dy/l})
 }
 if(["ArrowUp","ArrowDown","ArrowLeft","ArrowRight"].includes(e.key))e.preventDefault();
});
window.addEventListener("keyup",e=>keys[e.key.toLowerCase()]=false);
canvas.onclick=()=>canvas.focus();
canvas.onmousedown=e=>{
 if(e.button!==0||phase!=="playing")return;
 const r=canvas.getBoundingClientRect();
 const x=(e.clientX-r.left)*canvas.width/r.width, y=(e.clientY-r.top)*canvas.height/r.height;
 send({type:"throw",target_x:x/canvas.width*(state?.arena_w||800),target_y:y/canvas.height*(state?.arena_h||600)})
};

log("Siap. Klik Connect.");
render();moveLoop();
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(HTML_PAGE.encode("utf-8"))

    def log_message(self, format, *args):
        return


def run_http():
    server = HTTPServer((HTTP_HOST, HTTP_PORT), Handler)
    print(f"[HTTP] Buka http://127.0.0.1:{HTTP_PORT}")
    server.serve_forever()


class Bridge:
    def __init__(self, websocket):
        self.ws = websocket
        self.server_ip = GAME_SERVER_IP_DEFAULT
        self.udp_local = 5010
        self.tcp_sock: Optional[socket.socket] = None
        self.udp_sock: Optional[socket.socket] = None
        self.my_id: Optional[int] = None
        self.state = {}
        self.running = True
        self.loop = asyncio.get_running_loop()
        self.lock = threading.Lock()

    async def send_ws(self, data):
        try:
            await self.ws.send(json.dumps(data))
        except Exception:
            self.running = False

    def send_ws_threadsafe(self, data):
        try:
            asyncio.run_coroutine_threadsafe(self.send_ws(data), self.loop)
        except Exception:
            self.running = False

    async def connect_game(self, server_ip, udp_local):
        self.server_ip = server_ip or GAME_SERVER_IP_DEFAULT
        self.udp_local = int(udp_local or 5010)

        try:
            self.tcp_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.tcp_sock.connect((self.server_ip, GAME_TCP_PORT))

            self.udp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.udp_sock.bind(("0.0.0.0", self.udp_local))

            self.tcp_send({"type": "register_udp", "udp_port": self.udp_local})

            threading.Thread(target=self.tcp_recv_loop, daemon=True).start()
            threading.Thread(target=self.udp_recv_loop, daemon=True).start()

            await self.send_ws({"type": "message", "message": f"Bridge connect ke {self.server_ip}, UDP lokal {self.udp_local}"})
        except Exception as e:
            await self.send_ws({"type": "error", "message": f"Gagal connect game server: {e}"})

    def tcp_send(self, data):
        try:
            if self.tcp_sock:
                self.tcp_sock.sendall((json.dumps(data) + "\n").encode())
        except Exception as e:
            self.send_ws_threadsafe({"type": "error", "message": f"TCP send error: {e}"})

    def tcp_recv_loop(self):
        buffer = ""
        try:
            while self.running:
                data = self.tcp_sock.recv(1024).decode()
                if not data:
                    break
                buffer += data
                while "\n" in buffer:
                    line, buffer = buffer.split("\n", 1)
                    if not line.strip():
                        continue
                    try:
                        self.handle_tcp(json.loads(line))
                    except Exception:
                        pass
        except Exception as e:
            if self.running:
                self.send_ws_threadsafe({"type": "error", "message": f"TCP recv error: {e}"})

    def handle_tcp(self, event):
        t = event.get("type")
        if t == "init":
            self.my_id = event.get("your_id")
            self.send_ws_threadsafe({"type": "init", "your_id": self.my_id})
        elif t in ["waiting", "lobby", "lobby_update", "start", "restart_update"]:
            phase = {"waiting": "waiting", "lobby": "lobby", "start": "playing"}.get(t)
            payload = {"type": "message", "message": event.get("message", t)}
            if phase:
                payload["phase"] = phase
            self.send_ws_threadsafe(payload)
        elif t == "gameover":
            w = event.get("winner")
            if w == "disconnect":
                text = "Lawan disconnect. Kamu menang!"
            elif w == self.my_id:
                text = "🏆 KAMU MENANG!"
            elif w == "draw":
                text = "DRAW!"
            else:
                text = "KAMU KALAH..."
            self.send_ws_threadsafe({"type": "gameover", "text": text})
        elif t == "hit":
            pid, hp = event.get("player_id"), event.get("hp")
            msg = f"Kamu terkena! HP: {hp}" if pid == self.my_id else f"Lawan terkena! HP: {hp}"
            self.send_ws_threadsafe({"type": "message", "message": msg})
        elif t == "cooldown":
            self.send_ws_threadsafe({"type": "message", "message": f"{event.get('skill')} cooldown: {event.get('remaining')}s"})
        elif t in ["shield_block", "powerup_spawn", "powerup_taken", "dash"]:
            self.send_ws_threadsafe({"type": "message", "message": event.get("message", t)})
        elif t == "server_full":
            self.send_ws_threadsafe({"type": "error", "message": event.get("message", "Server penuh.")})

    def udp_recv_loop(self):
        try:
            while self.running:
                data, _ = self.udp_sock.recvfrom(8192)
                state = json.loads(data.decode())
                if state.get("type") == "state":
                    with self.lock:
                        self.state = state
                    self.send_ws_threadsafe(state)
        except Exception as e:
            if self.running:
                self.send_ws_threadsafe({"type": "error", "message": f"UDP recv error: {e}"})

    def move(self, dx, dy):
        if not self.udp_sock or self.my_id is None:
            return
        try:
            msg = json.dumps({"type": "move", "player_id": self.my_id, "dx": dx, "dy": dy}).encode()
            self.udp_sock.sendto(msg, (self.server_ip, GAME_UDP_PORT))
        except Exception:
            pass

    def throw(self, target_x, target_y):
        if self.my_id is None:
            return
        me = None
        with self.lock:
            for p in self.state.get("players", {}).values():
                if p.get("id") == self.my_id:
                    me = p
                    break
        if not me:
            return
        self.tcp_send({"type": "throw", "dx": target_x - me.get("x", 0), "dy": target_y - me.get("y", 0)})

    def dash(self, dx, dy):
        length = max(math.hypot(dx, dy), 0.001)
        self.tcp_send({"type": "dash", "dx": dx / length, "dy": dy / length})

    def close(self):
        self.running = False
        try:
            if self.tcp_sock:
                self.tcp_sock.close()
        except Exception:
            pass
        try:
            if self.udp_sock:
                self.udp_sock.close()
        except Exception:
            pass


async def ws_handler(websocket):
    bridge = Bridge(websocket)
    try:
        async for raw in websocket:
            try:
                msg = json.loads(raw)
            except Exception:
                await bridge.send_ws({"type": "error", "message": "JSON invalid"})
                continue

            t = msg.get("type")
            if t == "connect_game":
                await bridge.connect_game(msg.get("server_ip"), int(msg.get("udp_local", 5010)))
            elif t == "move":
                bridge.move(float(msg.get("dx", 0)), float(msg.get("dy", 0)))
            elif t == "throw":
                bridge.throw(float(msg.get("target_x", 0)), float(msg.get("target_y", 0)))
            elif t == "dash":
                bridge.dash(float(msg.get("dx", 1)), float(msg.get("dy", 0)))
            elif t == "ready":
                bridge.tcp_send({"type": "ready"})
            elif t == "restart":
                bridge.tcp_send({"type": "restart"})
    finally:
        bridge.close()


async def main():
    threading.Thread(target=run_http, daemon=True).start()
    print(f"[WS] WebSocket jalan di ws://127.0.0.1:{WS_PORT}")
    async with websockets.serve(ws_handler, WS_HOST, WS_PORT):
        await asyncio.Future()


if __name__ == "__main__":
    asyncio.run(main())
