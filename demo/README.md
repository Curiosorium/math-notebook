# Two interactive notebooks

Both demos use a marimo-inspired layout: cells, run buttons, code/output separation,
an outline, and stale-result indicators. All demo text, controls, feedback, and the
geometry transcript are in English. Euler runs through the real marimo runtime.
The complete document workbench is a separate application and retains its existing language.

## Start on your computer

Install Git and Python 3.10+ (3.12 recommended) on macOS, Linux, or Windows with WSL:

```bash
git clone https://github.com/PEP-carboxylase-Rubisco/math-notebook.git
cd math-notebook
bash scripts/start_demo.sh
```

For an existing checkout, run `git pull` first. A private repository requires your
GitHub authentication. The launcher creates `.venv` when needed and checks the
**exact pinned marimo and SymPy versions**, installing requirements when absent or
different. **No Node installation or frontend build is needed for these demos.**

Before opening a port, the launcher executes a real Euler computation. It must print
`PASS: real marimo execution returned 233168`. The page footer identifies this
release as `en-2026-10-23.2`. Startup failures now include their actual exception.

Keep the terminal open. On that same computer, enter this address in your browser:

```text
http://127.0.0.1:2735/demo/
```

Click **Open Euler notebook** or **Open geometry notebook**.
Change the port with `MATHNB_DEMO_PORT=2740 bash scripts/start_demo.sh`.
Press Ctrl+C in the terminal to stop. The default project is `.local/demo-project`;
the demos do not save over your existing notebook.

If the complete workbench is already running, its `/demo/`, `/demo/euler.html`, and
`/demo/geometry.html` routes also work. If you configured an access token, log in
through the built workbench first. Do not use `--no-compute` for Euler execution.

GitHub's HTML file view shows source, not a running Python application. Opening
`demo/index.html` as a local file supports static reading and the geometry checks;
**Euler execution requires the Python service**, not a generic static HTTP server.
Assets are local to this repository; selecting a photo does not upload it.

## Project Euler: edit, run, and verify Python

1. Open **Project Euler** from the gallery.
2. Click **Run & verify**. The default result is `233168`, with `9/9 passed`.
3. Click **Load buggy example**, then **Run & verify** again. The XOR bug omits
   multiples of 15; `N=16` is a counterexample (expected 60, got 45).
4. Restore the correct code or edit `solve(limit)` and N yourself.
5. **Run code** executes once without tests. **Python console output** shows prints
   separately from the returned result. Ctrl/Cmd+Enter runs verification.

Execution uses `/api/run` and two marimo cells: implementation and call/verification.
Eight fixed cases cover boundaries and overlap; a ninth checks the current N with
an independent inclusion–exclusion formula. Finite tests are not a formal proof.
Python runs with the server user's permissions, so use trusted code.

### Execution fix and troubleshooting

The previous demo encoded results in a line printed to stdout. A debug print such
as `print("debug: ", end="")` prepended text to that line, making a correct
calculation appear to fail. The demo now reads JSON from the verification cell's
**return value**, independently of stdout. Debug prints cannot corrupt it.

Malformed Python also used to trigger an internal marimo `NoneType` error during
projection. Syntax is now checked before projection and attributed to the source
cell. Other compilation/setup failures return structured execution errors instead
of a generic worker failure. Exception names are retained even for `AssertionError()`
with an empty message. The launcher checks pinned dependency versions because
successful imports alone do not guarantee compatibility with marimo's internal APIs.

- **Static view / compute service unavailable:** start the launcher and use its
  address; double-clicking HTML or using a static server does not start Python.
- **Computation disabled:** restart without `--no-compute`.
- **Another calculation is running:** wait for it to finish, then run again.
- **SyntaxError / NameError:** correct the implementation and define `solve(limit)`.
- **Worker could not start:** stop and restart `scripts/start_demo.sh` to check pinned
  packages. Keep the exact error if it persists; OS-specific startup errors need
  their own diagnosis. The original user's error was not supplied, so the reproduced
  stdout bug is not assumed to be their only possible failure.

## Geometry & Topology: original, transcript, and proof review

The user attributes the manuscript to Problem 4 of the 2025 S.-T. Yau College
Student Mathematics Contests, Geometry & Topology. The official paper has not been
independently checked. The transcribed statement is:
**ℂP² cannot be immersed in ℝ⁶.**

1. Click **Choose the original photo** to display your saved copy locally, then
   **Expand image** to inspect it.
2. Compare it with the editable English transcript, translated from the Chinese
   manuscript provided in the conversation. This is **not automatic OCR**.
3. Click **Check manuscript steps**. The actual mod-2 calculation gives
   `(1+a+a²)⁻¹=1+a` in `F₂[a]/(a³)`. A rank-2 bundle may have `w₂=a`, so the
   manuscript has not yet established a contradiction.
4. Expand **the Pontryagin and Euler class argument**: `p₁(TCP²)=3h²`,
   `e(ν)=mh`, and `p₁(ν)=m²h²` force `3+m²=0`, impossible for an integer.
5. Try integer values of m. They illustrate the obstruction; the proof uses
   `m²≥0` for every integer, not finite enumeration.
6. Edit the transcript, then **Download transcript & review**. Editing invalidates
   the prepared review. This page does not automatically grade a different proof.

The feedback is a mathematical review of this specific manuscript, not a general
AI proof checker. The original photo remains separate from the transcript.

### Original image status

The image was visible in the conversation, but no downloadable file or readable
local image path was available to the tools. **The original photo is not in Git.**
The page states this clearly and offers local selection, without a synthetic substitute.

Once readable image bytes are available, add the actual PNG at
`demo/assets/geometry-topology-q4.png`. For another format, convert it properly or
update the page's path; do not just rename its extension.

## Reproduce validation

Use a disposable compute-enabled project, not a personal notebook:

```bash
node demo/geometry-review.test.cjs
node scripts/demo_smoke.cjs http://127.0.0.1:2735
```

The browser script requires the repository's Playwright development dependency and
Chromium (`CHROMIUM_PATH` overrides `/usr/bin/chromium`). It checks real marimo
correct/buggy/runtime/syntax/empty-assertion cases, unterminated debug prints,
English UI, mobile layouts, proof-review invalidation, and a real JSON download.
It checks the honest missing-photo state, or the bundled original if present.

## Updating an older Chinese demo on macOS

Stop the old server with Ctrl+C. From the repository directory, run each command
separately and wait for it to finish:

```bash
git pull --ff-only origin main
git log -1 --oneline
MATHNB_DEMO_PORT=2743 bash scripts/start_demo.sh
```

Then open `http://127.0.0.1:2743/demo/`. A fresh port avoids an older process left
running on another port. Confirm that the footer reads `English edition` and
`en-2026-10-23.2`. If Git reports an error, do not skip it; share the exact output.

The worker's 2 GiB address-space cap is now Linux-only: Darwin's address-space
limits are not suitable for this Python runtime. Both platforms retain the
execution timeout and file-size cap. This branch is regression-tested with mocked
platform/resource APIs; actual macOS hardware is not available in the cloud test
environment. The launcher's real calculation on your Mac is the readiness check.
