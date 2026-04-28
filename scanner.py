"""
WiFi Live Scanner (FINAL STABLE VERSION)
Continuously scans WiFi and sends data to server
"""

import pywifi
import time
import requests
import sys

SERVER = "http://localhost:8000"
SCAN_INTERVAL = 2.5  # seconds between scans


# ── WIFI SCAN ─────────────────────────────
def get_wifi_scan():
    wifi = pywifi.PyWiFi()
    interfaces = wifi.interfaces()

    if not interfaces:
        print("❌ No WiFi interface found")
        sys.exit(1)

    iface = interfaces[0]

    # Start scan
    iface.scan()
    time.sleep(2.5)

    results = iface.scan_results()

    # Retry if empty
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
            # Keep strongest signal
            if ssid not in signals or r.signal > signals[ssid]:
                signals[ssid] = r.signal

    return signals


# ── CHECK SERVER + CALIBRATION ─────────────────────────────
def check_calibration():
    try:
        r = requests.get(f"{SERVER}/fingerprints", timeout=3)
        data = r.json()

        if data["total"] == 0:
            print("❌ No calibration data found!")
            print("   Run: python calibrate.py first")
            sys.exit(1)

        print(f"✅ Found {data['total']} fingerprints across {len(data['by_room'])} rooms")
        for room, count in data["by_room"].items():
            print(f"   • {room}: {count} samples")

    except Exception:
        print("❌ Cannot reach server at localhost:8000")
        print("   Run: python server.py")
        sys.exit(1)


# ── MAIN LOOP ─────────────────────────────
def main():
    print("\n" + "=" * 50)
    print("  🎮 WiFi HEATMAP — LIVE TRACKING MODE")
    print("=" * 50)

    check_calibration()

    print("\n🚀 Live tracking started!")
    print("   Open http://localhost:8000")
    print("   Walk around — dot moves in real time")
    print("   Press Ctrl+C to stop\n")

    scan_count = 0

    while True:
        try:
            signals = get_wifi_scan()

            if len(signals) < 3:
                print("⚠️ Weak scan, skipping...")
                continue

            r = requests.post(
                f"{SERVER}/scan",
                json={"signals": signals},
                timeout=5
            )

            if r.status_code == 200:
                pos = r.json()
                scan_count += 1

                room = pos.get("room", "?")
                conf = pos.get("confidence", 0)

                print(f"[{scan_count:04d}] 📍 {room:<20} confidence: {conf}%")

            else:
                print(f"❌ Server error: {r.status_code}")

        except KeyboardInterrupt:
            print("\n🛑 Tracking stopped.")
            sys.exit(0)

        except Exception as e:
            print(f"⚠️ Error: {e}")

        time.sleep(SCAN_INTERVAL)


if __name__ == "__main__":
    main()