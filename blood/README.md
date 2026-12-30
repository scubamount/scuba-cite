# Scuba Cite in Blood

On POSIX, a source install builds the checker when Blood is on `PATH`. Both `scuba-cite` and `python3 -m scuba_cite` use the bundled checker by default. If it is missing or cannot start, or you set `SCUBA_CITE_PYTHON=1`, the command uses Python.

To use it in a checkout, run these commands from this folder with Blood 0.0.28:

```sh
make
../scuba_cite/_blood ../example/report.md ../example/sources
../scuba_cite/_blood ../example/report.md ../example/sources --json
```

The example contains errors. Both commands exit 1. Exit 0 means no errors, though a `review words` note can still need a closer look. Exit 2 means nothing could be checked.

The executable reads reports and numbered sources, checks the claims and writes text or JSON. Run it directly to skip Python startup.

`make compare` runs both commands on the example, benchmark reports, altered claims and unusual inputs. It checks stdout, stderr, exit codes and every file in a temporary folder. `python3 -B compare.py --time results.json` also records seven alternating pairs after one warm-up. Each time includes process start and exit.

To include the installed command's launcher, add `--installed "$(command -v scuba-cite)"`. Use a native wheel when measuring the speedup.

Tested on Apple silicon with macOS and Python 3.15.3. The character tables come from that Python version. `unicode.py` regenerates them. Help uses 80 columns. Python can wrap help to another terminal width. The port does not reproduce Python tracebacks from extreme integers or unusual case variants of written numbers. Other operating systems were not tested.
