"""Handle one Alertmanager webhook on a socket passed by systemd."""

import json
import re
import socket
from http.server import BaseHTTPRequestHandler


class Notification(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        try:
            size = int(self.headers["Content-Length"])
            if self.path != "/notify" or not 0 < size <= 65536:
                raise ValueError
            payload = json.loads(self.rfile.read(size))
            messages = []
            for alert in payload["alerts"]:
                labels = alert["labels"]
                parts = (
                    alert["status"],
                    labels["severity"],
                    labels["service"],
                    labels["alertname"],
                )
                if not all(
                    re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", part) for part in parts
                ):
                    raise ValueError
                messages.append(" ".join(parts))
            if not messages:
                raise ValueError
        except (KeyError, ValueError, TypeError):
            self.send_error(400)
            return
        for message in messages:
            print(message, flush=True)
        self.send_response(204)
        self.end_headers()


if __name__ == "__main__":
    with socket.socket(fileno=0) as connection:
        connection.settimeout(5)
        Notification(connection, connection.getpeername(), None)
