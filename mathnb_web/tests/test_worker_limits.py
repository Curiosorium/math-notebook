"""Platform regressions: macOS must not receive Linux's address-space limit."""

import json
import resource
import unittest
from unittest.mock import patch

from mathnb_web import worker


class TestWorkerStartup(unittest.TestCase):
    def test_darwin_does_not_attempt_address_space_limit(self):
        with (
            patch.object(worker.sys, "platform", "darwin"),
            patch.object(
                resource,
                "getrlimit",
                return_value=(resource.RLIM_INFINITY, resource.RLIM_INFINITY),
            ),
            patch.object(resource, "setrlimit") as set_limit,
        ):
            worker.apply_resource_limits()
        set_limit.assert_called_once_with(
            resource.RLIMIT_FSIZE, (8 * 1024**2, 8 * 1024**2)
        )

    def test_linux_keeps_cap_and_respects_inherited_hard_limit(self):
        with (
            patch.object(worker.sys, "platform", "linux"),
            patch.object(resource, "getrlimit", return_value=(1024, 1024)),
            patch.object(resource, "setrlimit") as set_limit,
        ):
            worker.apply_resource_limits()
        self.assertEqual(set_limit.call_count, 2)
        set_limit.assert_any_call(resource.RLIMIT_AS, (1024, 1024))

    def test_startup_failure_is_structured_instead_of_silent_worker_exit(self):
        with (
            patch.object(
                worker,
                "apply_resource_limits",
                side_effect=ValueError("limit unavailable"),
            ),
            patch("builtins.print") as output,
        ):
            worker.main()
        result = json.loads(output.call_args.args[0])
        self.assertFalse(result["succeeded"])
        self.assertIn(
            "ValueError: limit unavailable", result["cells"]["__startup__"]["error"]
        )
