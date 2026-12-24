# Two failure drills on Winterfox

Both runs used the installed SSHWatch code and the local SSH journal on 24 December 2026. Each run had its own reader, API, SQLite files, Prometheus and Alertmanager. The public site stayed on its usual processes. The only shared delivery path was the local journal receiver.

![Failure and recovery times](drills.svg)

| Seconds from the start | Reader stopped | API stopped |
| --- | --- | --- |
| Process stopped | 0.0 | 0.3 |
| First observed failure | 31.9 · HTTP 503 | 14.3 · scrape failed |
| Firing notification in journald | 96.7 · CollectorStale | 81.3 · ScrapeFailed |
| First HTTP 200 after restart | 97.3 | 82.4 |
| Resolution in journald | 126.7 | 111.6 |

These are two measurements. The reader’s last check-in preceded the stop, so the 40-second stale threshold was reached after 31.9 seconds in this run. The rule then had to stay true for 30 seconds. Scrape and evaluation boundaries, Alertmanager’s ten-second group wait and the polling interval all affect delivery time.

In the other run, stopping the API took its metrics listener down too. Prometheus marked the scrape down on its next attempt. The alert requires 45 seconds of continuous failure. In both runs the harness restarted its child as soon as it observed a firing notification. A separate check confirmed delivery of the resolution.

## Repeat a drill

Run from the checkout as an ordinary user with journal access, a readable SSHWatch installation and the installed `winterfox-notify.socket`. Run one drill at a time. Allow enough memory for a second copy of the service and monitoring processes.

```sh
scripts/drill reader --app /opt/sshwatch
scripts/drill api --app /opt/sshwatch
journalctl -t winterfox-alert --since '10 minutes ago' -o cat
```

The default application path is `/srv/apps/sshwatch`. The harness looks for the application’s `.venv`. It binds only to loopback, using ports 18873, 19743, 19090 and 19093. It stops only its child processes. A private temporary directory holds the replayed public and private records and is removed on exit. Notifications carry the service label `sshwatch-drill`.

If an assertion fails, check the [runbook](runbook.md). A journal permissions issue can prevent the script from seeing a delivery even if the receiver logged it.
