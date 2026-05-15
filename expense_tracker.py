"""
Personal expense tracker (CLI + CSV storage).
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import uuid
from dataclasses import dataclass
from datetime import date, datetime
from typing import TextIO

DEFAULT_CSV = "expenses.csv"
DEFAULT_BUDGETS = "budgets.json"
FIELDNAMES = ("id", "date", "amount", "category", "description")


@dataclass(frozen=True)
class Expense:
    expense_id: str
    expense_date: date
    amount: float
    category: str
    description: str

    def to_row(self) -> dict[str, str]:
        return {
            "id": self.expense_id,
            "date": self.expense_date.isoformat(),
            "amount": f"{self.amount:.2f}",
            "category": self.category,
            "description": self.description,
        }

    @classmethod
    def from_row(cls, row: dict[str, str], fallback_id: str | None = None) -> Expense:
        expense_id = (row.get("id") or fallback_id or "").strip() or str(uuid.uuid4())
        return cls(
            expense_id=expense_id,
            expense_date=date.fromisoformat(row["date"].strip()),
            amount=float(row["amount"]),
            category=row["category"].strip(),
            description=row.get("description", "").strip(),
        )

    @classmethod
    def create(
        cls,
        *,
        amount: float,
        category: str,
        description: str = "",
        expense_date: date | None = None,
        expense_id: str | None = None,
    ) -> Expense:
        return cls(
            expense_id=expense_id or str(uuid.uuid4()),
            expense_date=expense_date or date.today(),
            amount=amount,
            category=category.strip(),
            description=description.strip(),
        )


def validate_amount(value: float) -> None:
    if value <= 0:
        raise ValueError("Amount must be greater than zero.")
    if value > 1_000_000:
        raise ValueError("Amount seems unreasonably large (max 1,000,000).")


def validate_category(value: str) -> None:
    if not value.strip():
        raise ValueError("Category cannot be empty.")


def normalize_category(value: str) -> str:
    return value.strip().title()


def parse_date(value: str) -> date:
    text = value.strip()
    if not text:
        return date.today()
    try:
        return date.fromisoformat(text)
    except ValueError:
        return datetime.strptime(text, "%m/%d/%Y").date()


def csv_is_legacy(path: str) -> bool:
    if not os.path.isfile(path):
        return False
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader, None)
    if not header:
        return False
    normalized = [cell.strip().lower() for cell in header]
    return "id" not in normalized


def load_expenses(path: str) -> list[Expense]:
    if not os.path.isfile(path):
        return []
    expenses: list[Expense] = []
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for index, row in enumerate(reader, start=1):
            if not row or not row.get("date"):
                continue
            try:
                expenses.append(Expense.from_row(row, fallback_id=str(uuid.uuid4())))
            except (KeyError, ValueError) as exc:
                print(f"Skipping bad row {index}: {exc}", file=sys.stderr)
    return expenses


def migrate_csv(path: str) -> bool:
    """Upgrade legacy CSV (no id column) to the current format. Returns True if migrated."""
    if not csv_is_legacy(path):
        return False
    expenses = load_expenses(path)
    save_expenses(path, expenses)
    print(f"Migrated {path} to current format ({len(expenses)} expense(s), id column added).")
    return True


def export_backup(source: str, destination: str) -> None:
    expenses = load_expenses(source)
    save_expenses(destination, expenses)
    print(f"Exported {len(expenses)} expense(s) to {destination}.")


def save_expenses(path: str, expenses: list[Expense]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        for expense in expenses:
            writer.writerow(expense.to_row())


def load_budgets(path: str) -> dict[str, float]:
    if not os.path.isfile(path):
        return {}
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    if not isinstance(raw, dict):
        raise ValueError("Budget file must be a JSON object of category: limit.")
    budgets: dict[str, float] = {}
    for key, value in raw.items():
        limit = float(value)
        if limit <= 0:
            raise ValueError(f"Budget for {key!r} must be greater than zero.")
        budgets[normalize_category(str(key))] = limit
    return budgets


def save_budgets(path: str, budgets: dict[str, float]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(budgets, f, indent=2, sort_keys=True)
        f.write("\n")


def add_expense(expenses: list[Expense], expense: Expense) -> None:
    validate_amount(expense.amount)
    validate_category(expense.category)
    expenses.append(
        Expense(
            expense_id=expense.expense_id,
            expense_date=expense.expense_date,
            amount=expense.amount,
            category=normalize_category(expense.category),
            description=expense.description,
        )
    )


def resolve_expense_id(expenses: list[Expense], expense_id: str) -> str:
    text = expense_id.strip()
    if not text:
        raise ValueError("Expense ID cannot be empty.")
    exact = [e for e in expenses if e.expense_id == text]
    if len(exact) == 1:
        return exact[0].expense_id
    if len(text) == 8:
        matches = [e for e in expenses if e.expense_id.startswith(text)]
        if len(matches) == 1:
            return matches[0].expense_id
        if len(matches) > 1:
            raise ValueError("ID prefix matches multiple expenses; use the full ID.")
    raise ValueError(f"No expense with id {text!r}.")


def find_expense(expenses: list[Expense], expense_id: str) -> Expense:
    resolved = resolve_expense_id(expenses, expense_id)
    for expense in expenses:
        if expense.expense_id == resolved:
            return expense
    raise ValueError(f"No expense with id {expense_id!r}.")


def delete_expense(expenses: list[Expense], expense_id: str) -> Expense:
    resolved = resolve_expense_id(expenses, expense_id)
    for index, expense in enumerate(expenses):
        if expense.expense_id == resolved:
            return expenses.pop(index)
    raise ValueError(f"No expense with id {expense_id!r}.")


def update_expense(expenses: list[Expense], expense_id: str, updated: Expense) -> Expense:
    validate_amount(updated.amount)
    validate_category(updated.category)
    resolved = resolve_expense_id(expenses, expense_id)
    normalized = Expense(
        expense_id=resolved,
        expense_date=updated.expense_date,
        amount=updated.amount,
        category=normalize_category(updated.category),
        description=updated.description.strip(),
    )
    for index, expense in enumerate(expenses):
        if expense.expense_id == resolved:
            expenses[index] = normalized
            return expense
    raise ValueError(f"No expense with id {expense_id!r}.")


def filter_expenses(
    expenses: list[Expense],
    *,
    start: date | None = None,
    end: date | None = None,
    category: str | None = None,
    search: str | None = None,
) -> list[Expense]:
    result = expenses
    if start is not None:
        result = [e for e in result if e.expense_date >= start]
    if end is not None:
        result = [e for e in result if e.expense_date <= end]
    if category is not None:
        needle = normalize_category(category)
        result = [e for e in result if normalize_category(e.category) == needle]
    if search is not None:
        needle = search.strip().lower()
        result = [e for e in result if needle in e.description.lower()]
    return result


def total_spent(expenses: list[Expense]) -> float:
    return sum(e.amount for e in expenses)


def summary_by_category(expenses: list[Expense]) -> dict[str, float]:
    totals: dict[str, float] = {}
    for expense in expenses:
        key = normalize_category(expense.category)
        totals[key] = totals.get(key, 0.0) + expense.amount
    return dict(sorted(totals.items(), key=lambda item: item[1], reverse=True))


def monthly_totals(expenses: list[Expense]) -> dict[str, float]:
    totals: dict[str, float] = {}
    for expense in expenses:
        key = expense.expense_date.strftime("%Y-%m")
        totals[key] = totals.get(key, 0.0) + expense.amount
    return dict(sorted(totals.items()))


def budget_status(
    expenses: list[Expense], budgets: dict[str, float]
) -> list[tuple[str, float, float, float]]:
    spent = summary_by_category(expenses)
    rows: list[tuple[str, float, float, float]] = []
    for category, limit in sorted(budgets.items()):
        used = spent.get(category, 0.0)
        remaining = limit - used
        rows.append((category, limit, used, remaining))
    return rows


def format_money(amount: float, currency: str = "USD") -> str:
    if currency.upper() == "USD":
        return f"${amount:.2f}"
    return f"{amount:.2f} {currency.upper()}"


def print_expenses(
    expenses: list[Expense],
    stream: TextIO = sys.stdout,
    *,
    currency: str = "USD",
) -> None:
    if not expenses:
        stream.write("No expenses match your filters.\n")
        return
    stream.write(
        f"\n{'ID':<10} {'Date':<12} {'Amount':>10}  {'Category':<16} Description\n"
    )
    stream.write("-" * 72 + "\n")
    for expense in sorted(expenses, key=lambda e: (e.expense_date, e.category)):
        stream.write(
            f"{expense.expense_id[:8]:<10} "
            f"{expense.expense_date.isoformat():<12} "
            f"{format_money(expense.amount, currency):>10}  "
            f"{expense.category:<16} "
            f"{expense.description}\n"
        )
    stream.write(f"\nTotal ({len(expenses)} item(s)): {format_money(total_spent(expenses), currency)}\n")


def print_summary(
    expenses: list[Expense],
    stream: TextIO = sys.stdout,
    *,
    currency: str = "USD",
    budgets: dict[str, float] | None = None,
) -> None:
    if not expenses:
        stream.write("No expenses to summarize.\n")
        return
    stream.write("\n--- Spending by category ---\n")
    totals = summary_by_category(expenses)
    grand = total_spent(expenses)
    for category, amount in totals.items():
        pct = (amount / grand * 100) if grand else 0.0
        line = f"  {category:<20} {format_money(amount, currency):>12}  ({pct:5.1f}%)"
        if budgets and category in budgets:
            limit = budgets[category]
            if amount > limit:
                line += f"  OVER BUDGET ({format_money(amount - limit, currency)})"
            else:
                line += f"  left {format_money(limit - amount, currency)}"
        stream.write(line + "\n")
    stream.write(f"\nGrand total: {format_money(grand, currency)}\n")


def print_monthly_report(
    expenses: list[Expense],
    stream: TextIO = sys.stdout,
    *,
    currency: str = "USD",
) -> None:
    totals = monthly_totals(expenses)
    if not totals:
        stream.write("No expenses for a monthly report.\n")
        return
    stream.write("\n--- Spending by month ---\n")
    for month, amount in totals.items():
        stream.write(f"  {month}  {format_money(amount, currency):>12}\n")
    stream.write(f"\nTotal: {format_money(sum(totals.values()), currency)}\n")


def print_budgets(
    expenses: list[Expense],
    budgets: dict[str, float],
    stream: TextIO = sys.stdout,
    *,
    currency: str = "USD",
) -> None:
    if not budgets:
        stream.write("No budgets set. Use 'budget set <category> <limit>'.\n")
        return
    stream.write("\n--- Budget status ---\n")
    for category, limit, used, remaining in budget_status(expenses, budgets):
        status = "OK" if remaining >= 0 else "OVER"
        stream.write(
            f"  {category:<16} limit {format_money(limit, currency):>10}  "
            f"spent {format_money(used, currency):>10}  "
            f"remaining {format_money(remaining, currency):>10}  [{status}]\n"
        )


def read_line(prompt: str, default: str = "") -> str:
    try:
        value = input(prompt).strip()
    except EOFError:
        print("\nNo more input (EOF). Exiting.", file=sys.stderr)
        raise SystemExit(0) from None
    return value if value else default


def read_float(prompt: str) -> float:
    while True:
        raw = read_line(prompt)
        try:
            value = float(raw)
            validate_amount(value)
            return value
        except ValueError as exc:
            print(f"Invalid amount: {exc}")


def read_category(prompt: str = "Category: ") -> str:
    while True:
        value = read_line(prompt)
        try:
            validate_category(value)
            return normalize_category(value)
        except ValueError as exc:
            print(f"Invalid category: {exc}")


def read_optional_date(prompt: str) -> date | None:
    raw = read_line(prompt)
    if not raw:
        return None
    try:
        return parse_date(raw)
    except ValueError:
        print("Use YYYY-MM-DD or MM/DD/YYYY.")
        return read_optional_date(prompt)


def interactive_add() -> Expense:
    amount = read_float("Amount (> 0): ")
    category = read_category()
    description = read_line("Description (optional): ")
    date_raw = read_line("Date (YYYY-MM-DD, blank = today): ")
    return Expense.create(
        amount=amount,
        category=category,
        description=description,
        expense_date=parse_date(date_raw),
    )


def interactive_delete(expenses: list[Expense]) -> None:
    if not expenses:
        print("No expenses to delete.")
        return
    print_expenses(expenses)
    expense_id = read_line("Enter expense ID (first 8 chars shown above): ")
    removed = delete_expense(expenses, expense_id)
    print(f"Deleted {format_money(removed.amount)} ({removed.category}) on {removed.expense_date}.")


def interactive_edit(expenses: list[Expense]) -> None:
    if not expenses:
        print("No expenses to edit.")
        return
    print_expenses(expenses)
    expense_id = read_line("Enter expense ID to edit: ")
    current = find_expense(expenses, expense_id)
    print(f"Editing {current.category} on {current.expense_date} ({format_money(current.amount)})")
    print("Press Enter to keep the current value.")
    amount_raw = read_line(f"Amount [{current.amount}]: ")
    amount = float(amount_raw) if amount_raw else current.amount
    validate_amount(amount)
    category_raw = read_line(f"Category [{current.category}]: ")
    category = category_raw if category_raw else current.category
    validate_category(category)
    description_raw = read_line(f"Description [{current.description}]: ")
    description = description_raw if description_raw else current.description
    date_raw = read_line(f"Date [{current.expense_date.isoformat()}]: ")
    expense_date = parse_date(date_raw) if date_raw else current.expense_date
    update_expense(
        expenses,
        current.expense_id,
        Expense(
            expense_id=current.expense_id,
            expense_date=expense_date,
            amount=amount,
            category=category,
            description=description,
        ),
    )
    print("Expense updated.")


def interactive_filters() -> dict[str, date | str | None]:
    print("Leave blank to skip a filter.")
    return {
        "start": read_optional_date("From date: "),
        "end": read_optional_date("To date: "),
        "category": read_line("Category: ") or None,
        "search": read_line("Search description: ") or None,
    }


def persist(path: str, expenses: list[Expense]) -> None:
    save_expenses(path, expenses)
    print(f"Saved {len(expenses)} expense(s) to {path}.")


def interactive_menu(path: str, budget_path: str, currency: str) -> None:
    if csv_is_legacy(path):
        migrate_csv(path)
    expenses = load_expenses(path)
    budgets = load_budgets(budget_path)
    print(f"Expense tracker — data: {path} | budgets: {budget_path}")

    while True:
        print(
            "\n1) Add expense\n"
            "2) List expenses\n"
            "3) Summary by category\n"
            "4) Monthly report\n"
            "5) Delete expense\n"
            "6) Edit expense\n"
            "7) Budgets\n"
            "8) Export backup CSV\n"
            "9) Quit\n"
        )
        choice = read_line("Choose an option [1-9]: ")

        if choice == "1":
            try:
                add_expense(expenses, interactive_add())
                persist(path, expenses)
            except ValueError as exc:
                print(f"Error: {exc}")
        elif choice == "2":
            filters = interactive_filters()
            print_expenses(filter_expenses(expenses, **filters), currency=currency)
        elif choice == "3":
            filters = interactive_filters()
            filtered = filter_expenses(expenses, **filters)
            print_summary(filtered, currency=currency, budgets=budgets)
        elif choice == "4":
            filters = interactive_filters()
            print_monthly_report(filter_expenses(expenses, **filters), currency=currency)
        elif choice == "5":
            try:
                interactive_delete(expenses)
                persist(path, expenses)
            except ValueError as exc:
                print(f"Error: {exc}")
        elif choice == "6":
            try:
                interactive_edit(expenses)
                persist(path, expenses)
            except ValueError as exc:
                print(f"Error: {exc}")
        elif choice == "7":
            print_budgets(expenses, budgets, currency=currency)
            sub = read_line("Set budget? [y/N]: ").lower()
            if sub == "y":
                category = read_category("Budget category: ")
                limit = read_float("Monthly limit (> 0): ")
                budgets[category] = limit
                save_budgets(budget_path, budgets)
                print(f"Budget set for {category}: {format_money(limit, currency)}/month")
        elif choice == "8":
            dest = read_line("Backup file path: ", f"{path}.backup.csv")
            try:
                export_backup(path, dest)
            except OSError as exc:
                print(f"Error: {exc}")
        elif choice == "9":
            print("Goodbye.")
            return
        else:
            print("Please enter a number from 1 to 9.")


def add_filter_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--from", dest="date_from", default="", help="Start date (YYYY-MM-DD).")
    parser.add_argument("--to", dest="date_to", default="", help="End date (YYYY-MM-DD).")
    parser.add_argument("--category", default="", help="Filter by category.")
    parser.add_argument("--search", default="", help="Filter description text.")


def resolve_filters(args: argparse.Namespace) -> dict[str, date | str | None]:
    start = parse_date(args.date_from) if args.date_from else None
    end = parse_date(args.date_to) if args.date_to else None
    if start and end and start > end:
        raise ValueError("--from date cannot be after --to date.")
    return {
        "start": start,
        "end": end,
        "category": args.category or None,
        "search": args.search or None,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Track personal expenses in a CSV file.")
    parser.add_argument("--file", default=DEFAULT_CSV, help=f"CSV path (default: {DEFAULT_CSV})")
    parser.add_argument(
        "--budgets",
        default=DEFAULT_BUDGETS,
        help=f"Budget JSON path (default: {DEFAULT_BUDGETS})",
    )
    parser.add_argument("--currency", default="USD", help="Currency label for display.")
    parser.add_argument("--interactive", action="store_true", help="Open the interactive menu.")

    sub = parser.add_subparsers(dest="command")

    add_cmd = sub.add_parser("add", help="Add one expense.")
    add_cmd.add_argument("amount", type=float)
    add_cmd.add_argument("category")
    add_cmd.add_argument("description", nargs="?", default="")
    add_cmd.add_argument("--date", default="", help="YYYY-MM-DD (default: today)")

    for name in ("list", "summary", "monthly"):
        cmd = sub.add_parser(name, help=f"{name.capitalize()} expenses.")
        add_filter_args(cmd)

    delete_cmd = sub.add_parser("delete", help="Delete an expense by ID.")
    delete_cmd.add_argument("expense_id")

    edit_cmd = sub.add_parser("edit", help="Edit an expense by ID.")
    edit_cmd.add_argument("expense_id")
    edit_cmd.add_argument("--amount", type=float, default=None)
    edit_cmd.add_argument("--category", default="")
    edit_cmd.add_argument("--description", default=None)
    edit_cmd.add_argument("--date", default="", help="YYYY-MM-DD")

    sub.add_parser("migrate", help="Upgrade legacy CSV to include id column.")
    export_cmd = sub.add_parser("export", help="Copy expenses to another CSV file.")
    export_cmd.add_argument("destination")

    budget_cmd = sub.add_parser("budget", help="View or set category budgets.")
    budget_sub = budget_cmd.add_subparsers(dest="budget_command")
    budget_sub.add_parser("list", help="Show budget status.")
    set_cmd = budget_sub.add_parser("set", help="Set a monthly category budget.")
    set_cmd.add_argument("category")
    set_cmd.add_argument("limit", type=float)

    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    path = args.file
    budget_path = args.budgets
    currency = args.currency

    try:
        if args.interactive or args.command is None:
            interactive_menu(path, budget_path, currency)
            return

        if args.command == "migrate":
            if not migrate_csv(path):
                print(f"{path} is already up to date.")
            return

        expenses = load_expenses(path)
        budgets = load_budgets(budget_path)

        if args.command == "add":
            expense = Expense.create(
                amount=args.amount,
                category=args.category,
                description=args.description or "",
                expense_date=parse_date(args.date),
            )
            add_expense(expenses, expense)
            save_expenses(path, expenses)
            print(
                f"Added {format_money(expense.amount, currency)} "
                f"({expense.category}) on {expense.expense_date} [id {expense.expense_id[:8]}]."
            )
        elif args.command == "list":
            filtered = filter_expenses(expenses, **resolve_filters(args))
            print_expenses(filtered, currency=currency)
        elif args.command == "summary":
            filtered = filter_expenses(expenses, **resolve_filters(args))
            print_summary(filtered, currency=currency, budgets=budgets)
        elif args.command == "monthly":
            filtered = filter_expenses(expenses, **resolve_filters(args))
            print_monthly_report(filtered, currency=currency)
        elif args.command == "delete":
            removed = delete_expense(expenses, args.expense_id)
            save_expenses(path, expenses)
            print(f"Deleted {removed.category} {format_money(removed.amount, currency)}.")
        elif args.command == "edit":
            current = find_expense(expenses, args.expense_id)
            updated = Expense(
                expense_id=current.expense_id,
                expense_date=parse_date(args.date) if args.date else current.expense_date,
                amount=args.amount if args.amount is not None else current.amount,
                category=args.category if args.category else current.category,
                description=(
                    current.description
                    if args.description is None
                    else args.description
                ),
            )
            update_expense(expenses, current.expense_id, updated)
            save_expenses(path, expenses)
            print(f"Updated {updated.category} {format_money(updated.amount, currency)}.")
        elif args.command == "export":
            export_backup(path, args.destination)
        elif args.command == "budget":
            if args.budget_command == "set":
                category = normalize_category(args.category)
                validate_amount(args.limit)
                budgets[category] = args.limit
                save_budgets(budget_path, budgets)
                print(f"Budget for {category}: {format_money(args.limit, currency)}/month")
            else:
                print_budgets(expenses, budgets, currency=currency)
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        raise SystemExit(130) from None
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from None
    except json.JSONDecodeError as exc:
        print(f"Error reading budgets: {exc}", file=sys.stderr)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
