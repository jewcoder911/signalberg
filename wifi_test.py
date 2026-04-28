import pywifi
import time

wifi = pywifi.PyWiFi()
iface = wifi.interfaces()[0]

iface.scan()
time.sleep(3)  # wait for scan to complete

results = iface.scan_results()

print(f"Found {len(results)} networks:\n")
for network in results:
    print(f"  SSID: {network.ssid:<30} Signal: {network.signal} dBm")