from aerx.formatting import fmt_rate


def test_fmt_rate():
    assert fmt_rate(1.0) == '1×'
    assert fmt_rate(0.8) == '0,8×'
    assert fmt_rate(1.75) == '1,75×'
    assert fmt_rate(2) == '2×'
