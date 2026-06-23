# Decky Overlay Editor v0.1.4

This Decky Loader plugin edits a custom MangoHud performance overlay config from the Quick Access menu.

## Why this does not directly patch Valve's overlay

Steam's built-in Performance Overlay levels are not exposed as a stable public Decky API. This plugin writes a MangoHud config instead.

## Generated config

Default path:

```text
/home/deck/.config/MangoHud/DeckyOverlayEditor.conf
```

Per-game launch option:

```text
MANGOHUD=1 MANGOHUD_CONFIGFILE=$HOME/.config/MangoHud/DeckyOverlayEditor.conf %command%
```

## v0.1.4 fix

This version adds toast/error-panel reporting for backend callable failures, writes a backend log, and prefers `/home/deck` for config paths. If `get_state` fails, the toast should include the actual Python/Decky error instead of only leaving the panel on Loading.

If the plugin still shows a Python exception, grab the log from Desktop Mode:

```bash
cat ~/homebrew/plugins/decky-overlay-editor/overlay-editor-backend.log
journalctl --user -u plugin_loader.service -n 100 --no-pager
```

## Install

```bash
rm -rf ~/homebrew/plugins/decky-overlay-editor
cd ~/homebrew/plugins
unzip ~/Downloads/decky-overlay-editor-v0.1.4.zip
```

Restart Decky Loader or reboot the Deck.


## v0.1.4

Adds `api_version: 1` to `plugin.json`. This is required by newer Decky/@decky/api callable routing and fixes the Python exception: `api_version 1 or newer is required to call methods with index-based arguments`.
