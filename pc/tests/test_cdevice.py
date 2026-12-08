import functools
import subprocess
import sys
import unittest

from deck.fake import CDevice, host_command
from deck.transport import pipe
from tests import test_app, test_link


@functools.cache
def host_runs() -> bool:
    try:
        probe = subprocess.run(host_command(), input=b"", capture_output=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return probe.stdout[:1] == b"W"


class NeedsHost:
    device_class = CDevice

    @classmethod
    def setUpClass(cls):
        if not host_runs():
            raise unittest.SkipTest("firmware/build/deck_host가 없다. firmware 폴더에서 make를 돌린다")
        super().setUpClass()


class CDeviceLinkTest(NeedsHost, test_link.LinkTest):
    pass


class CDeviceAppTest(NeedsHost, test_app.AppTest):
    pass


class CDeviceStartTest(unittest.TestCase):
    def test_host_that_exits_is_reported(self):
        with self.assertRaises(RuntimeError):
            CDevice(pipe()[1], command=[sys.executable, "-c", ""])


if __name__ == "__main__":
    unittest.main()
