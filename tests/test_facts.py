import pytest

from grounded_cv.facts import unsupported

SOURCE = "Rebuilt stock tracking in Excel for 3,200 items: losses down 18% in one year. Built-in Pro Tools rig."


@pytest.mark.parametrize(
    "line",
    [
        "Cut losses by 18% across 3200 items",
        "Tracked 3.2k items in Excel",
        "Cut losses by 18 percent",
        "Rebuilt stock tracking. Trained staff on it",  # a verb may open a second sentence
        "Set up the Pro Tools rig",
        "Led Excel’s rollout",
    ],
)
def test_honest_rewrites_pass(line):
    assert unsupported(line, SOURCE) == []


@pytest.mark.parametrize(
    "line, terms",
    [
        ("Cut losses by 28%", ["28%"]),
        ("Tracked 18 items", ["18"]),  # 18% is not 18
        ("Tracked 3.2 items", ["3.2"]),
        ("Trained twenty-five people", ["twenty", "five"]),
        ("Rebuilt tracking in SAP and excel", ["SAP"]),
        ("Rebuilt tracking in python", ["python"]),
        ("Google project: rebuilt tracking", ["Google"]),
        ("Rebuilt tracking as a certified lead", ["certified"]),
        ("Rebuilt tracking for a Fortune500 firm", ["Fortune500"]),
        ("Rebuilt tracking in 2019 for Acme", ["2019", "Acme"]),
    ],
)
def test_inventions_are_named(line, terms):
    assert unsupported(line, SOURCE) == terms
