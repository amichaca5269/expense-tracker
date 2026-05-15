from datetime import date

import pytest

from expense_tracker import (
    Expense,
    add_expense,
    budget_status,
    csv_is_legacy,
    delete_expense,
    filter_expenses,
    monthly_totals,
    normalize_category,
    parse_date,
    resolve_expense_id,
    summary_by_category,
    total_spent,
    update_expense,
    validate_amount,
    validate_category,
)


def test_validate_amount_rejects_zero() -> None:
    with pytest.raises(ValueError):
        validate_amount(0)


def test_validate_amount_rejects_huge() -> None:
    with pytest.raises(ValueError):
        validate_amount(2_000_000)


def test_validate_category_rejects_blank() -> None:
    with pytest.raises(ValueError):
        validate_category("   ")


def test_normalize_category_title_case() -> None:
    assert normalize_category("food") == "Food"


def test_parse_date_defaults_to_today() -> None:
    assert parse_date("") == date.today()


def test_summary_by_category_groups_case_insensitive() -> None:
    expenses = [
        Expense.create(amount=10.0, category="food", description="lunch", expense_date=date(2026, 5, 1)),
        Expense.create(amount=5.0, category="Food", description="coffee", expense_date=date(2026, 5, 2)),
        Expense.create(amount=20.0, category="Transport", description="uber", expense_date=date(2026, 5, 2)),
    ]
    assert total_spent(expenses) == 35.0
    assert summary_by_category(expenses) == {"Food": 15.0, "Transport": 20.0}


def test_filter_by_category_and_search() -> None:
    expenses = [
        Expense.create(amount=10.0, category="Food", description="lunch", expense_date=date(2026, 5, 1)),
        Expense.create(amount=5.0, category="Food", description="coffee", expense_date=date(2026, 5, 2)),
        Expense.create(amount=20.0, category="Transport", description="uber", expense_date=date(2026, 5, 2)),
    ]
    filtered = filter_expenses(
        expenses,
        category="food",
        search="coffee",
        start=date(2026, 5, 1),
        end=date(2026, 5, 31),
    )
    assert len(filtered) == 1
    assert filtered[0].description == "coffee"


def test_monthly_totals() -> None:
    expenses = [
        Expense.create(amount=10.0, category="Food", expense_date=date(2026, 4, 30)),
        Expense.create(amount=5.0, category="Food", expense_date=date(2026, 5, 1)),
    ]
    assert monthly_totals(expenses) == {"2026-04": 10.0, "2026-05": 5.0}


def test_delete_expense() -> None:
    expense = Expense.create(amount=12.5, category="Utilities", description="electric")
    expenses = [expense]
    removed = delete_expense(expenses, expense.expense_id)
    assert removed.amount == 12.5
    assert expenses == []


def test_budget_status() -> None:
    expenses = [
        Expense.create(amount=40.0, category="Food", expense_date=date(2026, 5, 1)),
        Expense.create(amount=10.0, category="Transport", expense_date=date(2026, 5, 2)),
    ]
    rows = budget_status(expenses, {"Food": 50.0, "Transport": 5.0})
    assert rows[0] == ("Food", 50.0, 40.0, 10.0)
    assert rows[1] == ("Transport", 5.0, 10.0, -5.0)


def test_add_expense_normalizes_category() -> None:
    expenses: list[Expense] = []
    add_expense(expenses, Expense.create(amount=12.5, category="utilities", description="electric"))
    assert expenses[0].category == "Utilities"


def test_resolve_expense_id_by_prefix() -> None:
    expense = Expense.create(amount=5.0, category="Food")
    expenses = [expense]
    assert resolve_expense_id(expenses, expense.expense_id[:8]) == expense.expense_id


def test_update_expense() -> None:
    expense = Expense.create(amount=10.0, category="Food", description="lunch")
    expenses = [expense]
    update_expense(
        expenses,
        expense.expense_id,
        Expense(
            expense_id=expense.expense_id,
            expense_date=expense.expense_date,
            amount=12.0,
            category="Food",
            description="dinner",
        ),
    )
    assert expenses[0].amount == 12.0
    assert expenses[0].description == "dinner"


def test_csv_is_legacy_detects_missing_id_column(tmp_path) -> None:
    path = tmp_path / "old.csv"
    path.write_text("date,amount,category,description\n2026-05-01,1,Food,x\n", encoding="utf-8")
    assert csv_is_legacy(str(path)) is True
