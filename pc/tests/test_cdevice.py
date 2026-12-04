import subprocess
import unittest

from deck.fake import CDevice, host_command
from tests import test_app, test_link


def host_runs() -> bool:
    try:
        probe = subprocess.run(host_command(), input=b"", capture_output=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return probe.stdout[:1] == b"W"


@unittest.skipUnless(host_runs(), "firmware/build/deck_host가 없다. firmware 폴더에서 make를 돌린다")
class CDeviceLinkTest(test_link.LinkTest):
    device_class = CDevice


@unittest.skipUnless(host_runs(), "firmware/build/deck_host가 없다. firmware 폴더에서 make를 돌린다")
class CDeviceAppTest(test_app.AppTest):
    device_class = CDevice


if __name__ == "__main__":
    unittest.main()
