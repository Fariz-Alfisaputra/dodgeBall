# DodgeBall Restart + No FastAPI

Versi ini menambahkan restart match dari client dan web tanpa restart server/cmd.

## Dependency

Pygame client:

```bash
py -m pip install pygame
```

Web server tanpa FastAPI:

```bash
py -m pip install websockets
```

> Catatan: `websockets` itu beda dengan `fastapi`. Kalau file masih `from fastapi import FastAPI`, berarti file itu memang masih butuh FastAPI. Versi ZIP ini tidak pakai FastAPI.

## Cara Run

Terminal 1:

```bash
py server.py
```

Terminal 2:

```bash
py web_server.py
```

Browser:

```text
http://127.0.0.1:8000
```

Terminal 3 untuk pygame client:

```bash
py client.py
```

Port:
- Web client: 5010
- Pygame client: 5002 atau 5003

## Restart Match

Setelah game over:
- Di pygame client tekan `R`
- Di web tekan `R` atau tombol `Ready / Restart`

Match akan reset kalau 2 player setuju restart.
Server tidak perlu ditutup.
CMD tidak perlu restart.
