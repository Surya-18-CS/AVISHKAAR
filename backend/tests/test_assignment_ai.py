import json

from app.services import assignment_ai


def test_rejects_representative_not_in_eligible_keys(monkeypatch):
    monkeypatch.setattr(assignment_ai.settings, "OPENAI_API_KEY", "test-api-key")

    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                "choices": [{
                    "message": {
                        "content": json.dumps({
                            "assignments": [{"lead_key": "L1", "rep_key": "R999"}]
                        })
                    }
                }]
            }

    monkeypatch.setattr(assignment_ai.requests, "post", lambda *_args, **_kwargs: FakeResponse())
    choices, source = assignment_ai.choose_representative_keys({
        "leads": [{"lead_key": "L1", "eligible_rep_keys": ["R1"]}],
        "representatives": [{"rep_key": "R1"}],
    })

    assert choices == {}
    assert source == "Rules fallback"


def test_openai_request_failure_uses_rules_fallback(monkeypatch):
    monkeypatch.setattr(assignment_ai.settings, "OPENAI_API_KEY", "test-api-key")

    def fail_request(*_args, **_kwargs):
        raise assignment_ai.requests.RequestException("network unavailable")

    monkeypatch.setattr(assignment_ai.requests, "post", fail_request)
    choices, source = assignment_ai.choose_representative_keys({
        "leads": [{"lead_key": "L1", "eligible_rep_keys": ["R1"]}],
        "representatives": [{"rep_key": "R1"}],
    })

    assert choices == {}
    assert source == "Rules fallback"
