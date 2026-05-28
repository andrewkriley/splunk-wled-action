# Spec for wled.conf — operator configuration of the WLED endpoint.

url = <string>
* The full URL to the WLED JSON state endpoint.
* Example: http://wled.local/json/state
* Example: http://192.168.1.50/json/state
* Default: http://wled.local/json/state
* Override by copying default/wled.conf to local/wled.conf and editing.
* Alternatively, set the WLED_URL environment variable on the Splunk host
  (env var takes precedence over both conf files).
