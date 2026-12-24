# BlockTales and Krita

Krita builds layered pages from the pages the Blender composer laid out: paint layers
(Screentone or Colour, Lines in Multiply, Frames), a vector layer of **editable balloons** and a
vector layer of **editable lettering**, saved as `.kra`, plus Krita's own PNG render.
It also runs a **finishing pass** with Krita's own filters (manhwa: brown line tint, glow, per-panel
light, colour grade, warm balance, sharpen; manga: ink levels, sharpen), each as its own layer, and
makes the **cover** for Roblox videos (`kritarunner_cover.py`, `blocktales_bridge/cover.py`).

## Headless (tested on Linux with Krita 5.2.2)

Nothing to install: BlockTales runs `kritarunner` (next to `krita.exe`, or set its path on the
integrations page) with `PYTHONPATH` pointing at this folder:

    kritarunner -s kritarunner_pages -f main <request.json>

On Linux without a display it is wrapped in `xvfb-run`. Not tested on Windows.

## Inside a running Krita (bridge plugin, UNTESTED)

Use this if your Krita has no kritarunner.

1. Copy `blocktales_bridge.desktop` and the `blocktales_bridge/` folder into Krita's
   `pykrita` folder (Krita: Settings → Manage Resources → Open Resource Folder → `pykrita`).
2. Create `blocktales_bridge/bridge_dir.txt` containing the bridge folder shown on the
   BlockTales integrations page (default: `<BlockTales>/data/krita-bridge`).
3. Restart Krita → Settings → Configure Krita → Python Plugin Manager → enable **BlockTales Bridge** → restart Krita.
4. Keep Krita open while a `krita.compose` step runs.

## Your drawings (`kritarunner_drawings.py`)

In manga and manhwa jobs you draw the characters in the job's `drawings/panel-NN.psd` files. When you approve the drawing
step, Krita opens each file, hides the layers named `GUIDE ...` and exports the rest with transparency. Your files are
only read, never saved.
