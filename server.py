"""
WiFi Heatmap Server
FastAPI + WebSockets + KNN Fingerprinting
"""

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import json, os, math
from datetime import datetime
from collections import defaultdict

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Storage ──────────────────────────────────────────────────────────────────
FINGERPRINT_FILE = "fingerprints.json"
fingerprints: list[dict] = []          # [{room, x, y, signals:{ssid:dbm}}]
connected_clients: list[WebSocket] = []
current_position = {"room": None, "x": 0, "y": 0, "confidence": 0}

def load_fingerprints():
    global fingerprints
    if os.path.exists(FINGERPRINT_FILE):
        with open(FINGERPRINT_FILE) as f:
            fingerprints = json.load(f)
        print(f"[server] Loaded {len(fingerprints)} fingerprints from disk")

def save_fingerprints():
    with open(FINGERPRINT_FILE, "w") as f:
        json.dump(fingerprints, f, indent=2)

load_fingerprints()

# ── KNN Fingerprint Matching ──────────────────────────────────────────────────
def signal_distance(scan: dict, fp_signals: dict) -> float:
    """Euclidean distance in signal space between a live scan and a fingerprint."""
    all_ssids = set(scan.keys()) | set(fp_signals.keys())
    dist = 0.0
    for ssid in all_ssids:
        a = scan.get(ssid, -100)
        b = fp_signals.get(ssid, -100)
        dist += (a - b) ** 2
    return math.sqrt(dist)

def predict_position(scan: dict, k: int = 3) -> dict:
    if not fingerprints:
        return {"room": "unknown", "x": 0, "y": 0, "confidence": 0}

    distances = []
    for fp in fingerprints:
        d = signal_distance(scan, fp["signals"])
        distances.append((d, fp))

    distances.sort(key=lambda x: x[0])
    top_k = distances[:k]

    # Weighted average position
    total_weight = 0
    wx, wy = 0.0, 0.0
    room_votes = defaultdict(float)

    for dist, fp in top_k:
        weight = 1 / (dist + 0.001)
        total_weight += weight
        wx += fp["x"] * weight
        wy += fp["y"] * weight
        room_votes[fp["room"]] += weight

    best_room = max(room_votes, key=room_votes.get)
    confidence = int((room_votes[best_room] / total_weight) * 100)

    # Best match distance for quality indicator
    best_dist = top_k[0][0] if top_k else 999

    return {
        "room": best_room,
        "x": round(wx / total_weight, 2),
        "y": round(wy / total_weight, 2),
        "confidence": confidence,
        "signal_quality": "strong" if best_dist < 20 else "medium" if best_dist < 40 else "weak"
    }

# ── HTTP Endpoints ────────────────────────────────────────────────────────────
@app.get("/")
def index():
    return FileResponse("index.html")

@app.post("/calibrate")
async def calibrate(data: dict):
    """
    Receives: {room, x, y, signals: {ssid: dbm}}
    Stores fingerprint and saves to disk.
    """
    entry = {
        "room": data["room"],
        "x": data["x"],
        "y": data["y"],
        "signals": data["signals"],
        "timestamp": datetime.now().isoformat()
    }
    fingerprints.append(entry)
    save_fingerprints()
    print(f"[calibrate] Saved fingerprint: {data['room']} ({len(data['signals'])} networks)")
    return {"status": "saved", "total": len(fingerprints)}

@app.post("/scan")
async def live_scan(data: dict):
    """
    Receives: {signals: {ssid: dbm}}
    Returns predicted position and broadcasts to all WebSocket clients.
    """
    global current_position
    position = predict_position(data["signals"])
    current_position = position

    # Broadcast to all connected browsers
    dead = []
    for client in connected_clients:
        try:
            await client.send_json({
                "type": "position",
                **position,
                "timestamp": datetime.now().isoformat()
            })
        except Exception:
            dead.append(client)
    for d in dead:
        connected_clients.remove(d)

    return position

@app.get("/fingerprints")
def get_fingerprints():
    summary = defaultdict(int)
    for fp in fingerprints:
        summary[fp["room"]] += 1
    return {"total": len(fingerprints), "by_room": dict(summary)}

@app.delete("/fingerprints")
def clear_fingerprints():
    global fingerprints
    fingerprints = []
    if os.path.exists(FINGERPRINT_FILE):
        os.remove(FINGERPRINT_FILE)
    return {"status": "cleared"}

@app.get("/position")
def get_position():
    return current_position

# ── WebSocket ─────────────────────────────────────────────────────────────────
@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    connected_clients.append(ws)
    print(f"[ws] Client connected. Total: {len(connected_clients)}")
    try:
        # Send current fingerprint status immediately on connect
        summary = defaultdict(int)
        for fp in fingerprints:
            summary[fp["room"]] += 1
        await ws.send_json({
            "type": "init",
            "fingerprints": dict(summary),
            "total": len(fingerprints)
        })
        while True:
            await ws.receive_text()  # keep alive
    except WebSocketDisconnect:
        connected_clients.remove(ws)
        print(f"[ws] Client disconnected. Total: {len(connected_clients)}")

if __name__ == "__main__":
    import uvicorn
    print("🚀 Starting WiFi Heatmap Server at http://localhost:8000")
    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=False)