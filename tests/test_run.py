"""Tests for run.py. A fake spreadsheet replaces Google Sheets."""
from datetime import date, timedelta
from decimal import Decimal

import pytest
from requests.exceptions import ConnectionError as NetworkError

import run


class FakeWorksheet:
    def __init__(self, sheet_id, rows):
        self.id = sheet_id
        self.rows = rows

    def get_all_values(self, value_render_option=None):
        assert value_render_option == "UNFORMATTED_VALUE"
        return [list(row) for row in self.rows] or [[]]


class FakeSpreadsheet:
    def __init__(self, selling=(2.5, 2, 2, 2), cost=(1, 1, 1, 1)):
        contents = {name: [] for name in run.REPORT_SHEETS}
        contents[run.SELLING_PRICES] = [list(selling)]
        contents[run.COST_PRICES] = [list(cost)]
        self.sheets = {
            name: FakeWorksheet(number, rows)
            for number, (name, rows) in enumerate(contents.items())
        }
        self.save_error = None
        self.saves = 0

    def worksheet(self, name):
        return self.sheets[name]

    def rows(self, name):
        return self.sheets[name].rows

    def batch_update(self, body):
        if self.save_error:
            raise self.save_error
        self.saves += 1
        by_id = {sheet.id: sheet for sheet in self.sheets.values()}
        for request in body["requests"]:
            append = request["appendCells"]
            for row in append["rows"]:
                by_id[append["sheetId"]].rows.append([
                    next(iter(cell["userEnteredValue"].values()))
                    for cell in row["values"]
                ])


@pytest.fixture
def sheet():
    return FakeSpreadsheet()


@pytest.fixture
def answers(monkeypatch):
    """Supply the user's answers in order."""
    def set_answers(*values):
        remaining = iter(values)
        monkeypatch.setattr("builtins.input", lambda _="": next(remaining))
    return set_answers


def assert_nothing_saved(sheet):
    assert sheet.saves == 0
    assert all(sheet.rows(name) == [] for name in run.REPORT_SHEETS)


@pytest.mark.parametrize("value", ["0", "99", " 7 "])
def test_quantity_accepts_valid_values(answers, value):
    answers(value)
    assert run.ask_quantity("leek") == int(value)


@pytest.mark.parametrize(
    "value", ["", "-1", "100", "2.5", "abc", "²", "٣", "1_0", "9" * 5000]
)
def test_quantity_rejects_invalid_values(answers, value):
    answers(value, "5")
    assert run.ask_quantity("leek") == 5


def test_market_day_defaults_to_today(answers):
    answers("")
    assert run.ask_market_day() == date.today().isoformat()


def test_market_day_rejects_bad_and_future_dates(answers):
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    answers("31/01/2025", tomorrow, "2025-01-31")
    assert run.ask_market_day() == "2025-01-31"


def test_multiply_is_exact_with_decimals():
    assert run.multiply([3], [Decimal("0.1")]) == [Decimal("0.30")]


def test_multiply_rejects_missing_prices():
    with pytest.raises(ValueError):
        run.multiply([1, 2], [Decimal(1)])


def test_subtract_shows_loss_as_negative():
    assert run.subtract([Decimal(2)], [Decimal(5)]) == [Decimal(-3)]


def test_add_sales_saves_all_sheets_in_one_request(sheet, answers, capsys):
    answers("2025-01-31", "5", "5", "5", "0")
    run.add_sales(sheet)
    assert sheet.saves == 1
    assert sheet.rows(run.SALES) == [[5, 5, 5, 0, "2025-01-31"]]
    assert sheet.rows(run.REVENUE) == [[12.5, 10, 10, 0, "2025-01-31"]]
    assert sheet.rows(run.COST) == [[5, 5, 5, 0, "2025-01-31"]]
    assert sheet.rows(run.PROFIT) == [[7.5, 5, 5, 0, "2025-01-31"]]
    assert "Total profit: 17.50" in capsys.readouterr().out


@pytest.mark.parametrize("prices", [
    (2, 2, 2), (2, "", 2, 2), (2, "abc", 2, 2), (2, "NaN", 2, 2),
    (2, -1, 2, 2), (),
])
def test_bad_prices_save_nothing(answers, prices):
    sheet = FakeSpreadsheet(selling=prices)
    answers()
    with pytest.raises(run.DataError):
        run.add_sales(sheet)
    assert_nothing_saved(sheet)


def test_duplicate_day_can_be_cancelled(sheet, answers):
    sheet.rows(run.SALES).append([1, 1, 1, 1, "2025-01-31"])
    answers("2025-01-31", "maybe", "n")
    run.add_sales(sheet)
    assert sheet.saves == 0


def test_duplicate_day_can_be_confirmed(sheet, answers):
    sheet.rows(run.SALES).append([1, 1, 1, 1, "2025-01-31"])
    answers("2025-01-31", "y", "1", "1", "1", "1")
    run.add_sales(sheet)
    assert sheet.saves == 1


def test_network_failure_returns_to_menu(sheet, answers, capsys):
    sheet.save_error = NetworkError("offline")
    answers("1", "2025-01-31", "1", "1", "1", "1", "3")
    run.menu(sheet)
    output = capsys.readouterr().out
    assert "check the record" in output
    assert "Program exited" in output
    assert_nothing_saved(sheet)


def test_display_supports_old_rows_without_dates(sheet, capsys):
    sheet.rows(run.SALES).append([1, 1, 1, 1])
    sheet.rows(run.REVENUE).append([1, 1, 1, 1])
    sheet.rows(run.COST).append([2, 2, 2, 2])
    sheet.rows(run.PROFIT).append([-1, -1, -1, -1])
    run.display_data(sheet)
    assert "Total loss: 4.00" in capsys.readouterr().out


def test_display_explains_empty_sheet(sheet, answers, capsys):
    answers("9", "2", "3")
    run.menu(sheet)
    output = capsys.readouterr().out
    assert "Invalid choice" in output
    assert "has no data" in output


def test_connect_needs_spreadsheet_id(monkeypatch):
    monkeypatch.delenv("SPREADSHEET_ID", raising=False)
    with pytest.raises(run.ConfigError, match="SPREADSHEET_ID"):
        run.connect()


@pytest.mark.parametrize("creds", ["not json", "{}", "[]"])
def test_invalid_credentials_are_explained(monkeypatch, creds):
    monkeypatch.setenv("CREDS", creds)
    with pytest.raises(run.ConfigError, match="not valid"):
        run.load_credentials()


def test_missing_credentials_are_explained(monkeypatch, tmp_path):
    monkeypatch.delenv("CREDS", raising=False)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(run.ConfigError, match="CREDS"):
        run.load_credentials()
