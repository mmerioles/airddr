# Progress

Mark something done only with proof: a passing test, a clean build, a screenshot.

## Now

- Live check of the perspective floor map and full skeleton model (`airddr/zones.py`, `airddr/pose.py`, `airddr/calibrate.py`): not yet seen running; the agent's shell is usually refused the camera, so the user runs `make run`.

## Next

- Read the status line with a person in view: the full model's delay is unmeasured (budget 33 ms at 30 fps).
- Watch whether a lifted foot or a jump taps "down": a raised foot projects further back on the floor.
- Check the game sees the keys: StepMania/ITGmania may read the keyboard through HID and ignore synthetic presses.

## Open questions

- If StepMania ignores the keys: use a virtual HID keyboard, or switch to a game that takes normal key events?
- If tracking still drops: try the heavy model, or is the whole body not in frame?

## Done

- Pad maths, calibration steps and key diffing: `make test` passes 20 tests, `make lint` clean.
- Perspective pad drawing renders on a synthetic image.
- First version ran live once (camera 640x480 at 30 fps); the user found its projection and foot tracking poor, which led to the rework.
