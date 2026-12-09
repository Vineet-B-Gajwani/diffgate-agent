import os
import urllib.request

print("files visible:", os.listdir("/"))
print("is .env reachable:", os.path.exists("/DevPilot/.env"))
try:
    urllib.request.urlopen("https://example.com", timeout=5)
    print("NETWORK WORKS")
except Exception as e:
    print("network blocked:", type(e).__name__, getattr(e, "reason", e))