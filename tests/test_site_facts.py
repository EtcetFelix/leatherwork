import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).parent.parent


def test_the_site_states_what_the_engine_and_the_items_say_now() -> None:
    result = subprocess.run(
        [sys.executable, "site/scripts/site_facts.py", "--check"],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
