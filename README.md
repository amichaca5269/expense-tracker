# Expense Tracker

CLI expense tracker with CSV storage and category budgets.

## Files

| File | Purpose |
|------|---------|
| `expense_tracker.py` | Main program |
| `expenses.csv` | Your expenses (created in this folder by default) |
| `budgets.json` | Monthly limits per category |
| `tests/test_expense_tracker.py` | Automated tests |

## Run

```powershell
cd C:\Users\aleja\expense-tracker
python expense_tracker.py
```

## Features

- **Auto-save** — add, edit, and delete save to CSV immediately in the menu
- **Stable IDs** — each expense has a unique `id` for delete/edit
- **Legacy migration** — old CSV files without `id` upgrade automatically (`migrate` command)
- **Filters** — date range, category, description search on list/summary/monthly
- **Monthly report** — totals grouped by `YYYY-MM`
- **Budgets** — set per-category limits; summary shows remaining or over-budget
- **Category normalization** — `food` and `Food` count together
- **Edit & delete** — by full ID or first 8 characters
- **Export backup** — copy CSV to another path
- **Validation** — positive amounts, non-empty categories, skips bad CSV rows
- **Currency label** — `--currency USD` (or other code for display)

## Commands

```powershell
python expense_tracker.py add 24.50 Food "groceries" --date 2026-05-15
python expense_tracker.py list
python expense_tracker.py list --category Food --from 2026-05-01 --to 2026-05-31
python expense_tracker.py summary
python expense_tracker.py monthly
python expense_tracker.py edit <id> --amount 30
python expense_tracker.py delete <id>
python expense_tracker.py budget set Food 100
python expense_tracker.py budget list
python expense_tracker.py migrate
python expense_tracker.py export backup.csv
```

## Tests

```powershell
pip install -r requirements-dev.txt
python -m pytest tests/ -q
```
