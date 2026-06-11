"""
DodgeBall Arena - SERVER UPDATED + RESTART
Fitur:
- TCP + UDP
- Lobby ready
- Cooldown lempar
- Dash
- Power-up
- Restart dari client/web tanpa restart server/cmd

Install:
    pip install pygame

Run:
    python server.py
"""

import socket
import threading
import json
import time
import random
import math

HOST = "0.0.0.0"
TCP_PORT = 5000
UDP_PORT = 5001

ARENA_W = 800
ARENA_H = 600

BALL_SPEED = 7
PLAYER_SPEED = 5
DASH_DISTANCE = 110
MAX_HP = 5

THROW_COOLDOWN = 1.0
DASH_COOLDOWN = 3.0

POWERUP_SPAWN_INTERVAL = 8.0
POWERUP_RADIUS = 16
POWERUP_TYPES = ["heal", "speed", "shield"]
SPEED_BOOST_DURATION = 5.0
SPEED_MULTIPLIER = 1.55

PLAYER_RADIUS = 22
BALL_RADIUS = 10

players = {}  # addr_str -> player
balls = []
powerups = []

phase = "waiting"  # waiting, lobby, playing, gameover
winner = None

ball_id_counter = 0
powerup_id_counter = 0
last_powerup_spawn = 0.0

lock = threading.RLock()


def now():
    return time.time()


def make_msg(data: dict) -> bytes:
    return (json.dumps(data) + "\n").encode()


def broadcast_tcp(data: dict):
    msg = make_msg(data)
    dead = []

    with lock:
        for addr_str, p in list(players.items()):
            try:
                p["tcp_conn"].sendall(msg)
            except Exception:
                dead.append(addr_str)

    for addr_str in dead:
        remove_player(addr_str)


def send_tcp(conn, data: dict):
    try:
        conn.sendall(make_msg(data))
    except Exception:
        pass


def broadcast_udp(udp_sock: socket.socket, data: dict):
    msg = json.dumps(data).encode()

    with lock:
        for addr_str, p in list(players.items()):
            try:
                if p.get("udp_port"):
                    ip = p["ip"]
                    udp_sock.sendto(msg, (ip, p["udp_port"]))
            except Exception:
                pass


def player_spawn(pid: int):
    return (100, ARENA_H // 2) if pid == 1 else (ARENA_W - 100, ARENA_H // 2)


def get_phase_message():
    if phase == "waiting":
        return "Menunggu 2 pemain..."
    if phase == "lobby":
        return "Lobby aktif. Tekan R untuk Ready."
    if phase == "playing":
        return "Game berjalan."
    if phase == "gameover":
        return "Game selesai. Tekan R untuk restart."
    return "-"


def get_state():
    t = now()
    with lock:
        return {
            "type": "state",
            "phase": phase,
            "winner": winner,
            "arena_w": ARENA_W,
            "arena_h": ARENA_H,
            "max_hp": MAX_HP,
            "players": {
                k: {
                    "id": p["id"],
                    "x": p["x"],
                    "y": p["y"],
                    "hp": p["hp"],
                    "ready": p.get("ready", False),
                    "restart": p.get("restart", False),
                    "shield": p.get("shield", False),
                    "speed_boost": max(0.0, p.get("speed_until", 0) - t),
                    "throw_cd": max(0.0, p.get("last_throw", 0) + THROW_COOLDOWN - t),
                    "dash_cd": max(0.0, p.get("last_dash", 0) + DASH_COOLDOWN - t),
                }
                for k, p in players.items()
            },
            "balls": [
                {"id": b["id"], "x": b["x"], "y": b["y"]}
                for b in balls
            ],
            "powerups": [
                {"id": pu["id"], "x": pu["x"], "y": pu["y"], "kind": pu["kind"]}
                for pu in powerups
            ],
        }


def remove_player(addr_str: str):
    global phase, winner

    with lock:
        p = players.pop(addr_str, None)
        if not p:
            return

        print(f"[SERVER] Player {p['id']} disconnect")

        if phase == "playing":
            phase = "gameover"
            winner = "disconnect"
            broadcast_tcp({"type": "gameover", "winner": "disconnect", "message": "Lawan disconnect."})
        elif len(players) < 2:
            phase = "waiting"
            winner = None
            for other in players.values():
                other["ready"] = False
                other["restart"] = False
            broadcast_tcp({"type": "waiting", "message": "Menunggu player lain..."})


def reset_match_to_lobby():
    global phase, winner, balls, powerups, last_powerup_spawn

    with lock:
        balls = []
        powerups = []
        winner = None
        last_powerup_spawn = now()

        sorted_players = sorted(players.values(), key=lambda p: p["id"])
        for idx, p in enumerate(sorted_players):
            pid = idx + 1
            p["id"] = pid
            p["x"], p["y"] = player_spawn(pid)
            p["hp"] = MAX_HP
            p["ready"] = False
            p["restart"] = False
            p["shield"] = False
            p["speed_until"] = 0
            p["last_throw"] = 0
            p["last_dash"] = 0

        phase = "lobby" if len(players) == 2 else "waiting"

    if phase == "lobby":
        broadcast_tcp({"type": "lobby", "message": "Match di-reset. Tekan R untuk Ready lagi."})
    else:
        broadcast_tcp({"type": "waiting", "message": "Menunggu 2 pemain..."})


def start_game_if_ready():
    global phase, winner, balls, powerups, last_powerup_spawn

    with lock:
        if len(players) != 2:
            phase = "waiting"
            return

        if all(p.get("ready") for p in players.values()):
            balls = []
            powerups = []
            winner = None
            last_powerup_spawn = now()
            for p in players.values():
                p["restart"] = False
            phase = "playing"
            broadcast_tcp({"type": "start", "message": "Semua ready. Game dimulai!"})
            print("[SERVER] Game dimulai!")


def lobby_update():
    with lock:
        ready_count = sum(1 for p in players.values() if p.get("ready"))
        msg = f"Lobby: {ready_count}/{len(players)} ready"
    broadcast_tcp({"type": "lobby_update", "message": msg})


def spawn_powerup():
    global powerup_id_counter, last_powerup_spawn

    with lock:
        if phase != "playing":
            return
        if len(powerups) >= 3:
            return

        powerup_id_counter += 1
        kind = random.choice(POWERUP_TYPES)
        x = random.randint(80, ARENA_W - 80)
        y = random.randint(80, ARENA_H - 80)
        powerups.append({"id": powerup_id_counter, "kind": kind, "x": x, "y": y})
        last_powerup_spawn = now()

    broadcast_tcp({"type": "powerup_spawn", "kind": kind, "message": f"Power-up muncul: {kind}"})


def apply_powerup(player, powerup):
    kind = powerup["kind"]

    if kind == "heal":
        player["hp"] = min(MAX_HP, player["hp"] + 1)
    elif kind == "speed":
        player["speed_until"] = now() + SPEED_BOOST_DURATION
    elif kind == "shield":
        player["shield"] = True

    broadcast_tcp({
        "type": "powerup_taken",
        "player_id": player["id"],
        "kind": kind,
        "message": f"Player {player['id']} mengambil {kind}"
    })


def game_loop(udp_sock: socket.socket):
    global phase, winner, balls, last_powerup_spawn

    print("[SERVER] Game loop aktif")

    while True:
        time.sleep(1 / 60)

        with lock:
            current_phase = phase

        if current_phase == "playing":
            t = now()

            if t - last_powerup_spawn >= POWERUP_SPAWN_INTERVAL:
                spawn_powerup()

            with lock:
                # Update bola
                for ball in balls[:]:
                    ball["x"] += ball["vx"]
                    ball["y"] += ball["vy"]

                    bounced = False

                    if ball["x"] <= BALL_RADIUS or ball["x"] >= ARENA_W - BALL_RADIUS:
                        ball["vx"] *= -1
                        bounced = True

                    if ball["y"] <= BALL_RADIUS or ball["y"] >= ARENA_H - BALL_RADIUS:
                        ball["vy"] *= -1
                        bounced = True

                    if bounced:
                        ball["bounce"] = ball.get("bounce", 0) + 1
                        if ball["bounce"] >= 4:
                            if ball in balls:
                                balls.remove(ball)
                            continue

                    for addr_str, p in list(players.items()):
                        if p["id"] == ball["owner"]:
                            continue

                        dist = math.hypot(ball["x"] - p["x"], ball["y"] - p["y"])
                        if dist <= PLAYER_RADIUS + BALL_RADIUS:
                            if ball in balls:
                                balls.remove(ball)

                            if p.get("shield"):
                                p["shield"] = False
                                threading.Thread(target=broadcast_tcp, args=({
                                    "type": "shield_block",
                                    "player_id": p["id"],
                                    "message": f"Shield Player {p['id']} menahan bola!"
                                },), daemon=True).start()
                            else:
                                p["hp"] -= 1
                                threading.Thread(target=broadcast_tcp, args=({
                                    "type": "hit",
                                    "player_id": p["id"],
                                    "hp": p["hp"]
                                },), daemon=True).start()

                                if p["hp"] <= 0:
                                    other = [x for x in players.values() if x["id"] != p["id"]]
                                    winner = other[0]["id"] if other else "draw"
                                    phase = "gameover"
                                    for pl in players.values():
                                        pl["restart"] = False
                                        pl["ready"] = False

                                    threading.Thread(target=broadcast_tcp, args=({
                                        "type": "gameover",
                                        "winner": winner,
                                        "message": "Game selesai. Tekan R untuk restart."
                                    },), daemon=True).start()
                            break

                # Ambil power-up
                for pu in powerups[:]:
                    for p in players.values():
                        dist = math.hypot(pu["x"] - p["x"], pu["y"] - p["y"])
                        if dist <= PLAYER_RADIUS + POWERUP_RADIUS:
                            powerups.remove(pu)
                            apply_powerup(p, pu)
                            break

        broadcast_udp(udp_sock, get_state())


def handle_tcp_client(conn: socket.socket, addr):
    global phase, ball_id_counter

    addr_str = f"{addr[0]}:{addr[1]}"

    with lock:
        if len(players) >= 2:
            send_tcp(conn, {"type": "server_full", "message": "Server penuh. Maksimal 2 player."})
            conn.close()
            return

        used_ids = {p["id"] for p in players.values()}
        player_id = 1 if 1 not in used_ids else 2
        spawn_x, spawn_y = player_spawn(player_id)

        players[addr_str] = {
            "id": player_id,
            "ip": addr[0],
            "x": spawn_x,
            "y": spawn_y,
            "hp": MAX_HP,
            "ready": False,
            "restart": False,
            "shield": False,
            "speed_until": 0,
            "last_throw": 0,
            "last_dash": 0,
            "tcp_conn": conn,
            "udp_port": None,
        }

        if len(players) == 2 and phase != "playing":
            phase = "lobby"
        elif len(players) < 2:
            phase = "waiting"

    print(f"[TCP] Player {player_id} connect dari {addr}")

    send_tcp(conn, {
        "type": "init",
        "your_id": player_id,
        "arena_w": ARENA_W,
        "arena_h": ARENA_H,
        "max_hp": MAX_HP,
        "throw_cooldown": THROW_COOLDOWN,
        "dash_cooldown": DASH_COOLDOWN,
    })

    if len(players) == 2:
        broadcast_tcp({"type": "lobby", "message": "2 player tersambung. Tekan R untuk Ready."})
    else:
        send_tcp(conn, {"type": "waiting", "message": "Menunggu player lain..."})

    buffer = ""

    try:
        while True:
            data = conn.recv(1024).decode()
            if not data:
                break

            buffer += data

            while "\n" in buffer:
                line, buffer = buffer.split("\n", 1)
                if not line.strip():
                    continue

                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    continue

                event_type = event.get("type")

                with lock:
                    p = players.get(addr_str)

                if not p:
                    continue

                if event_type == "register_udp":
                    with lock:
                        p["udp_port"] = int(event["udp_port"])
                    print(f"[TCP] Player {p['id']} UDP port: {p['udp_port']}")

                elif event_type == "ready":
                    with lock:
                        if phase == "lobby":
                            p["ready"] = True
                            p["restart"] = False
                    lobby_update()
                    start_game_if_ready()

                elif event_type == "restart":
                    with lock:
                        if phase == "gameover":
                            p["restart"] = True
                            restart_count = sum(1 for x in players.values() if x.get("restart"))
                            total = len(players)
                            broadcast_tcp({
                                "type": "restart_update",
                                "message": f"Restart request: {restart_count}/{total}"
                            })
                            if total == 2 and restart_count == 2:
                                print("[SERVER] Restart match dari client/web")
                                reset_match_to_lobby()
                        elif phase in ["waiting", "lobby"]:
                            reset_match_to_lobby()

                elif event_type == "throw":
                    with lock:
                        if phase != "playing":
                            continue

                        t = now()
                        remain = p["last_throw"] + THROW_COOLDOWN - t
                        if remain > 0:
                            send_tcp(conn, {"type": "cooldown", "skill": "Throw", "remaining": round(remain, 1)})
                            continue

                        angle_x = float(event.get("dx", 1))
                        angle_y = float(event.get("dy", 0))
                        length = max(math.hypot(angle_x, angle_y), 0.001)

                        ball_id_counter += 1
                        balls.append({
                            "id": ball_id_counter,
                            "x": p["x"],
                            "y": p["y"],
                            "vx": angle_x / length * BALL_SPEED,
                            "vy": angle_y / length * BALL_SPEED,
                            "owner": p["id"],
                            "bounce": 0,
                        })
                        p["last_throw"] = t

                elif event_type == "dash":
                    with lock:
                        if phase != "playing":
                            continue

                        t = now()
                        remain = p["last_dash"] + DASH_COOLDOWN - t
                        if remain > 0:
                            send_tcp(conn, {"type": "cooldown", "skill": "Dash", "remaining": round(remain, 1)})
                            continue

                        dx = float(event.get("dx", 1))
                        dy = float(event.get("dy", 0))
                        length = max(math.hypot(dx, dy), 0.001)
                        dx /= length
                        dy /= length

                        p["x"] = max(PLAYER_RADIUS, min(ARENA_W - PLAYER_RADIUS, p["x"] + dx * DASH_DISTANCE))
                        p["y"] = max(PLAYER_RADIUS, min(ARENA_H - PLAYER_RADIUS, p["y"] + dy * DASH_DISTANCE))
                        p["last_dash"] = t

                    broadcast_tcp({"type": "dash", "player_id": p["id"]})

    except Exception as e:
        print(f"[TCP] Error client {player_id}: {e}")

    finally:
        remove_player(addr_str)
        try:
            conn.close()
        except Exception:
            pass


def handle_udp(udp_sock: socket.socket):
    while True:
        try:
            data, addr = udp_sock.recvfrom(1024)
            event = json.loads(data.decode())

            if event.get("type") == "move":
                player_id = event.get("player_id")
                dx = float(event.get("dx", 0))
                dy = float(event.get("dy", 0))
                length = math.hypot(dx, dy)
                if length > 1:
                    dx /= length
                    dy /= length

                with lock:
                    if phase != "playing":
                        continue

                    for p in players.values():
                        if p["id"] == player_id:
                            speed = PLAYER_SPEED
                            if p.get("speed_until", 0) > now():
                                speed *= SPEED_MULTIPLIER

                            p["x"] = max(PLAYER_RADIUS, min(ARENA_W - PLAYER_RADIUS, p["x"] + dx * speed))
                            p["y"] = max(PLAYER_RADIUS, min(ARENA_H - PLAYER_RADIUS, p["y"] + dy * speed))
                            break

        except Exception:
            pass


def main():
    tcp_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    tcp_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    tcp_sock.bind((HOST, TCP_PORT))
    tcp_sock.listen(2)

    udp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    udp_sock.bind((HOST, UDP_PORT))

    print("[SERVER] DodgeBall Arena Server UPDATED")
    print(f"[SERVER] HOST {HOST}")
    print(f"[SERVER] TCP  port {TCP_PORT}")
    print(f"[SERVER] UDP  port {UDP_PORT}")
    print("[SERVER] Menunggu pemain...")

    threading.Thread(target=game_loop, args=(udp_sock,), daemon=True).start()
    threading.Thread(target=handle_udp, args=(udp_sock,), daemon=True).start()

    while True:
        conn, addr = tcp_sock.accept()
        threading.Thread(target=handle_tcp_client, args=(conn, addr), daemon=True).start()


if __name__ == "__main__":
    main()
