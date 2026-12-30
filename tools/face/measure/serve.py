"""Hands pictures to the pages in this folder and stores what they measure. Start it in the folder that holds the pictures."""
import http.server
import json
import os
import urllib.parse


class Handler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "*")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()

    def do_GET(self):
        lists = {
            "/fblist": lambda: [f for f in os.listdir("fb") if f.endswith(".raw")],
            "/people-list": lambda: os.listdir("people"),
            "/eyes-list": lambda: os.listdir("eyes"),
            "/list": lambda: [f[:-4] for f in os.listdir("strips") if f.endswith(".jpg") and not os.path.exists(f"crops/{f[:-4]}.bin")],
        }
        if self.path not in lists:
            return super().do_GET()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(sorted(lists[self.path]())).encode())

    def do_POST(self):
        name = os.path.basename(urllib.parse.unquote(self.path))
        data = self.rfile.read(int(self.headers["Content-Length"]))
        with open(name if name.endswith(".json") else f"crops/{name}", "wb") as file:
            file.write(data)
        self.send_response(204)
        self.end_headers()

    def log_message(self, *_):
        pass


if __name__ == "__main__":
    http.server.ThreadingHTTPServer(("127.0.0.1", 5191), Handler).serve_forever()
