import pandas as pd
import pytest
from sklearn.metrics import cohen_kappa_score

from dupskills.agent_error import LABELS, error_estimate, wilson


def test_wilson():
    low, high = wilson(12, 12)
    assert low == pytest.approx(0.7575, abs=1e-3) and high == pytest.approx(1.0)
    assert wilson(0, 0) == (None, None)


def _frame():
    rows = [
        # stratum, final, agent
        ("strong", "primary", "primary"),
        ("strong", "primary", "secondary"),
        ("strong", "secondary", "secondary"),
        ("strong", "secondary", "not_relevant"),
        ("strong", "not_relevant", "not_relevant"),
        ("weak", "secondary", "secondary"),
        ("weak", "secondary", "secondary"),
        ("weak", "not_relevant", "secondary"),
        ("weak", "not_relevant", "not_relevant"),
        ("weak", "primary", "primary"),
    ]
    return pd.DataFrame(rows, columns=["stratum", "final_label", "agent_label"])


def test_error_estimate():
    df = _frame()
    est = error_estimate(df)
    assert est["labels"] == list(LABELS)
    overall = est["overall"]
    assert overall["n"] == 10
    # rows = final, columns = agent, order not_relevant, secondary, primary
    assert overall["confusion"] == [[2, 1, 0], [1, 3, 0], [0, 1, 2]]
    assert overall["accuracy"] == pytest.approx(0.7)
    primary = overall["per_class"]["primary"]
    assert (primary["precision"], primary["recall"]) == (1.0, pytest.approx(2 / 3))
    assert (primary["n_agent"], primary["n_final"]) == (2, 3)
    assert overall["kappa"] == pytest.approx(cohen_kappa_score(df.final_label, df.agent_label))
    assert overall["kappa_linear"] == pytest.approx(
        cohen_kappa_score(
            df.final_label.map(LABELS.index), df.agent_label.map(LABELS.index), weights="linear"
        )
    )
    assert est["strong"]["n"] == 5 and est["weak"]["n"] == 5
    assert est["weak"]["per_class"]["primary"]["precision"] == 1.0
