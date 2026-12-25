# Winterfox observability

[Case study](https://sshwatch.vedantbarse.dev/observability) · [SSHWatch](https://github.com/vdntv/sshwatch) · [Live reader status](https://sshwatch.vedantbarse.dev/?view=pipeline) · [Dashboards](grafana/dashboards) · [Runbook](docs/runbook.md)

I stopped the SSHWatch reader in an isolated copy of the service. The API kept serving reports and Prometheus still showed `up = 1`. For just over half a minute even the health check was green. The last heartbeat was still fresh.

That’s why I watch three things separately on Winterfox. Can Prometheus scrape the process? Can the process read SQLite? Is the journal reader checking in?

![Observed times from stopping the reader and the API to receiving their firing and resolved notifications](docs/drills.svg)

[How to repeat both drills](docs/drills.md)

## A gap in the graph

The reader panel showed 99.94%. Two samples were four and a half minutes apart. In the four complete minutes between them, SQLite had recorded 24 check-ins and three new rejections.

![The reader dashboard on Winterfox. The collection path has a gap just after 14:30 UTC on 24 December.](docs/screens/reader.png)

[How I checked the missing samples](docs/case-study.md) · [Prometheus queries](docs/screens/prometheus.png) · [API and storage](docs/screens/api.png) · [Jaeger trace](docs/screens/trace.png)

## What runs where

- **Winterfox** runs Prometheus, Alertmanager and Jaeger alongside SSHWatch. Prometheus scrapes every 15 seconds. Alertmanager writes state changes to the system journal through a socket-activated receiver.
- **Grafana** can run on a workstation over SSH. The [reader dashboard](grafana/dashboards/reader.json) covers collection, gaps and hourly rejections. The [API dashboard](grafana/dashboards/api.json) breaks down latency, errors, CPU and memory.
- **OpenTelemetry** samples API requests and records the database calls within them. Select a trace marker on a latency chart to open the request in Jaeger. The 256-trace buffer is deliberately short on a 1 GB host.

## Open the dashboards

With the [server installed](docs/setup.md), run these commands on a Linux x86-64 workstation. Substitute your SSH destination.

```sh
scripts/fetch dist grafana
scripts/view operator@server
```

Open [Grafana](http://127.0.0.1:3000/) in a browser. In a second terminal, `scripts/trace` finds a recent sampled request. Ctrl+C closes Grafana and the tunnel. No monitoring port is public.

## Service objectives

| Signal | Target | What counts |
| --- | --- | --- |
| Reader availability | 99.5% over 7 days | Scrape succeeds, SQLite is readable and the reader is current |
| Read latency | 95% within 500 ms over 5 minutes | API reads, excluding health checks and exports |

The ratios use available samples. A stopped Prometheus cannot measure its own downtime. The API timer starts inside the application, so DNS, TLS and Nginx are outside the measurement.

[Recording rules](prometheus/recording.yml) · [Alert tests](prometheus/tests/alerts.yml) · [Setup and recovery](docs/setup.md) · [License](LICENSE)
