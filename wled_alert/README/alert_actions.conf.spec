# Spec for wled_alert's custom alert action.

[wled_led]
param.color = <string>
* The LED color to display.
* Valid values: green, yellow, red, off
* Default: red
* The script falls back to red for any unrecognised value (fail-loud).
