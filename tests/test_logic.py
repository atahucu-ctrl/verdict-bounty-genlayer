"""Unit tests for VerdictBounty's deterministic logic.

The contract file imports `genlayer`, which only exists inside GenVM.
These tests stub that module with the minimum surface the pure helpers
touch, then import the contract source directly -- so what is tested
is byte-for-byte the deployed code, not a copy of it.

Run: python3 -m pytest tests/ -q   (or plain: python3 tests/test_logic.py)
"""
import importlib.util
import sys
import types
from pathlib import Path


def _stub_genlayer():
    gl = types.ModuleType("genlayer")

    class UserError(Exception):
        pass

    class _VM:
        class Return:
            pass

    _VM.UserError = UserError

    class _Public:
        def view(self, fn):
            return fn

        def write(self, fn=None, **_kw):
            return fn if fn else (lambda f: f)

    _Public.write.payable = staticmethod(lambda fn: fn)

    class _GL:
        Contract = object
        vm = _VM()
        public = _Public()

    gl.gl = _GL()
    gl.u256 = int
    gl.Address = str
    gl.TreeMap = dict
    gl.DynArray = list
    sys.modules["genlayer"] = gl


_stub_genlayer()
_spec = importlib.util.spec_from_file_location(
    "verdict_bounty",
    Path(__file__).parent.parent / "contracts" / "verdict_bounty.py",
)
vb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vb)

CRITERIA = [
    {"text": "Demo runs", "weight": 50, "mandatory": True},
    {"text": "README has setup steps", "weight": 30, "mandatory": False},
    {"text": "Tests included", "weight": 20, "mandatory": False},
]


def test_parse_criteria_ok():
    parsed = vb._parse_criteria(
        '[{"text":"a","weight":10,"mandatory":true},{"text":"b"}]')
    assert parsed == [
        {"text": "a", "weight": 10, "mandatory": True},
        {"text": "b", "weight": 1, "mandatory": False},
    ]


def test_parse_criteria_rejects_junk():
    for bad in ["not json", "{}", "[]", '[{"text":""}]',
                '[{"text":"x","weight":0}]', '[{"text":"x","weight":true}]',
                '[{"text":"x","weight":101}]']:
        try:
            vb._parse_criteria(bad)
        except Exception:
            pass
        else:
            raise AssertionError("accepted junk criteria: %r" % bad)


def test_score_weighted():
    assert vb._score(CRITERIA, [True, True, True]) == 100
    assert vb._score(CRITERIA, [True, False, False]) == 50
    assert vb._score(CRITERIA, [False, True, True]) == 50
    assert vb._score(CRITERIA, [False, False, False]) == 0


def test_mandatory_gate():
    # Advisory points can never compensate a failed mandatory criterion.
    assert vb._mandatory_ok(CRITERIA, [True, False, False])
    assert not vb._mandatory_ok(CRITERIA, [False, True, True])


def test_pass_rule():
    # Mirrors submit_work: mandatory AND weighted score >= threshold.
    def passed(verdicts, threshold):
        return vb._mandatory_ok(CRITERIA, verdicts) and \
            vb._score(CRITERIA, verdicts) >= threshold

    assert passed([True, True, False], 80)       # score 80
    assert not passed([True, False, True], 80)   # score 70
    assert not passed([False, True, True], 10)   # mandatory failed


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("all deterministic-logic tests passed")
