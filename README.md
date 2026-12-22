<h1 align="center">airddr</h1>

<p align="center">play ddr on your floor with just a camera</p>

airddr tracks your feet with a webcam and presses the arrow keys when you step on four calibrated floor zones.

## Setup

```sh
make setup
make run
```

## Usage

Stand where the camera sees your feet, follow the spoken calibration, then open your game.

```sh
make run                              # calibrate on first run, then play
uv run python -m airddr --calibrate   # calibrate again
```

Keys in the window: `c` calibrate, `p` pause key output, `q` quit.
