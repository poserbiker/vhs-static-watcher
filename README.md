# VHS Static Watcher

Automatically stops OBS recording when your VHS tape runs out and the screen fills with static/snow. Auto-resumes when video comes back. No more babysitting each tape!

## How It Works

1. **Watches your screen** (or a specific region) where the video is displayed
2. **Auto-starts recording** when video appears (new tape or after static) - no need to click record!
3. **Detects VHS static** using color analysis - real video has color, static is grayscale
4. **Stops OBS** when static is detected for a sustained period (default 5 seconds)
5. **Auto-resumes recording** when video comes back (after static or when you swap tapes)

## Setup

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Enable OBS WebSocket

In OBS Studio:
- Go to **Tools → obs-websocket Settings**
- Enable the WebSocket server (it's on by default in OBS 28+)
- Note the port (default **4455**) and set a password if you use one

### 3. Run the Watcher

```bash
python vhs_static_watcher.py
```

Put in a tape and hit play - recording will auto-start when video appears (after ~2 seconds). When the tape runs out and static appears, recording will stop. Swap tapes and play - it'll start recording again automatically.

## Options

| Option | Default | Description |
|--------|---------|-------------|
| `--region X Y W H` | Full screen | Watch only a specific area (use `pick_region.py` to find coordinates) |
| `--duration` | 5.0 | Seconds of continuous static before stopping |
| `--resume-duration` | 2.0 | Seconds of video before auto-resuming after static |
| `--saturation` | 0.15 | How strict the static detection is (lower = stricter) |
| `--brightness` | 0.08 | Brightness threshold for black screen (resume only when not black) |
| `--password` | "" | OBS WebSocket password |
| `--no-stop` | - | Dry run: print when it would stop, but don't actually stop OBS |
| `--no-auto-resume` | - | Don't auto-start recording (neither on first video nor after static) |
| `--verbose` | - | Print status on every check |

### Examples

**Watch only the OBS preview** (if it's at position 100,100 and is 640x480):
```bash
python vhs_static_watcher.py --region 100 100 640 480
```

**Stop faster** (3 seconds of static):
```bash
python vhs_static_watcher.py --duration 3
```

**Stricter detection** (fewer false positives on grainy footage):
```bash
python vhs_static_watcher.py --saturation 0.1 --saturation-pct 0.6
```

**Disable auto-start** (you start/stop recording manually, script only stops on static):
```bash
python vhs_static_watcher.py --no-auto-resume
```

**Test without stopping** (see if it detects your static correctly):
```bash
python vhs_static_watcher.py --no-stop --verbose
```

## Finding Your Region Coordinates

To watch only the OBS preview (recommended for accuracy), you need the screen coordinates of that area. Use the included helper:

### Using pick_region.py

1. **Install PyAutoGUI** (only needed for this helper):
   ```bash
   pip install pyautogui
   ```

2. **Run the helper:**
   ```bash
   python pick_region.py
   ```

3. **Follow the prompts:**
   - Move your mouse to the **top-left corner** of the OBS preview area, then press Enter
   - Move your mouse to the **bottom-right corner** of the OBS preview area, then press Enter

4. **Copy the output** and use it with the watcher:
   ```bash
   python vhs_static_watcher.py --region 100 100 640 480
   ```
   (Use the exact numbers printed by pick_region.py)

### Alternatives

- Use full screen — it works fine and is simpler; the script downscales for processing
- Use **PowerToys Screen Ruler** or **Snipping Tool** to manually find pixel coordinates

## Troubleshooting

- **"Failed to connect to OBS"** — OBS must be running. Check port (4455) and password in OBS WebSocket settings.
- **Stops too early** — Your footage might be grainy/desaturated. Try `--saturation 0.1` and `--saturation-pct 0.4`
- **Never stops** — Static might have more color than expected. Try `--saturation 0.2` and `--saturation-pct 0.6`
- **Need to tweak** — Use `--no-stop --verbose` to see the detection in real-time
