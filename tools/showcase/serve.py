"""python serve.py : shows the website made by web.py --local at http://127.0.0.1:8917, with the models beside it on 8918."""
import functools
import http.server
import os
import threading

D = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "downloads"))


class Files(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript"}

    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(self, *a):
        pass


http.server.ThreadingHTTPServer.request_queue_size = 200
for port, folder in ((8918, "models"), (8917, "site")):
    s = http.server.ThreadingHTTPServer(("127.0.0.1", port), functools.partial(Files, directory=os.path.join(D, folder)))
    threading.Thread(target=s.serve_forever, daemon=port != 8917).start()
