#!/usr/bin/env python3
"""
年会签到与幸运抽奖服务端（Docker / Linux 零第三方依赖版）
支持环境变量：
  PORT     监听端口（默认 8080）
  DATA_DIR 数据持久化目录（Docker 默认 /data）
  HOST_IP  宿主机局域网或公网 IP（用于生成手机可扫的二维码地址）
"""
import argparse
import json
import os
import random
import socket
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get("DATA_DIR", BASE_DIR)
os.makedirs(DATA_DIR, exist_ok=True)
DATA_FILE = os.path.join(DATA_DIR, "data.json")
INDEX_FILE = os.path.join(BASE_DIR, "index.html")
LOCK = threading.Lock()
SERVER_PORT = int(os.environ.get("PORT", "8080"))
PUBLIC_PORT = int(os.environ.get("PUBLIC_PORT", str(SERVER_PORT)))


def get_all_lan_ips():
    ips = []
    env_host = os.environ.get("HOST_IP", "").strip()
    if env_host:
        for item in env_host.split(","):
            ip = item.strip()
            if ip and ip not in ips:
                ips.append(ip)
    for target in ("10.255.255.255", "192.168.1.1", "8.8.8.8"):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect((target, 80))
            ip = s.getsockname()[0]
            s.close()
            if ip and not ip.startswith("127.") and not ip.startswith("169.254.") and ip not in ips:
                ips.append(ip)
        except Exception:
            pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip and not ip.startswith("127.") and not ip.startswith("169.254.") and ip not in ips:
                ips.append(ip)
    except Exception:
        pass
    return ips or ["127.0.0.1"]


def load_data():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return None


def save_data(data):
    tmp = DATA_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, DATA_FILE)


class GalaHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send_json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        clean_path = self.path.split("?")[0].rstrip("/") or "/"
        if clean_path in ("/", "/index.html", "/checkin"):
            with open(INDEX_FILE, "rb") as f:
                content = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(content)
            return

        if clean_path == "/api/state":
            with LOCK:
                data = load_data()
            ips = get_all_lan_ips()
            self._send_json({
                "ok": True,
                "state": data,
                "lanCheckinUrl": f"http://{ips[0]}:{PUBLIC_PORT}/checkin",
                "lanCandidates": [f"http://{ip}:{PUBLIC_PORT}/checkin" for ip in ips]
            })
            return

        self.send_error(404)

    def do_POST(self):
        clean_path = self.path.split("?")[0]
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length) if length > 0 else b"{}"
        try:
            payload = json.loads(raw.decode("utf-8"))
        except Exception:
            self._send_json({"ok": False, "error": "无效的 JSON 请求"}, 400)
            return

        if clean_path == "/api/state":
            with LOCK:
                save_data(payload)
            self._send_json({"ok": True})
            return

        if clean_path == "/api/checkin":
            emp_id = str(payload.get("empId", "")).strip().upper()
            name = str(payload.get("name", "")).strip()
            if not emp_id or not name:
                self._send_json({"ok": False, "error": "请输入工号和姓名"}, 400)
                return

            with LOCK:
                data = load_data()
                if not data or not isinstance(data.get("seats"), list):
                    self._send_json({"ok": False, "error": "请先在电脑大屏打开一次页面初始化配置"}, 400)
                    return

                attendees = data.setdefault("attendees", [])
                for existing in attendees:
                    if str(existing.get("empId", "")).upper() == emp_id:
                        src_type = existing.get("source", "scan")
                        is_preset = src_type in ("preassigned", "batch")
                        if is_preset and not existing.get("scanned"):
                            existing["scanned"] = True
                            existing["checkedInAt"] = datetime.now().strftime("%H:%M:%S")
                            save_data(data)
                            self._send_json({"ok": True, "repeat": False, "preset": True, "record": existing, "state": data})
                            return
                        self._send_json({"ok": True, "repeat": True, "preset": is_preset, "record": existing, "state": data})
                        return

                occupied = {a.get("seatCode") for a in attendees}
                available = [s for s in data["seats"] if not s.get("disabled") and s.get("code") not in occupied]
                if not available:
                    self._send_json({"ok": False, "error": "所有桌号已分配完毕，请联系管理员增加桌数或座位"}, 409)
                    return

                chosen = random.choice(available)
                rec = {
                    "empId": emp_id,
                    "name": name,
                    "seatCode": chosen["code"],
                    "table": chosen.get("table", ""),
                    "checkedInAt": datetime.now().strftime("%H:%M:%S"),
                    "source": "scan",
                    "scanned": True
                }
                attendees.append(rec)
                save_data(data)
                self._send_json({"ok": True, "repeat": False, "record": rec, "state": data})
            return

        self.send_error(404)


def main():
    global SERVER_PORT, PUBLIC_PORT
    parser = argparse.ArgumentParser(description="年会抽奖与签到服务端")
    parser.add_argument("--port", type=int, default=SERVER_PORT, help="监听端口")
    parser.add_argument("--no-browser", action="store_true", help="无头模式（Docker 默认）")
    args = parser.parse_args()
    SERVER_PORT = args.port
    if "PUBLIC_PORT" not in os.environ:
        PUBLIC_PORT = SERVER_PORT
    ips = get_all_lan_ips()
    print(f"[annual-lottery] Listening on 0.0.0.0:{SERVER_PORT}, data={DATA_FILE}", flush=True)
    print(f"[annual-lottery] Check-in URL: http://{ips[0]}:{PUBLIC_PORT}/checkin", flush=True)
    ThreadingHTTPServer(("0.0.0.0", SERVER_PORT), GalaHandler).serve_forever()


if __name__ == "__main__":
    main()
