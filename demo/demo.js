/* Demo UI uses textContent for all user content; no eval or simulated Python. */
(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const page = document.body.dataset.demo;
  document
    .querySelectorAll("[data-run]")
    .forEach((button) => button.addEventListener("click", () => $(button.dataset.run).click()));
  document.addEventListener("keydown", (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
      event.preventDefault();
      $(page === "euler" ? "verify-code" : "review-proof").click();
    }
  });
  function output(id, message, kind = "") {
    $(id).textContent = message;
    $(id).dataset.kind = kind;
  }
  function download(name, value) {
    const url = URL.createObjectURL(
      new Blob([JSON.stringify(value, null, 2)], { type: "application/json" }),
    );
    const link = document.createElement("a");
    link.href = url;
    link.download = name;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  if (page === "euler") {
    const correct = $("code").value;
    const buggy =
      "def solve(limit):\n    # Bug: excludes multiples of both 3 and 5\n    return sum(n for n in range(1, limit)\n               if (n % 3 == 0) ^ (n % 5 == 0))";
    let busy = false,
      version = 0;
    function dirty() {
      version++;
      $("code-state").textContent = "Changes not run";
      $("result-state").textContent = "Output outdated";
      output(
        "euler-output",
        "Inputs changed. Run again; earlier results do not describe the current code.",
      );
      $("console-panel").hidden = true;
    }
    $("code").addEventListener("input", dirty);
    $("limit").addEventListener("input", dirty);
    $("bug-example").addEventListener("click", () => {
      $("code").value = buggy;
      dirty();
    });
    $("reset-code").addEventListener("click", () => {
      $("code").value = correct;
      dirty();
    });
    async function api(path, body) {
      let response;
      try {
        response = await fetch(
          "/api/" + path,
          body
            ? {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(body),
              }
            : {},
        );
      } catch {
        throw new Error(
          "Cannot reach the Python service. Keep bash scripts/start_demo.sh running, then reload its /demo/ address.",
        );
      }
      let result;
      try {
        result = await response.json();
      } catch {
        throw new Error(
          "No workbench API is available. Start the service with bash scripts/start_demo.sh and use the printed /demo/ address.",
        );
      }
      if (!response.ok) {
        const messages = {
          401: "Authentication required. Sign in to the workbench and reload this demo.",
          403: "Computation is disabled or access was denied. Start scripts/start_demo.sh without --no-compute.",
          404: "The compute endpoint is missing. Use scripts/start_demo.sh, not a static HTML server.",
          408: "Python exceeded the execution time limit and was stopped. Check for an infinite loop.",
          409: "Another calculation is running. Wait for it to finish, then try again.",
          413: "The execution input or output is too large.",
          422: "The Python worker could not start or exited unexpectedly. Restart scripts/start_demo.sh to check the pinned dependencies.",
          500: "The server could not complete this request. Restart the demo service and try again.",
        };
        throw new Error(messages[response.status] || `Request failed (HTTP ${response.status}).`);
      }
      return result;
    }
    if (location.protocol === "file:")
      $("connection").textContent = "Static view · Python not connected";
    else
      api("status")
        .then((status) => {
          $("connection").textContent = !status.authenticated
            ? "Sign in to the workbench first"
            : status.compute_enabled
              ? "marimo · On-demand compute"
              : "Compute disabled";
        })
        .catch(() => {
          $("connection").textContent = "Compute service unavailable";
        });
    async function run(verify) {
      if (busy) return;
      const limit = Number($("limit").value);
      if (!Number.isInteger(limit) || limit < 1 || limit > 100000) {
        output("euler-output", "N must be an integer from 1 to 100000.", "error");
        return;
      }
      if (location.protocol === "file:") {
        output(
          "euler-output",
          "Python cannot run from a file URL. Run bash scripts/start_demo.sh, then open the /demo/ address printed in your terminal.",
          "error",
        );
        return;
      }
      busy = true;
      const started = performance.now(),
        runVersion = version;
      ["run-code", "verify-code"].forEach((id) => {
        $(id).disabled = true;
      });
      $("result-state").textContent = "Running in marimo";
      output("euler-output", "Starting an on-demand Python worker…");
      const code = $("code").value;
      const execute =
        `import json as _json\n_demo_result = {"answer": repr(solve(${limit})), "tests": []}\n` +
        (verify
          ? `for _n, _expected in [(1,0),(3,0),(4,3),(6,8),(10,23),(16,60),(100,2318),(1000,233168)]:\n    _actual = solve(_n)\n    _demo_result["tests"].append({"n": _n, "expected": str(_expected), "actual": repr(_actual), "passed": _actual == _expected})\n_m3, _m5, _m15 = (${limit}-1)//3, (${limit}-1)//5, (${limit}-1)//15\n_reference = 3*_m3*(_m3+1)//2 + 5*_m5*(_m5+1)//2 - 15*_m15*(_m15+1)//2\n_actual_current = solve(${limit})\n_demo_result["tests"].append({"n": ${limit}, "expected": str(_reference), "actual": repr(_actual_current), "passed": _actual_current == _reference, "label": "Inclusion–exclusion check for current N"})\n`
          : "") +
        "_json.dumps(_demo_result)";
      try {
        const status = await api("status");
        if (status.demo_version !== "en-2026-10-23.2") {
          throw new Error("An older server is still running. Stop it with Ctrl+C and restart scripts/start_demo.sh, then use the newly printed address.");
        }
        if (!status.authenticated)
          throw new Error("Sign in to the workbench before running Python.");
        if (!status.compute_enabled)
          throw new Error(
            "Computation is disabled. Start bash scripts/start_demo.sh without --no-compute.",
          );
        const result = await api("run", {
          blocks: [
            { id: "d".repeat(32), type: "code", body: code },
            { id: "e".repeat(32), type: "code", body: execute },
          ],
        });
        if (runVersion !== version) {
          output(
            "euler-output",
            "Inputs changed during execution. This result is outdated; run again.",
          );
          $("result-state").textContent = "Output outdated";
          return;
        }
        const consoleText = [result.stdout, result.stderr].filter(Boolean).join("\n");
        $("console-output").textContent = consoleText;
        $("console-panel").hidden = !consoleText;
        if (!result.succeeded) {
          const errors = Object.entries(result.cells)
            .filter(([, cell]) => cell.error)
            .map(
              ([id, cell]) =>
                `${id === "d".repeat(32) ? "Implementation" : id === "e".repeat(32) ? "Call/verification" : "Compilation/setup"} cell: ${cell.error}`,
            );
          throw new Error(errors.join("\n") || "Python execution failed.");
        }
        // A cell's value is independent of stdout: debug prints must not corrupt results.
        const verification = result.cells["e".repeat(32)];
        if (!verification || !verification.output)
          throw new Error(
            "Python did not return a structured verification result. Check that solve(limit) returns a value without terminating the process.",
          );
        const data = JSON.parse(verification.output);
        const passed = data.tests.filter((t) => t.passed).length;
        output(
          "euler-output",
          `solve(${limit}) = ${data.answer}\n` +
            (verify
              ? `Checks: ${passed}/${data.tests.length} passed\n\n` +
                data.tests
                  .map(
                    (t) =>
                      `${t.passed ? "✓" : "✗"} ${t.label || `N=${t.n}`} · expected ${t.expected}, got ${t.actual}`,
                  )
                  .join("\n")
              : "Python executed successfully; verification has not been run."),
          verify && passed !== data.tests.length ? "error" : "success",
        );
        $("code-state").textContent = "Executed";
        $("result-state").textContent =
          `${verify ? (passed === data.tests.length ? "Tests passed" : "Counterexample found") : "Run complete"} · ${((performance.now() - started) / 1000).toFixed(2)}s`;
      } catch (error) {
        if (runVersion !== version) {
          output(
            "euler-output",
            "Inputs changed during execution. Run again to get a current result.",
          );
          $("result-state").textContent = "Output outdated";
        } else {
          output("euler-output", error.message, "error");
          $("result-state").textContent = "Execution failed";
        }
      } finally {
        busy = false;
        ["run-code", "verify-code"].forEach((id) => {
          $(id).disabled = false;
        });
      }
    }
    $("run-code").addEventListener("click", () => run(false));
    $("verify-code").addEventListener("click", () => run(true));
  }
  if (page === "geometry") {
    const original = $("transcription").value;
    let selectedUrl = null;
    const image = $("proof-photo");
    function showPhoto(source) {
      image.onload = () => {
        image.hidden = false;
        $("photo-placeholder").hidden = true;
        $("photo-state").textContent = "Original loaded";
        $("zoom-photo").disabled = false;
      };
      image.onerror = () => {
        image.hidden = true;
        $("photo-placeholder").hidden = false;
        $("photo-state").textContent = "Awaiting original image";
        $("zoom-photo").disabled = true;
      };
      image.src = source;
    }
    showPhoto("assets/geometry-topology-q4.png");
    $("photo-input").addEventListener("change", () => {
      const file = $("photo-input").files[0];
      if (!file) return;
      if (
        !["image/png", "image/jpeg", "image/webp"].includes(file.type) ||
        file.size > 32 * 1024 * 1024
      ) {
        output("photo-note", "Choose a PNG, JPEG, or WebP image no larger than 32 MiB.", "error");
        return;
      }
      if (selectedUrl) URL.revokeObjectURL(selectedUrl);
      selectedUrl = URL.createObjectURL(file);
      showPhoto(selectedUrl);
      $("photo-note").textContent =
        "Local image selected. It is not uploaded or added to the repository; choose it again after reloading.";
    });
    $("zoom-photo").addEventListener("click", () => {
      const zoomed = image.classList.toggle("zoomed");
      $("zoom-photo").textContent = zoomed ? "Collapse image" : "Expand image";
    });
    $("transcription").addEventListener("input", () => {
      $("transcript-state").textContent = "Transcript edited";
      $("review-state").textContent = "Output outdated";
      $("review-steps").hidden = true;
      output(
        "proof-verdict",
        "Transcript changed. The prepared review only applies to the original transcript, not to a new proof.",
      );
    });
    $("review-proof").addEventListener("click", () => {
      if ($("transcription").value !== original) {
        output(
          "proof-verdict",
          "This transcript differs from the prepared original and needs a new human review. This page does not automatically grade an arbitrary edited proof.",
          "error",
        );
        $("review-state").textContent = "Human review required";
        return;
      }
      const inverse = GeometryReview.inverseMod2(0b111),
        product = GeometryReview.multiplyMod2(0b111, inverse);
      if (inverse !== 0b011 || product !== 1) throw new Error("Truncated polynomial check failed");
      output(
        "proof-verdict",
        "Further argument needed.\nComputed check: (1+a+a²)(1+a) = 1 in F₂[a]/(a³).\nThus w(ν)=1+a, with w₄=0. Real rank 2 does not rule out w₂(ν)=a.",
        "error",
      );
      $("review-steps").hidden = false;
      $("review-state").textContent = "Checked · Argument incomplete";
    });
    $("check-obstruction").addEventListener("click", () => {
      try {
        const m = Number($("euler-class").value);
        if (!$("euler-class").value.trim()) throw new Error("Enter an integer");
        const result = GeometryReview.obstruction(m);
        output(
          "obstruction-output",
          `m = ${m}, 3+m² = ${result} ≠ 0.\nFor every integer, m²≥0, so 3+m²≥3. The complete argument does not rely on finite enumeration.`,
          "success",
        );
      } catch (error) {
        output("obstruction-output", error.message, "error");
      }
    });
    $("save-transcript").addEventListener("click", () =>
      download("geometry-topology-review.json", {
        title:
          "User attribution: 2025 S.-T. Yau College Student Mathematics Contests, Geometry & Topology, Problem 4",
        provenance:
          "English translation prepared from the manuscript image; not automatic OCR; problem number not independently verified",
        transcription: $("transcription").value,
        review: $("proof-verdict").textContent,
        reviewAppliesToOriginal: $("transcription").value === original,
        imageIncluded: false,
      }),
    );
  }
})();
