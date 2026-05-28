# wled_alert

Custom Splunk alert action that POSTs a colour preset to a WLED-controlled LED.

See the top-level repo [README.md](../README.md) for the full how-to,
including the recommended worst-of-N aggregator pattern and example
reporter saved searches.

## Quick reference

| Path | Purpose |
|---|---|
| `bin/wled_led.py` | Alert action handler — the only place the WLED logic lives. |
| `default/wled.conf` | WLED endpoint URL. Override in `local/wled.conf`. |
| `default/alert_actions.conf` | Registers the `wled_led` alert action with Splunk. |
| `default/collections.conf` | KV Store `wled_severity` schema. |
| `default/transforms.conf` | Lookup binding for the KV Store. |
| `default/savedsearches.conf` | The aggregator scheduled search. Reporter examples in the repo's `examples/`. |
| `default/data/ui/views/wled_status.xml` | Visibility dashboard — current state per reporter + aggregator history. |

## Smoke test

```sh
echo '{"configuration":{"color":"green"}}' | \
  $SPLUNK_HOME/bin/splunk cmd python3 \
    $SPLUNK_HOME/etc/apps/wled_alert/bin/wled_led.py
```

LED → green. Stderr → `wled_led: set color=green via <url>`. Exit 0.
