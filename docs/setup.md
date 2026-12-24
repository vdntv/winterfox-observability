# Running the stack

Winterfox runs [SSHWatch 3.1](https://github.com/vdntv/sshwatch) on Ubuntu 24.04, x86-64. The service name is `sshwatch.service` and the metrics listener is on `127.0.0.1:9743`. The monitoring processes have no read access to SSHWatch’s private archive.

## Install on the server

Check the [release manifest](../scripts/releases) before installation. The download script verifies SHA-256 checksums before extracting each archive. Run it without sudo. The server profile skips the Grafana archive.

```sh
git clone https://github.com/vdntv/winterfox-observability.git
cd winterfox-observability
scripts/fetch dist server
scripts/check dist
sudo scripts/install dist
sudo systemctl enable --now winterfox-notify.socket winterfox-alertmanager.service
sudo systemctl enable --now winterfox-prometheus.service winterfox-jaeger.service
sudo systemctl restart sshwatch.service
```

The last step loads [the metrics and tracing settings](../deploy/sshwatch-web.conf). It briefly restarts the API. The journal reader is independent.

| Location | Contents |
| --- | --- |
| `/opt/winterfox-observability` | Release binaries, promtool and amtool |
| `/etc/winterfox-observability` | Rules, receivers, Jaeger config and dashboard provisioning |
| `/etc/systemd/system/sshwatch.service.d/observability.conf` | API instrumentation settings |
| `/var/lib/winterfox-*` | Service state managed by systemd |
| `/srv/backups/winterfox-observability-*` | Restricted copies of previous configuration and units |

The services bind to loopback and use separate systemd identities. No Nginx or firewall changes are required. Keep these endpoints private. Anyone with local access can query them.

| Listener | Port | Purpose |
| --- | --- | --- |
| SSHWatch | 9743 | Prometheus text and OpenMetrics |
| Prometheus | 9090 | Samples, rules and exemplars |
| Alertmanager | 9093 | Alert grouping and delivery |
| systemd | 9095 | One receiver process per local webhook |
| Jaeger | 4318 | OTLP over HTTP at `/v1/traces` |
| Jaeger | 16686, 16685 | Trace UI, HTTP API and gRPC query service |
| Grafana | 3000 | Optional read-only viewer |

## Verify

```sh
curl -fsS http://127.0.0.1:8743/api/health
curl -fsS http://127.0.0.1:9743/metrics | grep '^sshwatch_collector_live'
curl -fsSG http://127.0.0.1:9090/api/v1/query --data-urlencode 'query=up'
curl -fsS http://127.0.0.1:9093/-/ready
curl -fsS http://127.0.0.1:16686/api/v3/services
```

Allow a scrape interval for the three targets. Jaeger learns the service name after receiving a sampled request. Open the dashboard and use `scripts/trace` to find a retained trace from the past hour. There can be no match when traffic is low or Jaeger has restarted.

Prometheus keeps up to 15 days of blocks with a 512 MB size limit. Its head, write-ahead log and temporary files need extra disk space. The exemplar buffer holds 1,500 entries. Jaeger keeps the latest 256 traces in memory. Neither repository stores live SSH records.

## Grafana over SSH

On a Linux x86-64 workstation with Python 3.12, OpenSSH, curl and tar, use the repository root as your working directory.

```sh
scripts/fetch dist grafana
scripts/view operator@server
```

Replace the destination with an SSH host or configured alias. The launcher forwards ports 9090 and 16686 on loopback and starts an isolated [Grafana viewer](http://127.0.0.1:3000/). It generates temporary credentials, loads the two dashboards and deletes its local state on exit. The viewer role needs no login. Use a trusted workstation with those three local ports free.

Run `scripts/check-dashboards` in another terminal. It loads the provisioned dashboards, checks the trace link and runs each panel query through Grafana. Use `scripts/view` without a destination if both backend ports are already forwarded.

**On Winterfox** I also tested a local viewer. A cold start exceeded 90 seconds under memory pressure. A later start and check of all 30 queries took 42 seconds and reached the 340 MiB service limit. The viewer stays off between sessions.

For this optional setup, run `scripts/fetch dist` to get all four releases and install with `sudo scripts/install dist`. Start `winterfox-grafana.service` manually and forward ports 3000 and 16686 instead. Run `sudo systemctl stop winterfox-grafana` when finished. The unit has a 30-minute runtime limit.

## Updates and rollback

Run `scripts/check /opt/winterfox-observability` from the checkout. For a configuration change use `sudo scripts/install` without an argument. The installer stages the old configuration and units before replacing them. To reload rules, send SIGHUP with `sudo systemctl kill --kill-whom=main --signal=HUP winterfox-prometheus.service`. Verify the rules page and journal afterward. Restart affected services for changes to binaries or units. Stop the optional viewer before replacing its files.

To roll back, check out the previous revision in a clean directory and reinstall its verified releases. Restore any host-specific files from the restricted backup, including `grafana.env` if used. Run `sudo systemctl daemon-reload`, restart the affected units and repeat the checks. Keep Prometheus state separate from configuration backups. Restarting Jaeger discards its trace buffer.

To detach SSHWatch, remove only the `observability.conf` drop-in, reload systemd and restart the API. The stock SSHWatch service still exposes loopback metrics. Set `SSHWATCH_METRICS_PORT=` in `/etc/default/sshwatch-web` to disable them. Stop and disable the monitoring services and notification socket when retiring the stack.
