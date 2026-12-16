# BlockTales Bridge (Krita plugin) — UNTESTED

Lets BlockTales Studio build layered `.kra` documents while Krita is open.

1. Copy `blocktales_bridge.desktop` and the `blocktales_bridge/` folder into Krita's
   `pykrita` folder (Krita: Settings → Manage Resources → Open Resource Folder → `pykrita`).
2. Create `blocktales_bridge/bridge_dir.txt` containing the bridge folder shown on the
   BlockTales integrations page (default: `<BlockTales>/data/krita-bridge`).
3. Restart Krita → Settings → Configure Krita → Python Plugin Manager → enable **BlockTales Bridge** → restart Krita.
4. Keep Krita open while a `krita.compose` step runs.
