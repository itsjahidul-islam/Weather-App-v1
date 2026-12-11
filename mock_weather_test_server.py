"""A tiny local server that answers like Open-Meteo. Used ONLY for testing offline. Not live weather."""
import json, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

CITIES = {
    "dhaka": dict(id=1185241, name="Dhaka", latitude=23.8103, longitude=90.4125, country="Bangladesh", country_code="BD", timezone="Asia/Dhaka", population=10356500),
    "sylhet": dict(id=1185186, name="Sylhet", latitude=24.8949, longitude=91.8687, country="Bangladesh", country_code="BD", timezone="Asia/Dhaka", population=237000),
    "london": dict(id=2643743, name="London", latitude=51.5085, longitude=-0.1257, country="United Kingdom", country_code="GB", timezone="Europe/London", population=8961989),
}
SAMPLES = {
    23.8103: dict(now=(24.6, 61, 25.1, 0.0, 1, 9.4), code=[1, 2, 3, 61, 0], tmax=[27.3, 27.9, 26.1, 24.8, 26.5], tmin=[17.2, 17.9, 18.4, 19.0, 16.8], rain=[5, 10, 35, 70, 0]),
    24.8949: dict(now=(21.8, 74, 22.0, 0.4, 61, 12.1), code=[61, 63, 3, 2, 1], tmax=[25.0, 24.1, 24.6, 26.0, 26.8], tmin=[16.0, 16.5, 17.2, 16.9, 15.8], rain=[65, 80, 30, 10, 5]),
    51.5085: dict(now=(6.4, 83, 3.1, 0.0, 3, 34.6), code=[3, 61, 63, 3, 2], tmax=[8.1, 7.4, 6.9, 9.2, 10.0], tmin=[3.2, 4.1, 3.8, 2.9, 4.4], rain=[20, 75, 85, 30, 15]),
}
DATES = ["2026-12-05", "2026-12-06", "2026-12-07", "2026-12-08", "2026-12-09"]

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, code, body, ctype="application/json"):
        data = body.encode() if isinstance(body, str) else json.dumps(body).encode()
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)
    def do_GET(self):
        u = urlparse(self.path); q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path == "/v1/search":
            c = CITIES.get(q.get("name", "").strip().lower())
            return self.send(200, {"results": [c], "generationtime_ms": 0.6} if c else {"generationtime_ms": 0.4})
        if u.path == "/v1/forecast":
            lat = round(float(q.get("latitude", 0)), 4)
            if lat not in SAMPLES: return self.send(500, {"error": True, "reason": "sample server has no data here"})
            s = SAMPLES[lat]; n = s["now"]
            return self.send(200, {"latitude": lat, "longitude": float(q["longitude"]), "timezone": "auto", "current": {"time": "2026-12-05T13:00", "interval": 900, "temperature_2m": n[0], "relative_humidity_2m": n[1], "apparent_temperature": n[2], "precipitation": n[3], "weather_code": n[4], "wind_speed_10m": n[5]},
                "daily": {"time": DATES, "weather_code": s["code"], "temperature_2m_max": s["tmax"], "temperature_2m_min": s["tmin"], "precipitation_probability_max": s["rain"]}})
        if u.path == "/v1/slow": time.sleep(2); return self.send(200, {})
        if u.path == "/v1/bad": return self.send(200, "<html>not json</html>", "text/html")
        self.send(404, {"error": True})

def serve(port=8765):
    srv = ThreadingHTTPServer(("127.0.0.1", port), H)
    import threading; threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv
if __name__ == "__main__":
    serve(); time.sleep(3600)
