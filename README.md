# splunk-wled-action

A Splunk custom alert action that drives a [WLED](https://kno.wled.ge/)-controlled
LED from saved-search alerts. Designed to make a *physical* LED reflect Splunk's
view of system health — green when things are calm, yellow when something needs
attention, red when something's broken.

The app ships with a recommended **worst-of-N aggregator pattern** so the LED
reflects the worst current state across N independent reporters, not just
whichever alert fired most recently.

## Why use this instead of a generic webhook?

- **One URL, in one place.** The WLED endpoint is configured once
  (`default/wled.conf` → `local/wled.conf`). Every saved-search just specifies
  the color it wants; the URL never leaks into individual alert configurations.
- **Worst-of-N semantics built in.** If three independent alerts watch CPU,
  memory, and disk, and CPU is red while memory recovers to green, the LED
  *stays red* until CPU also recovers. The aggregator handles that math; you
  add reporters as one-line stanzas.
- **Pure stdlib Python.** No `pip install`, no virtualenv, no dependencies —
  ships with what Splunk already bundles.

## Quick install

1. **Clone or download** this repo.
2. **Build the tarball:**
   ```sh
   ./build.sh
   ```
   Produces `dist/wled_alert-<version>.tar.gz`.
3. **Install in Splunk:** Splunk Web → Apps → Manage Apps → Install app from
   file → upload the tarball. Restart Splunk when prompted.
4. **Configure your WLED endpoint:**
   ```sh
   cp $SPLUNK_HOME/etc/apps/wled_alert/default/wled.conf \
      $SPLUNK_HOME/etc/apps/wled_alert/local/wled.conf
   # then edit local/wled.conf and set url = http://<your-wled-ip-or-host>/json/state
   ```
   Reload the app or restart Splunk so the new config takes effect.
5. **Smoke test from the command line:**
   ```sh
   echo '{"configuration":{"color":"green"}}' | \
     $SPLUNK_HOME/bin/splunk cmd python3 \
       $SPLUNK_HOME/etc/apps/wled_alert/bin/wled_led.py
   ```
   Your LED should turn green. Stderr will say `wled_led: set color=green`.

## Using the alert action in a saved search

Any saved search can drive the LED directly. Add to its stanza in
`savedsearches.conf`:

```ini
[My Disk Full Alert]
search = ... your SPL that returns rows when something is wrong ...
cron_schedule = */5 * * * *
enableSched = 1
counttype = number of events
relation = greater than
quantity = 0
action.wled_led = 1
action.wled_led.param.color = red
```

Valid colors: `green`, `yellow`, `red`, `off`. (Or extend `PRESETS` in
`bin/wled_led.py` to add your own — see [Customizing](#customizing-colors-and-effects).)

That's the simplest pattern — one alert, one color. **But:** if you have
multiple alerts driving the same LED, the *last one to fire* wins. A memory
alert firing "green" will overwrite a still-broken CPU alert's "red". Most
people don't want that — they want the LED to reflect *overall* health.

That's what the worst-of-N pattern is for.

## Recommended pattern: worst-of-N

```
┌──────────────┐  ┌──────────────┐  ┌──────────────┐
│ CPU reporter │  │ Mem reporter │  │ Disk reporter│   ← N independent
│ every 1 min  │  │ every 1 min  │  │ every 1 min  │     saved searches
└──────┬───────┘  └──────┬───────┘  └──────┬───────┘
       │                 │                 │
       └─── outputlookup append=false key_field=_key ───┘
                         │
                         ▼
              ┌───────────────────────┐
              │   wled_severity KV    │   ← one row per reporter
              │  Store collection     │     (upserted, not appended)
              └───────────┬───────────┘
                          │
                          ▼
              ┌───────────────────────┐
              │  WLED Aggregator      │   ← runs every 1 min:
              │  scheduled search     │     reads KV Store, filters
              └───────────┬───────────┘     to fresh rows, picks
                          │                 max(severity), fires
                          ▼                 wled_led with color
                ╔══════════════════╗
                ║   wled_led       ║   ← custom alert action,
                ║   alert action   ║     POSTs RGB preset to WLED
                ╚════════╤═════════╝
                         │
                         ▼
                    http://<wled>/json/state
```

Each reporter is a Splunk scheduled search that computes its current severity
tier (`red`/`yellow`/`green`) for one metric and **upserts** one row to a KV
Store collection keyed by the reporter's name. The aggregator runs every
minute, reads the KV Store, filters to recently-updated rows (default: last
5 min, so stale reporters drop out), picks `max(severity)`, and fires the
`wled_led` alert action with that color.

**Adding a new metric is one new saved search.** The aggregator and alert
action never need to change.

The app ships with a working aggregator + KV Store collection out of the box.
Example reporter SPL lives in [`examples/savedsearches.conf.example`](examples/savedsearches.conf.example);
copy stanzas into your own `savedsearches.conf` and adapt the SPL to your
metrics.

See [`examples/README.md`](examples/README.md) for a walk-through of the
example reporters.

## Customizing colors and effects

The `PRESETS` dict in `bin/wled_led.py` maps color names to WLED JSON state
payloads:

```python
PRESETS = {
    "green":  {"seg": [{"col": [[0, 255, 0]]}]},
    "yellow": {"seg": [{"col": [[255, 255, 0]]}]},
    "red":    {"seg": [{"col": [[255, 0, 0]]}]},
    "off":    {"seg": [{"col": [[0, 0, 0]]}]},
}
```

Each value is a [WLED JSON API](https://kno.wled.ge/interfaces/json-api/) state
payload. You can add brightness (`bri`), effects (`fx`), palettes (`pal`),
segments — anything the JSON API supports. For example, a flashing critical
state:

```python
"critical_flash": {
    "seg": [{"col": [[255, 0, 0]], "fx": 12, "sx": 200, "ix": 255}],
    "bri": 255,
}
```

Reference: [WLED JSON state object](https://kno.wled.ge/interfaces/json-api/#contents-of-the-state-object).

## Customizing aggregator thresholds

The default aggregator runs every minute and considers KV Store rows updated
in the last 5 minutes. To change either, edit `default/savedsearches.conf`'s
`[WLED Aggregator]` stanza:

- `cron_schedule = * * * * *` → change to `*/2 * * * *` for every 2 min, etc.
- `| where ts > relative_time(now(), "-5m")` → change `-5m` to a longer or
  shorter freshness window.

## Troubleshooting

### LED isn't changing color

Check the alert action's stderr (Splunk routes it to `_internal`):

```spl
index=_internal sourcetype=splunkd wled_led earliest=-15m
| rex field=_raw "(?<msg>wled_led: .*)"
| where isnotnull(msg)
| sort - _time
| table _time, msg
```

You'll see lines like `wled_led: set color=green` (success) or
`wled_led: POST to http://... failed: ...` (network/firewall issue).

### Aggregator isn't firing

```spl
index=_internal sourcetype=scheduler savedsearch_name="WLED Aggregator" earliest=-1h
| stats count, latest(_time) as last_fired
| eval last_fired = strftime(last_fired, "%F %T")
```

If `count` is 0, the saved search probably isn't enabled. Splunk Web →
Settings → Searches, reports, and alerts → find "WLED Aggregator" → ensure
"Enabled" is on.

### KV Store is empty

```spl
| inputlookup wled_severity_lookup
```

If empty, no reporters are writing. Either no reporters are configured yet
(see `examples/` for samples to copy), or the existing reporters aren't
firing. Same scheduler troubleshooting as above.

### Splunk says the alert action returned exit code 2

The script's stdin payload was empty or malformed JSON. Most common cause:
`payload_format = json` is missing from `alert_actions.conf` — Splunk falls
back to XML and the script can't parse it. Check the deployed
`alert_actions.conf` includes `payload_format = json` (it does by default;
this only bites if you've manually edited it).

## License

[MIT](LICENSE) — do whatever you want with this, including commercial use,
no warranty.

## Contributing

Issues and PRs welcome. This is a small app intentionally — if you have an
idea that significantly grows the scope (Home Assistant integration, multi-
LED support, MQTT, etc.), open an issue first to discuss.

`main` is protected: direct pushes are blocked, every change lands via a
pull request, and the `build` CI check must be green before merging.

## Releasing

Versions follow [SemVer](https://semver.org/) and the changelog follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/). The version in
`wled_alert/default/app.conf` is the single source of truth — the release
workflow refuses to publish a tag that disagrees with it.

To cut a release:

1. On a branch, bump `version = X.Y.Z` in **both** stanzas of
   `wled_alert/default/app.conf` (`[id]` and `[launcher]`).
2. Add a `## [X.Y.Z] — <short title>` section to `CHANGELOG.md` describing
   the changes.
3. Open a PR, get the `build` check green, merge to `main`.
4. Tag the merge commit and push the tag:
   ```sh
   git checkout main && git pull
   git tag -a vX.Y.Z -m "vX.Y.Z"
   git push origin vX.Y.Z
   ```
5. The `Release` workflow runs, verifies the tag matches `app.conf`, builds
   the tarball, and creates a GitHub Release whose notes are the matching
   `CHANGELOG.md` section, with `wled_alert-X.Y.Z.tar.gz` attached.
