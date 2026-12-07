# Stock launcher app row

Select the `launcher` feature to add an app row to the stock home screen.
The row shows installed user apps.
It does not show system apps.

The screen shows four app tiles at one time.
Use Left and Right to see more apps.
Press OK to open an app.

The patch adds a view inside the stock launcher.
It does not install another home app or background service.
It keeps the stock settings buttons and remote controls.

## Move an app

1. Hold OK on an app tile.
2. Use Left or Right to move the tile.
3. Press OK to save its position.

Press Back to cancel the move.
The launcher stores the order in its private app preferences.

## Build

```sh
python k11.py build --backup local/backup --tools local/tools.json --features launcher --output local/build-launcher
```

For all build and install steps, see [Build and install](install.md).

## Test status

App navigation, horizontal scrolling, and app launch worked with the physical remote.
The user also checked that the signed update remains after a reboot.
These checks used the supported K11 firmware.

The reordering code was built and installed on the development device.
A complete remote test of reordering remains with the user.
