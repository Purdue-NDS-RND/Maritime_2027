"""Test-only ASGI entrypoint mounted into the isolated SITL namespace.

No runtime flag or qualification path in the production application. Permit
only the exact synthetic map mounted read-only by survey_runner, in a
disposable container with the loopback boat and no physical devices.
"""

from pathlib import Path
from app import main, sessions
from app.course_files import load_course
from app.survey_review import validate_evidence

expected = load_course(Path("/fixture.json").read_text())["map"]
validate_evidence(expected)
if not expected["track_report"]["synthetic"]:
    raise ValueError("SITL fixture must be synthetic")


def require_fixture(object_map, draft):
    if object_map != expected:
        raise ValueError("Unexpected map in isolated SITL harness")


sessions.enforce_survey = main.enforce_survey = require_fixture
app = main.app
