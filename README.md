# OpenClaw Gateway Tool

A desktop GUI for managing the OpenClaw AI Gateway via Windows Scheduled Tasks. Dark red theme, system tray support, real-time health monitoring.

---

## Features

- **Start / Stop / Restart** the OpenClaw gateway through Windows Scheduled Tasks
- **Health monitoring** — TCP port probe + HTTP health check (every 5s)
- **Graceful shutdown** — sends `/__openclaw__/shutdown` REST call before force-kill
- **System tray** — minimizes to tray on close, right-click menu for quick actions
- **Single instance** — socket lock prevents duplicate launches
- **Persistent logging** — auto-rotate, 7-day retention
- **Admin detection** — warns when not running as administrator
- **Dark red theme** — CustomTkinter with full component customization

---

## Architecture

```
┌────────────────────────────────────────────────────────────────┐
│                    Gateway Tool (Tkinter GUI)                   │
│                                                                │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │            Status Monitor (polling loop 5s)               │  │
│  │  TCP connect(127.0.0.1:18789) → /healthz HTTP check      │  │
│  └──────────────────────┬───────────────────────────────────┘  │
│                         │                                      │
│  ┌──────────────────────▼───────────────────────────────────┐  │
│  │             Service Control Layer                         │  │
│  │                                                           │  │
│  │  Start → schtasks /Run /TN "OpenClaw Gateway"             │  │
│  │  Stop  → schtasks /End + POST /__openclaw__/shutdown     │  │
│  │  Restart→ End → Shutdown → Start (4-step)                │  │
│  │  Status→ schtasks /Query + port probe                    │  │
│  └──────────────────────┬───────────────────────────────────┘  │
│                         │                                      │
│  ┌──────────────────────▼───────────────────────────────────┐  │
│  │           Windows Scheduled Task                          │  │
│  │           "OpenClaw Gateway"                             │  │
│  └──────────────────────────────────────────────────────────┘  │
│                         │                                      │
│                         ▼                                      │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │           OpenClaw Gateway Process (port 18789)           │  │
│  └──────────────────────────────────────────────────────────┘  │
└────────────────────────────────────────────────────────────────┘
```

## Prerequisites

- **Python 3.10+**
- OpenClaw gateway installed (provides `openclaw` CLI + Windows scheduled task `"OpenClaw Gateway"`)
- Windows (uses `schtasks.exe`, `taskkill`, `wmic`)

## Installation

```bash
pip install customtkinter pystray Pillow
```

## Usage

```bash
cd src
python gateway_gui.py
```

Buttons:
- **Start** — triggers the scheduled task
- **Stop** — ends task + sends HTTP shutdown signal
- **Restart** — 4-step clean restart: stop gateway → shutdown → start
- **Status** — queries `schtasks /Query` for task status
- **Browser** — opens `http://127.0.0.1:18789`
- **Clear Log** — clears the in-app log display

## Run as Administrator

Right-click → "Run as administrator". The tool detects admin status on startup.

## Build Standalone EXE

```bash
pip install pyinstaller
cd src
pyinstaller --onefile --windowed --name "OpenClawGateway" `
  --add-data "dark-red.json;." `
  --hidden-import pystray --hidden-import PIL `
  gateway_gui.py
```

Output: `dist/OpenClawGateway.exe`

## Project Structure

```
openclaw-gateway-tool/
├── src/
│   ├── gateway_gui.py               # Main application
│   ├── dark-red.json                 # CustomTkinter theme
│   └── gateway-restart-worker.bat    # CLI restart helper
├── README.md
├── LICENSE
└── .gitignore
```

## How the Restart Works (4-Step)

```
[1/4] schtasks /End → stops the running gateway process
[2/4] POST /__openclaw__/shutdown → graceful HTTP shutdown
[3/4] taskkill (cleanup) → clean up any remaining processes
[4/4] schtasks /Run → start fresh
```

## License

MIT
