"""Run one request over a socket, the same handoff the systemd unit uses."""

import json
import socket
import subprocess
import sys
import unittest
from pathlib import Path

RECEIVER = Path(__file__).resolve().parents[1] / "alertmanager" / "notify.py"


def send(*alerts):
    body = json.dumps({"alerts": alerts}).encode()
    request = (
        b"POST /notify HTTP/1.0\r\n"
        + f"Content-Length: {len(body)}\r\n\r\n".encode()
        + body
    )
    client, server = socket.socketpair()
    with client, server:
        client.settimeout(4)
        client.sendall(request)
        result = subprocess.run(
            [sys.executable, "-IB", RECEIVER],
            stdin=server,
            stdout=subprocess.PIPE,
            check=True,
            timeout=6,
            text=True,
        )
        return int(client.recv(512).split()[1]), result.stdout


def message(status="firing", name="CollectorStale"):
    return {
        "status": status,
        "labels": {"service": "sshwatch", "severity": "critical", "alertname": name},
        "annotations": {"summary": "not sent to the journal"},
    }


class Delivery(unittest.TestCase):
    def test_group_is_reduced_to_identifying_labels(self):
        status, log = send(message(), message(status="resolved"))
        self.assertEqual(status, 204)
        self.assertEqual(
            log.splitlines(),
            [
                "firing critical sshwatch CollectorStale",
                "resolved critical sshwatch CollectorStale",
            ],
        )

    def test_invalid_group_is_rejected_before_logging_any_part(self):
        for entry in ({}, message(name="test\nsecond line"), message(name="x" * 65)):
            self.assertEqual(send(message(), entry), (400, ""))

    def test_empty_group(self):
        self.assertEqual(send(), (400, ""))
