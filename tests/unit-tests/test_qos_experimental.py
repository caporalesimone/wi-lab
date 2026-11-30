"""Swagger marks all of QoS as experimental: a reader of any QoS operation sees it first."""

from wilab.api import API_DESCRIPTION, OPENAPI_TAGS, create_app
from wilab.api.routes.qos_profile import QOS_EXPERIMENTAL_NOTE


def test_every_qos_operation_starts_with_the_experimental_note():
    paths = create_app().openapi()["paths"]
    qos_ops = [op for path, item in paths.items() if "/qos" in path for op in item.values()]
    assert len(qos_ops) == 4
    for op in qos_ops:
        assert op["description"].startswith(QOS_EXPERIMENTAL_NOTE), op["operationId"]


def test_the_qos_tag_and_the_introduction_say_experimental():
    tag = next(t for t in OPENAPI_TAGS if t["name"] == "QoS Profiles")
    assert tag["description"].startswith("**Experimental:**")
    assert "**QoS is experimental.**" in API_DESCRIPTION
