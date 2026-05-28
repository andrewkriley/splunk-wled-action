# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] — Initial release

### Added
- Custom Splunk alert action `wled_led` that POSTs RGB presets to a WLED
  device's JSON state endpoint.
- WLED URL configured via `default/wled.conf` (override in `local/wled.conf`).
- KV Store collection `wled_severity` for the worst-of-N aggregator pattern.
- Aggregator scheduled search that runs every minute, reads the KV Store,
  picks `max(severity)`, and fires `wled_led` with the corresponding color.
- Visibility dashboard showing each reporter's current severity, freshness,
  and the aggregator's most-recent color decision.
- Example reporter saved searches in `examples/savedsearches.conf.example`
  with three template reporters (CPU / memory / disk).
- Pure stdlib Python alert action handler — no `pip install` required.
- `payload_format = json` set in `alert_actions.conf` so Splunk passes the
  modular-alert JSON payload on stdin (not legacy XML).
