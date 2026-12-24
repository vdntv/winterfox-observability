# Winterfox runbook

Start with the [collector view](https://sshwatch.vedantbarse.dev/?view=pipeline). Run the commands below on the monitored host. All times in Prometheus and Grafana are UTC.

## Reader

**CollectorStale** means Prometheus can scrape SSHWatch and read the database, but the journal reader is replaying or its heartbeat has expired. The condition must persist for 30 seconds.

```sh
curl -fsS http://127.0.0.1:8743/api/pipeline
systemctl status sshwatch-collector
sudo journalctl -u sshwatch-collector --since '-10 min'
```

A quiet journal is normal. Check `catching_up`, journal permissions, disk space and the configured SSH unit. Give replay time to finish. If the reader exited, correct the reported error and restart `sshwatch-collector`. Confirm that the heartbeat advances twice and health is 200. A gap records a missed check-in. Rotation determines whether all entries can be recovered.

## Scrape

**ScrapeFailed** fires after 45 seconds of failed scrapes. Find the target and last error first.

```sh
curl -fsS http://127.0.0.1:9090/api/v1/targets
curl -fsS http://127.0.0.1:9743/metrics | head
systemctl status sshwatch winterfox-prometheus winterfox-alertmanager
```

Check the listening address and the unit journal. If the API is healthy and the metrics listener is missing, check `SSHWATCH_METRICS_PORT` and restart only the API after correcting the configuration. A crashed Prometheus cannot alert on itself. Verify the listener independently after maintenance.

## Database

**DatabaseUnavailable** means the scrape itself worked but SQLite reads failed for 30 seconds. **DatabaseGrowth** means the reporting database grew by over 64 MiB in an hour for five minutes running.

```sh
df -h /srv/apps/sshwatch
sudo du -sh /srv/apps/sshwatch/data
sudo journalctl -u sshwatch -u sshwatch-collector --since '-15 min'
```

Compare event volume and replay activity. Check traversal permissions for `sshwatch-web`, ownership of the database and space for the WAL. Avoid removing the WAL or the alias key. For corruption, follow [SSHWatch recovery](https://github.com/vdntv/sshwatch/blob/main/docs/operations.md#diagnose-and-recover). Verify the database gauge and the public totals after recovery.

## Jail

**JailLogStale** means the SSH reader is current but its last successful read of the Fail2Ban log is more than a minute old for two minutes.

```sh
sudo fail2ban-client status sshd
sudo ls -l /var/log/fail2ban.log*
systemctl show sshwatch-collector -p SupplementaryGroups
```

Check the log destination and rotation permissions. Compare the current jail and the last read time in Pipeline. A missing release in the log cannot establish whether a block is still active.

## Traffic

**UnusualRejections** compares the last completed hour to twice the 95th percentile of covered hours from the preceding week, with a floor of ten. It requires a live reader and at least 72 historical hours.

Open that hour in [Pipeline](https://sshwatch.vedantbarse.dev/?view=pipeline). Compare distinct IPs, recurring usernames, incident timelines and corresponding jail actions. Check coverage before drawing conclusions. A volume alert alone establishes neither a successful login nor a need for a firewall change.

## Requests

**APIErrors** covers more than 5% server errors for two minutes. **SlowReads** covers fewer than 95% of reads completing in 500 ms for five minutes. Both use five-minute windows and require traffic equivalent to at least 20 requests. Health checks are excluded. The latency objective also excludes exports.

Check the API dashboard by route, response class and CPU. Select a latency marker or run `scripts/trace`. Compare the HTTP span with SQLite execution and incident grouping. The SQL timer excludes row iteration. If loopback is fast but the public page is slow, check Nginx and network timing separately. Confirm the affected ratio recovers under comparable traffic.

## Delivery

**NotificationFailure** means an Alertmanager webhook delivery failed in the last ten minutes. The failure can also prevent the warning from arriving. Check both services directly.

```sh
systemctl status winterfox-notify.socket winterfox-alertmanager
journalctl -t winterfox-alert --since '-1 hour' -o cat
sudo journalctl -u winterfox-alertmanager --since '-10 min'
```

Check port 9095, the `/notify` path and the labels `service`, `severity` and `alertname`. Test a [drill](drills.md) and confirm both the firing and resolved lines. The receiver records only status and those three labels. There is no external notification channel.
