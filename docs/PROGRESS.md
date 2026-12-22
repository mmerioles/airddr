# Progress

Mark something done only with proof: a passing test, a clean build, a screenshot.

## Now

- First live run: blocked on macOS Camera permission for the terminal (`make run` exits with "Could not open camera 0").

## Next

- Calibrate in front of the camera and check each arrow lights up in the preview.
- Check the game sees the keys: StepMania/ITGmania may read the keyboard through HID and ignore synthetic presses. Terminal also needs Accessibility permission.
- Check a lifted foot does not read as a step back; from a low camera the two look alike in the image. Mount the camera high and angled down.
- Measure real fps and delay on the status line; a 30 fps camera means about 33 ms between looks.

## Open questions

- If StepMania ignores the keys: use a virtual HID keyboard, or switch to a game that takes normal key events?

## Done

- Zone logic, calibration steps and key diffing: `make test` passes 16 tests, `make lint` clean.
- Pose model loads and runs in about 6 ms per frame on blank frames (no person in view).
