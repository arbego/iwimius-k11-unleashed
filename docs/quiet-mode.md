# Save Quiet Mode

Select the `quiet-mode` feature to keep your Quiet Mode choice after a reboot.
This feature changes both the stock launcher and stock settings app.

The stock runtime value resets during boot.
The patch saves successful Quiet Mode changes in a persistent property.
On the launcher's first resume, it checks the saved choice.
It then uses the original vendor setter when Quiet Mode must be restored.

The stock temperature check remains active.
A blocked restore is not repeated during that boot.
The patch does not change PWM, fan limits, or temperature policy.

During installation, the tool saves the current choice if no saved choice exists.
It marks the current boot as complete.
Thus, installation does not turn Quiet Mode on or off.

## Build

Include `launcher` to keep the added app row:

```sh
python k11.py build --backup local/backup --tools local/tools.json --features launcher,quiet-mode --output local/build-quiet
```

Select all features that you want to keep in the launcher and settings apps.
See [Build and install](install.md).

## Test status

Signed updates passed signature, content, and installation checks on the supported K11.
The installation record showed no change to runtime Quiet Mode.
Full control and reboot tests remain with the user.
