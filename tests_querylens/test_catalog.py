"""Tests for the business-rule catalog and offline example lookup."""

from querylens.catalog import EXAMPLES, RULES, example_for, normalize, retrieve


def test_normalize_lowercases_and_strips_punctuation():
    assert normalize("Top 5 Customers?") == "top 5 customers"
    assert normalize("  Revenue, by-channel! ") == "revenue by channel"
    assert normalize("") == ""


def test_retrieve_always_includes_net_revenue_first():
    for question in ("refund rate", "monthly trend", "something unrelated"):
        rules = retrieve(question)
        assert rules[0]["id"] == "net-revenue"
        assert len(rules) == 3


def test_retrieve_ranks_matching_rule_after_revenue():
    rules = retrieve("What percentage of revenue was refunded?")
    assert rules[1]["id"] == "refund-rate"


def test_retrieve_respects_limit_without_duplicates():
    rules = retrieve("customers regions channels monthly", limit=len(RULES))
    ids = [rule["id"] for rule in rules]
    assert len(ids) == len(RULES)
    assert len(set(ids)) == len(ids)
    assert [rule["id"] for rule in retrieve("revenue", limit=1)] == ["net-revenue"]


def test_example_for_matches_question_and_aliases_case_insensitively():
    assert example_for("What is our total net revenue?")["id"] == "total"
    assert example_for("  AOV! ")["id"] == "aov"
    assert example_for("Sales by Channel")["id"] == "channels"


def test_example_for_unknown_question_returns_none():
    assert example_for("Predict revenue for 2030") is None
    assert example_for("") is None


def test_every_example_is_reachable_by_its_own_question():
    for example in EXAMPLES:
        assert example_for(example["question"])["id"] == example["id"]
