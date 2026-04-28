"""
WiFi Fingerprint Calibration Script (STABLE VERSION)
"""

import pywifi
import time
import requests
import sys

SERVER = "http://localhost:8000"

ROOMS = [
    {"name": "my_room", "label": "Your Room", "x": 12, "y": 55},
    {"name": "balcony", "label": "Balcony", "x": 5, "y": 75},
    {"name": "entrance", "label": "Entrance", "x": 45, "y": 90},
    {"name": "dining_area", "label": "Dining Area", "x": 45, "y": 55},
    {"name": "kitchen", "label": "Kitchen", "x": 72, "y": 62},
    {"name": "common_washroom", "label": "Common Washroom", "x": 65, "y": 78},
    {"name": "room_1", "label": "Room 1", "x": 20, "y": 20},
    {"name": "room_2", "label": "Room 2", "x": 65, "y": 20},
    {"name": "private_washroom", "label": "Private Washroom", "x": 82, "y": 20},
]

SCANS_PER_ROOM = 5
SCAN_DELAY = 3   # slightly safer

# ── WIFI SCAN ─────────────────────────────────────────────
def get_wifi_scan():
    wifi = pywifi.PyWiFi()
    interfaces = wifi.interfaces()

    if not interfaces:
        print("❌ No WiFi interface found")
        sys.exit(1)

    iface = interfaces[0]

    iface.scan()
    time.sleep(2.5)

    results = iface.scan_results()

    if not results:
        print("⚠️ Empty scan, retrying...")
        time.sleep(1)
        iface.scan()
        time.sleep(2.5)
        results = iface.scan_results()

    signals = {}
    for r in results:
        ssid = r.ssid.strip()
        if ssid:
            if ssid not in signals or r.signal > signals[ssid]:
                signals[ssid] = r.signal

    return signals

# ── SERVER CHECK ─────────────────────────────────────────
def check_server():
    try:
        r = requests.get(f"{SERVER}/fingerprints", timeout=3)
        data = r.json()

        if data["total"] > 0:
            print(f"⚠️ Found {data['total']} fingerprints already.")
            ans = input("Clear them? (y/n): ").lower()
            if ans == "y":
                requests.delete(f"{SERVER}/fingerprints")
                print("✅ Cleared.\n")
    except Exception:
        print("❌ Server not running at localhost:8000")
        print("Run: python server.py")
        sys.exit(1)

# ── CALIBRATION ──────────────────────────────────────────
def calibrate_room(room):
    print(f"\n📍 Go to: {room['label'].upper()}")
    input("Press ENTER when ready...")

    saved = 0

    for i in range(SCANS_PER_ROOM):
        print(f"🔍 Scan {i+1}/{SCANS_PER_ROOM}...", end=" ")

        signals = get_wifi_scan()

        if len(signals) < 3:
            print("⚠️ Too few networks, retrying...")
            continue

        payload = {
            "room": room["name"],
            "x": room["x"],
            "y": room["y"],
            "signals": signals
        }

        try:
            r = requests.post(f"{SERVER}/calibrate", json=payload, timeout=5)

            if r.status_code == 200:
                saved += 1
                print(f"✅ ({len(signals)} networks)")
            else:
                print(f"❌ Server error {r.status_code}")

        except Exception as e:
            print(f"❌ {e}")
            print("⚠️ Retrying in 2s...")
            time.sleep(2)
            continue

        time.sleep(SCAN_DELAY)

    print(f"✔ Done: {room['label']} ({saved}/{SCANS_PER_ROOM})")
    return saved

# ── MAIN ────────────────────────────────────────────────
def main():
    print("\n🎮 WiFi Calibration Mode\n")
    check_server()

    total = 0

    for room in ROOMS:
        total += calibrate_room(room)

    print("\n🎉 Calibration Complete!")
    print(f"Total saved: {total}")
    print("Open http://localhost:8000")

if __name__ == "__main__":
    main()