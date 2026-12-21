# Bug log

Real bugs found while building SignalMind: how each was found, the cause, and the fix
(with commits). Several were found by the automated `/code-review` passes on PRs #2–#9.

| # | Bug | Found by | Cause | Fix |
|---|---|---|---|---|
| 1 | `SumoSimulation.join()` crashed with `TypeError: 'Event' object is not callable` | first run of `test_sumo_integration` | Our attribute `self._stop` (a `threading.Event`) shadowed `threading.Thread._stop()`, which `join()` calls internally | Renamed to `_stop_event` (branch 5) |
| 2 | `min_green: 0` in a policy was silently replaced by 10 s | code review of PR #9 | `float(arg or DEFAULT)`: `0.0` is falsy, so `or` chose the default | Fall back only when the argument is `None` (`835ee1f`) |
| 3 | `TelemetryRecord` rejected RESCO's observation (the simulator would crash on its first step) | code review of PR #3 | RESCO returns an `int64` numpy array; we accepted only `list`/`tuple` and Python `int`/`float` | Accept array-likes and `numbers.Integral/Real`, and store plain Python values (`6ce8a61`) |
| 4 | A blank agent name left an intersection pre-empted while SUMO never heard of it | code review of PR #4 | `apply_command` changed the state *before* building the `IssuedCommand` that validates the agent | Build and validate the envelope first; the grid is unchanged on every error (PR #4) |
| 5 | A non-editable `pip install .` could let RESCO delete other packages' folders in site-packages | code review of PR #2 | RESCO's `config.py` runs `shutil.rmtree` on `*build/*dist/*.egg-info` next to its package at import time | `vendored_resco_dir()` refuses to import RESCO from anywhere but `vendor/resco`, or when something there would be deleted (`6adb117`) |
| 6 | A deeply nested condition crashed `load_policy` with `RecursionError` | code review of PR #7 | ANTLR's recursive-descent parser and our recursive visitor overflow the stack | Catch `RecursionError` and return a `PolicyError` (PR #7) |
| 7 | Any vehicle's `ReleasePreemption` released another ambulance's hold inside the simulator | code review of PR #5 | The simulator stored only the phase of a hold | Store `(phase, vehicle)` and ignore releases from other vehicles (PR #5) |
| 8 | The sample policy's congestion trigger never fired | running the full system | `pressure > 12`, but on grid4x4 total pressure is −2 at the median and at most 9 | Threshold measured and set to `> 4` (`294eb54`) |
| 9 | The cooldown race test was flaky (failed only in the full suite) | full `pytest` runs | Whether two threads interleaved between check and set depended on the scheduler (it changed once torch was loaded) | A barrier forces the interleaving, so the test is deterministic (`0433c9a`) |
| 10 | RESCO's own runner failed on grid4x4 | the vendoring spike | Upstream bug: `route: grid4x4` names no file, and torch ≥ 2.6 refuses RESCO checkpoints (`weights_only`) | Workarounds in our code and arguments; vendored files unchanged (`vendor/resco/README.md`) |
| 11 | One ambulance took 1440 s instead of 283 s with the EmvAgent, and background delay rose 57% | the full-hour run of `scripts/evaluate.py` | After a re-route changed the ambulance's turn at a junction it had already pre-empted, the hold kept the old phase: the ambulance waited at red behind its own hold, and cross traffic was blocked too | Track the held phase per junction and re-issue Preempt when the turn changes (`4d1f8f0`); all five ambulances then improve (mean −44%) |
