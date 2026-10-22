"""One explicitly requested execution, with no persistent compute kernel."""

import contextlib
import io
import json
import sys


def apply_resource_limits():
    import resource

    def cap(kind, requested):
        _, hard = resource.getrlimit(kind)
        value = requested if hard == resource.RLIM_INFINITY else min(requested, hard)
        resource.setrlimit(kind, (value, value))

    cap(resource.RLIMIT_FSIZE, 8 * 1024 * 1024)
    # Darwin does not offer a reliable RLIMIT_AS cap for Python's VM mappings.
    # Keep the Linux cap; the parent enforces the execution timeout on both OSes.
    if sys.platform.startswith("linux"):
        cap(resource.RLIMIT_AS, 2 * 1024**3)


def run():
    apply_resource_limits()
    from mathnb.model import Block

    from mathnb import Document
    from mathnb_marimo.execution import execute

    blocks = json.load(sys.stdin)["blocks"]
    document = Document([Block(**b) for b in blocks if b.get("type") == "code"])
    document.validate()
    stdout, stderr = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        try:
            result = execute(document)
        except Exception as error:  # noqa: BLE001 - return compile errors to the caller.
            succeeded = False
            cells = {
                "__unattributed__": {
                    "output": "",
                    "error": f"{type(error).__name__}: {error}",
                }
            }
        else:
            succeeded = result.succeeded
            cells = {
                key: {
                    "output": str(cell.output)[:100000]
                    if cell.output is not None
                    else "",
                    "error": (
                        f"{type(cell.error).__name__}: {cell.error}"
                        if cell.error is not None
                        else None
                    ),
                }
                for key, cell in result.cell_results.items()
            }
    print(
        json.dumps(
            {
                "cells": cells,
                "stdout": stdout.getvalue()[-100000:],
                "stderr": stderr.getvalue()[-100000:],
                "succeeded": succeeded,
            },
            ensure_ascii=False,
        )
    )


def main():
    try:
        run()
    except Exception as error:  # noqa: BLE001 - report worker startup failures as JSON.
        print(
            json.dumps(
                {
                    "cells": {
                        "__startup__": {
                            "output": "",
                            "error": f"{type(error).__name__}: {error}",
                        }
                    },
                    "stdout": "",
                    "stderr": "",
                    "succeeded": False,
                }
            )
        )


if __name__ == "__main__":
    main()
