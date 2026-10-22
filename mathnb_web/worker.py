"""One explicitly requested execution, with no persistent compute kernel."""

import contextlib
import io
import json
import sys


def main():
    import resource

    from mathnb.model import Block

    resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024 * 1024, 8 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3, 2 * 1024**3))
    from mathnb import Document
    from mathnb_marimo.execution import execute

    blocks = json.load(sys.stdin)["blocks"]
    document = Document([Block(**b) for b in blocks if b.get("type") == "code"])
    document.validate()
    stdout, stderr = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        result = execute(document)
        cells = {
            key: {
                "output": str(cell.output)[:100000] if cell.output is not None else "",
                "error": str(cell.error) if cell.error else None,
            }
            for key, cell in result.cell_results.items()
        }
    print(
        json.dumps(
            {
                "cells": cells,
                "stdout": stdout.getvalue()[-100000:],
                "stderr": stderr.getvalue()[-100000:],
                "succeeded": result.succeeded,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
