# Example reporters

[`savedsearches.conf.example`](savedsearches.conf.example) shows the
reporter pattern for four common metric shapes:

| Example | Pattern |
|---|---|
| CPU worst | `max(latest(metric))` across hosts → tier by % |
| Memory worst | `max(used/total)` across hosts → tier by % |
| Disk worst | `max(used_pct)` across (host, mountpoint) pairs above some size threshold → tier by % |
| App error rate | `count(events) earliest=-5m` → tier by count |

All four follow the same shape — adapt the SPL to your data, change the
`reporter` name and `_key` to something stable, and tier-test on the metric
that matters.

## How to use these

These are templates, not a drop-in app. Don't paste them into the
`wled_alert` app's `default/savedsearches.conf` — that file is part of the
installed app and would be overwritten on upgrade. Instead, paste them into
**your own** Splunk app's `local/savedsearches.conf`, e.g.
`$SPLUNK_HOME/etc/apps/search/local/savedsearches.conf`, and customise the
SPL.

The `outputlookup append=false key_field=_key wled_severity_lookup` line at
the bottom of each stanza is what makes it visible to the aggregator —
don't remove it.

## Designing your own reporter

A reporter is any scheduled search that:

1. Computes a single severity tier (`red` / `yellow` / `green`) on each run.
2. Sets `_key` to a stable identifier — the upsert key. Same key every run
   so the row gets overwritten, not appended.
3. Calls `outputlookup append=false key_field=_key wled_severity_lookup`.

That's it. The aggregator handles everything else.

Schedule each reporter as frequently as you want the LED to react. Once per
minute (`cron_schedule = * * * * *`) is a reasonable default — the
aggregator runs at the same cadence, so end-to-end latency from a real
change to the LED reacting is bounded by ~2 minutes (your reporter waits
up to 1 min for its cron, then the aggregator waits up to 1 min for its
cron).

## Stale-reporter handling

The aggregator's `where ts > relative_time(now(), "-5m")` clause means
reporters that haven't checked in for 5+ minutes are excluded from the
aggregate — *not* implicitly treated as "green". This is intentional: if
your CPU reporter crashes, you'd rather see the LED reflect only the
working reporters than have it stay green while CPU is on fire and silent.

If you want longer or shorter tolerance, edit the aggregator's
`-5m` to whatever suits your environment. Match the threshold to your
reporters' worst-case run frequency + a small buffer.
