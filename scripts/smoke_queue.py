"""Send one job through Redis to the running worker and check that its correlation ID survives."""

import sys

from kyro_api.logs import bind_correlation_id
from kyro_worker.tasks import ping


def main() -> int:
    sent = bind_correlation_id(None)
    received = ping.delay().get(timeout=30)
    print(f"sent {sent}, worker ran with {received}")
    return 0 if received == sent else 1


if __name__ == "__main__":
    sys.exit(main())
