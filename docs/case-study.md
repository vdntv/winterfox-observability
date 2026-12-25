# Is SSH quiet, or did the reader stop?

Vedant Barse · Winterfox · 24–25 December 2026 · All times UTC

[Read on SSHWatch](https://sshwatch.vedantbarse.dev/observability) · [Two-page PDF](https://sshwatch.vedantbarse.dev/observability.pdf) · [Check the reader now](https://sshwatch.vedantbarse.dev/?view=pipeline)

I stopped the SSHWatch reader and asked the API for the last hour of rejected logins. It gave me a perfectly reasonable answer. That was the problem.

The reader follows the OpenSSH journal and writes to SQLite. FastAPI opens that database read-only. I like being able to restart the web process while collection carries on. The other way round, a working API can keep serving old data for quite a while.

## How long would it take me to find out?

I ran a second copy on the same 1 GB VM, with separate databases, Prometheus and Alertmanager. I stopped the reader in one run and the API in the other. The public service kept running.

![Two drills. The reader alert reached the journal after 96.7 seconds and the API alert after 81.3 seconds.](drills.svg)

After **31.9 seconds**, `/api/health` returned 503. The report still returned 200. Prometheus could still scrape the API, so `up` was 1.

The reader checks in about every ten seconds, even when there’s nothing to insert. Its last check-in was already a few seconds old when I stopped it. At 40 seconds old the heartbeat expired. The console kept the old reports available and flagged them as stale.

I restarted each process as soon as the alert reached the system journal. In the reader drill I saw a healthy response 0.6 seconds later. The resolution arrived another 29.4 seconds after that. I ran each drill once. The timing depends on where the stop falls between heartbeats, scrapes and rule evaluations.

[Timings and repeat instructions](drills.md) · [Drill script](../scripts/drill) · [Alert rules](../prometheus/alerts.yml)

## The gap inside 99.94%

The next morning I looked at the real service. The first thing I checked was how much of that seven-day window I actually had.

![The Grafana journal reader dashboard. The gap is just after 14:30 in the collection path.](screens/reader.png)

At 06:27:18 on 25 December, Prometheus had just over 21 hours of readings. A good sample requires a successful scrape, a readable database and a current reader. These two queries returned **5,122** and **5,125**.

```promql
sum_over_time(sshwatch:reader_good[7d])
```

```promql
count_over_time(sshwatch:reader_good[7d])
```

[See both results in Prometheus](screens/prometheus.png) · [Recording rules](../prometheus/recording.yml)

There were 5,144 possible 15-second slots between the first and last samples, inclusive. Three stored values were zero. Another **19 were missing**. The average only sees the stored values.

The longest jump was from 14:31:48 to 14:36:18 on 24 December. I checked the four complete minutes in between against SQLite. This is the same table behind [Pipeline](https://sshwatch.vedantbarse.dev/?view=pipeline).

```sql
SELECT time(minute, 'unixepoch') AS utc, polls, ingested
FROM reader_minutes
WHERE minute BETWEEN unixepoch('2026-12-24 14:32:00')
                 AND unixepoch('2026-12-24 14:35:00')
ORDER BY minute;
```

| UTC | Reader check-ins | New rejections |
| --- | ---: | ---: |
| 14:32 | 6 | 3 |
| 14:33 | 6 | 0 |
| 14:34 | 6 | 0 |
| 14:35 | 6 | 0 |

The reader was working inside that gap. I can account for 24 check-ins and three inserts. Those rows alone can’t tell me why Prometheus missed the evaluations or whether every journal entry made it through.

## Four requests, one slow report

![Grafana shows 75% of reads within 500 ms and zero server errors in the five-minute window.](screens/api.png)

The five minutes ending at 06:26:45 on 25 December looked fairly grim in percentage terms. I checked the first and last histogram samples in that window. Only two routes moved.

| Route | All reads | Reads ≤ 500 ms |
| --- | ---: | ---: |
| `/api/pipeline` | 55 → 58 | 55 → 58 |
| `/api/report` | 143 → 144 | 133 → 133 |

All four requests returned 2xx. One report exceeded 500 ms. That alone took the panel down to **75%**. Grafana uses a ratio of rates. The table shows the underlying counter changes.

The [slow read alert](../prometheus/alerts.yml) requires both a ratio below 95% and an estimated 20 or more eligible reads in five minutes. Both conditions must hold for five minutes. Health checks and exports stay out. A single slow request on a quiet morning is still worth investigating, but I don’t need an alert for each one.

## Two requests I could actually trace

[Jaeger found two Pipeline requests](screens/search.png) about three seconds apart, earlier that morning. Both returned 200. Each HTTP span contained twelve SQLite spans.

| Start | HTTP | Sum of SQLite spans |
| --- | ---: | ---: |
| [05:45:02.532](screens/trace-13ms.png) | 13.456 ms | 1.555 ms |
| [05:45:05.791](screens/trace.png) | 5.747 ms | 0.652 ms |

![Jaeger waterfall of the second request, showing the HTTP span and twelve SQLite calls.](screens/trace.png)

The difference in the SQLite spans was only 0.903 ms. My [OpenTelemetry instrumentation](https://github.com/vdntv/sshwatch/blob/main/sshwatch/telemetry.py) stops timing each call when `execute()` returns. I’d measure row fetching and response building before trying to tune any SQL. Neither request explains the slow report.

## What stays on the VM

Prometheus, Alertmanager and Jaeger stay up. I sample about one API request in ten and keep the most recent 256 traces in memory. The spans carry routes and operations. SQL, query strings and login details stay out.

Grafana reached its 340 MiB limit during a dashboard check. That’s a fair chunk of my 1 GB just to find out how much memory I’m using. I [start it when I need it](setup.md#grafana-over-ssh).

The next thing I’d want is a check outside Winterfox. The alert receiver writes to the same VM’s journal. If the whole machine goes away, so does my way of hearing about it.

---

**About the captures** · I rendered the two provisioned dashboards from their saved Prometheus query results, checked the counts against an export of the reader samples and reopened the two sampled requests in Jaeger. The screenshots show the recorded intervals. The monitoring ports stay private. The minute rows roll off after two days, so the table above preserves the numbers I used.
