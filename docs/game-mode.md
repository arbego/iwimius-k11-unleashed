# Native HDMI Game Mode

Select the `game-mode` feature to add a switch to the stock Image Mode menu.

The switch uses the native `PictureImpl.setGameMode` API.
It does not use the hidden HDMI Extreme Speed Mode control.
That other control disables keystone correction.

The new switch does not write keystone properties or corner coordinates.
It also leaves `VideoQuickOutputSwitch` unchanged.
The control remains inside the stock settings app.
It requires no helper app, ADB connection, or added background service after installation.

## Use the switch

1. Select the HDMI input.
2. Open Settings.
3. Select Image Quality.
4. Select Image Mode.
5. Find Game Mode below the picture presets.
6. Press OK to turn the mode on or off.

The switch is separate from the colour and contrast presets.
It reads the mode again after each change.
It ignores repeated OK events from a held button.

The native setting applies to the current input.
On the home screen, the row shows `Game Mode (HDMI)`.
Select HDMI before you change it.

## Build

This example keeps the launcher, installer repair, and Quiet Mode changes:

```sh
python k11.py build --backup local/backup --tools local/tools.json --features launcher,installer,quiet-mode,game-mode --output local/build-all
```

See [Build and install](install.md).

## Test status

The user confirmed that the native mode works with keystone correction on HDMI.
API readback changed from `0` to `1`.
The saved keystone flags and coordinates remained unchanged.

The signed menu update passed package and installation checks.
Full menu interaction and reboot tests remain with the user.
No input-lag measurement is available.

Removing the menu update does not reset the native mode.
Turn Game Mode off first if you want to restore the earlier native choice.
