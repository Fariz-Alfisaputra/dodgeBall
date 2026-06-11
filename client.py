"""
DodgeBall Arena - CLIENT UPDATED + RESTART
Install:
    pip install pygame

Run:
    python client.py
"""

import socket
import threading
import json
import sys
import time
import math

try:
    import pygame
except ImportError:
    print("Install dulu: pip install pygame")
    sys.exit(1)

SERVER_IP = "127.0.0.1"
TCP_PORT = 5000
UDP_PORT = 5001
UDP_LOCAL = 5002

WHITE = (255, 255, 255)
BLACK = (20, 20, 20)
RED = (220, 50, 50)
BLUE = (50, 120, 220)
GREEN = (50, 200, 100)
YELLOW = (240, 200, 50)
GRAY = (100, 100, 100)
ORANGE = (230, 130, 30)
PURPLE = (170, 80, 220)
CYAN = (50, 220, 220)
BG = (15, 15, 30)

PLAYER_COLORS = {1: BLUE, 2: RED}
POWERUP_COLORS = {"heal": GREEN, "speed": CYAN, "shield": PURPLE}
POWERUP_LABELS = {"heal": "H", "speed": "S", "shield": "P"}

my_id = None
arena_w = 800
arena_h = 600
max_hp = 5

game_state = {}
messages = []
game_over = False
winner_text = ""
connected = False
phase = "waiting"
ready_sent = False
restart_sent = False

last_dir_x = 1
last_dir_y = 0
last_local_dash = 0
last_local_throw = 0

tcp_sock = None
udp_sock = None


def add_message(text):
    global messages
    messages.append(text)
    messages = messages[-6:]


def send_tcp_event(data: dict):
    if not connected or tcp_sock is None:
        return
    try:
        tcp_sock.sendall((json.dumps(data) + "\n").encode())
    except Exception:
        pass


def connect_to_server():
    global tcp_sock, udp_sock, connected

    print(f"[CLIENT] Menghubungkan ke {SERVER_IP}:{TCP_PORT}...")
    print(f"[CLIENT] UDP lokal: {UDP_LOCAL}")

    tcp_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    tcp_sock.connect((SERVER_IP, TCP_PORT))

    udp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    udp_sock.bind(("0.0.0.0", UDP_LOCAL))

    connected = True
    print("[CLIENT] Terhubung ke server!")

    time.sleep(0.2)
    send_tcp_event({"type": "register_udp", "udp_port": UDP_LOCAL})

    threading.Thread(target=recv_tcp, daemon=True).start()


def recv_tcp():
    buffer = ""
    try:
        while True:
            data = tcp_sock.recv(1024).decode()
            if not data:
                break
            buffer += data
            while "\n" in buffer:
                line, buffer = buffer.split("\n", 1)
                if not line.strip():
                    continue
                try:
                    handle_tcp_event(json.loads(line))
                except json.JSONDecodeError:
                    pass
    except Exception as e:
        add_message(f"Koneksi terputus: {e}")


def handle_tcp_event(event: dict):
    global my_id, arena_w, arena_h, max_hp
    global game_over, winner_text, phase, ready_sent, restart_sent

    t = event.get("type")

    if t == "init":
        my_id = event["your_id"]
        arena_w = event["arena_w"]
        arena_h = event["arena_h"]
        max_hp = event["max_hp"]
        add_message(f"Kamu Player {my_id}. Menunggu lawan...")

    elif t == "waiting":
        phase = "waiting"
        ready_sent = False
        restart_sent = False
        add_message(event.get("message", "Menunggu player lain..."))

    elif t == "lobby":
        phase = "lobby"
        game_over = False
        ready_sent = False
        restart_sent = False
        winner_text = ""
        add_message(event.get("message", "Lobby. Tekan R untuk Ready."))

    elif t == "lobby_update":
        add_message(event.get("message", "Lobby update"))

    elif t == "start":
        phase = "playing"
        game_over = False
        ready_sent = False
        restart_sent = False
        winner_text = ""
        add_message(event.get("message", "Game dimulai!"))

    elif t == "hit":
        pid = event["player_id"]
        hp = event["hp"]
        if pid == my_id:
            add_message(f"Kamu terkena! HP: {hp}/{max_hp}")
        else:
            add_message(f"Lawan terkena! HP lawan: {hp}/{max_hp}")

    elif t == "shield_block":
        pid = event.get("player_id")
        add_message("Shield kamu menahan bola!" if pid == my_id else "Shield lawan menahan bola!")

    elif t == "powerup_spawn":
        add_message(f"Power-up muncul: {event.get('kind', '-')}")

    elif t == "powerup_taken":
        pid = event.get("player_id")
        kind = event.get("kind")
        add_message(f"Kamu ambil power-up: {kind}" if pid == my_id else f"Lawan ambil power-up: {kind}")

    elif t == "dash":
        if event.get("player_id") == my_id:
            add_message("Dash!")

    elif t == "cooldown":
        add_message(f"{event.get('skill', 'Skill')} cooldown: {event.get('remaining', 0)}s")

    elif t == "restart_update":
        add_message(event.get("message", "Restart update"))

    elif t == "gameover":
        phase = "gameover"
        game_over = True
        restart_sent = False
        w = event.get("winner")
        if w == "disconnect":
            winner_text = "Lawan disconnect. Kamu menang!"
        elif w == my_id:
            winner_text = "🏆 KAMU MENANG!"
        elif w == "draw":
            winner_text = "DRAW!"
        else:
            winner_text = "KAMU KALAH..."
        add_message("Tekan R untuk restart match.")

    elif t == "server_full":
        add_message(event.get("message", "Server penuh."))


def send_ready_or_restart():
    global ready_sent, restart_sent

    if phase == "lobby" and not ready_sent:
        send_tcp_event({"type": "ready"})
        ready_sent = True
        add_message("Ready dikirim. Nunggu lawan...")

    elif phase == "gameover" and not restart_sent:
        send_tcp_event({"type": "restart"})
        restart_sent = True
        add_message("Request restart dikirim. Nunggu lawan...")


def send_move(dx, dy):
    if not connected or my_id is None or phase != "playing":
        return

    data = json.dumps({
        "type": "move",
        "player_id": my_id,
        "dx": dx,
        "dy": dy
    }).encode()

    try:
        udp_sock.sendto(data, (SERVER_IP, UDP_PORT))
    except Exception:
        pass


def get_my_player():
    for p in game_state.get("players", {}).values():
        if p.get("id") == my_id:
            return p
    return None


def send_throw(target_x, target_y):
    global last_local_throw

    if not connected or my_id is None or phase != "playing":
        return

    now = time.time()
    if now - last_local_throw < 0.15:
        return
    last_local_throw = now

    p = get_my_player()
    if not p:
        return

    send_tcp_event({
        "type": "throw",
        "dx": target_x - p["x"],
        "dy": target_y - p["y"]
    })


def send_dash(dx, dy):
    global last_local_dash

    if not connected or my_id is None or phase != "playing":
        return

    now = time.time()
    if now - last_local_dash < 0.15:
        return
    last_local_dash = now

    send_tcp_event({"type": "dash", "dx": dx, "dy": dy})


def recv_udp():
    global game_state, phase, arena_w, arena_h, max_hp

    while True:
        try:
            data, _ = udp_sock.recvfrom(8192)
            state = json.loads(data.decode())
            if state.get("type") == "state":
                game_state = state
                phase = state.get("phase", phase)
                arena_w = state.get("arena_w", arena_w)
                arena_h = state.get("arena_h", arena_h)
                max_hp = state.get("max_hp", max_hp)
        except Exception:
            pass


def draw_text_center(screen, font, text, y, color=WHITE):
    txt = font.render(text, True, color)
    screen.blit(txt, (arena_w // 2 - txt.get_width() // 2, y))


def draw_ui(screen, font):
    y = 10
    p = get_my_player()
    items = [f"Phase: {phase.upper()}", f"Player: {my_id or '-'}"]
    if p:
        items += [
            f"Throw CD: {p.get('throw_cd', 0):.1f}s",
            f"Dash CD: {p.get('dash_cd', 0):.1f}s",
            f"Shield: {'ON' if p.get('shield') else '-'}",
            f"Speed: {p.get('speed_boost', 0):.1f}s" if p.get("speed_boost", 0) > 0 else "Speed: -"
        ]

    for item in items:
        txt = font.render(item, True, WHITE)
        screen.blit(txt, (10, y))
        y += 20


def draw_arena(screen, font, font_big):
    screen.fill(BG)

    pygame.draw.rect(screen, GRAY, (0, 0, arena_w, arena_h), 2)
    pygame.draw.line(screen, (40, 40, 60), (arena_w // 2, 0), (arena_w // 2, arena_h), 1)

    if not game_state:
        draw_text_center(screen, font, "Menunggu state dari server...", arena_h // 2)
        return

    for pu in game_state.get("powerups", []):
        kind = pu.get("kind", "heal")
        color = POWERUP_COLORS.get(kind, YELLOW)
        pygame.draw.circle(screen, color, (int(pu["x"]), int(pu["y"])), 15)
        pygame.draw.circle(screen, WHITE, (int(pu["x"]), int(pu["y"])), 15, 2)
        label = font.render(POWERUP_LABELS.get(kind, "?"), True, BLACK)
        screen.blit(label, (int(pu["x"]) - label.get_width() // 2, int(pu["y"]) - label.get_height() // 2))

    for ball in game_state.get("balls", []):
        pygame.draw.circle(screen, YELLOW, (int(ball["x"]), int(ball["y"])), 10)
        pygame.draw.circle(screen, ORANGE, (int(ball["x"]), int(ball["y"])), 10, 2)

    for p in game_state.get("players", {}).values():
        pid = p["id"]
        px, py = int(p["x"]), int(p["y"])
        color = PLAYER_COLORS.get(pid, WHITE)

        if p.get("shield"):
            pygame.draw.circle(screen, PURPLE, (px, py), 31, 3)
        if p.get("speed_boost", 0) > 0:
            pygame.draw.circle(screen, CYAN, (px, py), 27, 2)

        pygame.draw.circle(screen, color, (px, py), 22)
        pygame.draw.circle(screen, WHITE, (px, py), 22, 2)

        label = font.render(f"Player {pid}" + (" (You)" if pid == my_id else ""), True, WHITE)
        screen.blit(label, (px - label.get_width() // 2, py - 42))

        if phase == "lobby":
            r = "READY" if p.get("ready") else "WAIT"
            rc = GREEN if p.get("ready") else RED
            rt = font.render(r, True, rc)
            screen.blit(rt, (px - rt.get_width() // 2, py - 60))

        if phase == "gameover":
            r = "RESTART" if p.get("restart") else "NO RESTART"
            rc = GREEN if p.get("restart") else RED
            rt = font.render(r, True, rc)
            screen.blit(rt, (px - rt.get_width() // 2, py - 60))

        hp = p.get("hp", max_hp)
        bar_w, bar_h = 54, 7
        bx, by = px - bar_w // 2, py + 30
        pygame.draw.rect(screen, GRAY, (bx, by, bar_w, bar_h))
        fill = int(bar_w * hp / max_hp)
        bc = GREEN if hp > 2 else RED
        pygame.draw.rect(screen, bc, (bx, by, fill, bar_h))
        pygame.draw.rect(screen, WHITE, (bx, by, bar_w, bar_h), 1)

    draw_ui(screen, font)

    msg_y = arena_h - 145
    for i, msg in enumerate(messages[-6:]):
        txt = font.render(msg, True, YELLOW)
        screen.blit(txt, (10, msg_y + i * 20))

    guide = "WASD/Arrow: gerak | Klik: lempar | SHIFT: dash | R: ready/restart | Q: keluar"
    txt = font.render(guide, True, GRAY)
    screen.blit(txt, (arena_w // 2 - txt.get_width() // 2, arena_h - 24))

    if phase in ["waiting", "lobby"]:
        overlay = pygame.Surface((arena_w, arena_h), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 145))
        screen.blit(overlay, (0, 0))
        draw_text_center(screen, font_big, "LOBBY" if phase == "lobby" else "WAITING ROOM", arena_h // 2 - 95, YELLOW)
        text = "Tekan R untuk Ready" if phase == "lobby" else "Menunggu 2 player tersambung..."
        draw_text_center(screen, font, text, arena_h // 2 + 60, WHITE)

    if phase == "gameover":
        overlay = pygame.Surface((arena_w, arena_h), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 165))
        screen.blit(overlay, (0, 0))
        draw_text_center(screen, font_big, winner_text, arena_h // 2 - 50, YELLOW)
        draw_text_center(screen, font, "Tekan R untuk restart. Match mulai lagi kalau dua player setuju.", arena_h // 2 + 15, WHITE)


def main():
    global SERVER_IP, UDP_LOCAL, last_dir_x, last_dir_y

    server = input(f"Alamat server [{SERVER_IP}]: ").strip() or SERVER_IP
    port_input = input(f"UDP port lokal [{UDP_LOCAL}]: ").strip()
    udp_port_local = int(port_input) if port_input else UDP_LOCAL

    SERVER_IP = server
    UDP_LOCAL = udp_port_local

    try:
        connect_to_server()
    except Exception as e:
        print(f"[ERROR] Gagal konek: {e}")
        sys.exit(1)

    threading.Thread(target=recv_udp, daemon=True).start()

    pygame.init()
    screen = pygame.display.set_mode((arena_w, arena_h))
    pygame.display.set_caption("DodgeBall Arena UPDATED + RESTART")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("Arial", 14)
    font_big = pygame.font.SysFont("Arial", 34, bold=True)

    running = True
    while running:
        clock.tick(60)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_q:
                    running = False
                elif event.key == pygame.K_r:
                    send_ready_or_restart()
                elif event.key in [pygame.K_LSHIFT, pygame.K_RSHIFT]:
                    send_dash(last_dir_x, last_dir_y)

            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1 and phase == "playing":
                    mx, my = pygame.mouse.get_pos()
                    send_throw(mx, my)

        if phase == "playing":
            keys = pygame.key.get_pressed()
            dx, dy = 0, 0

            if keys[pygame.K_w] or keys[pygame.K_UP]:
                dy = -1
            if keys[pygame.K_s] or keys[pygame.K_DOWN]:
                dy = 1
            if keys[pygame.K_a] or keys[pygame.K_LEFT]:
                dx = -1
            if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
                dx = 1

            if dx != 0 or dy != 0:
                length = max(math.hypot(dx, dy), 0.001)
                last_dir_x = dx / length
                last_dir_y = dy / length
                send_move(last_dir_x, last_dir_y)

        draw_arena(screen, font, font_big)
        pygame.display.flip()

    pygame.quit()
    try:
        if tcp_sock:
            tcp_sock.close()
    except Exception:
        pass
    sys.exit()


if __name__ == "__main__":
    main()
