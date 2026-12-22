"""Record market day sales in Google Sheets and report profit or loss."""
import json
import logging
import os
from datetime import date
from decimal import Decimal, InvalidOperation

import colorama
import gspread
from colorama import Fore, Style
from google.auth.exceptions import GoogleAuthError
from google.oauth2.service_account import Credentials
from requests.exceptions import RequestException
from tabulate import tabulate

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
CREDS_FILE = "creds.json"
LOG_FILE = "ekpaw_spicies.log"

SPICES = ("garlic", "leek", "onion", "okra")
MAX_QUANTITY = 99
PENNY = Decimal("0.01")
DATE_COLUMN = len(SPICES)

SALES = "sales"
REVENUE = "spicies_revenue"
COST = "spicies_cost"
PROFIT = "profit_loss"
SELLING_PRICES = "selling_prices"
COST_PRICES = "cost_prices"
REPORT_SHEETS = (SALES, REVENUE, COST, PROFIT)

SHEET_ERRORS = (
    gspread.exceptions.GSpreadException,
    GoogleAuthError,
    RequestException,
    PermissionError,
)

logger = logging.getLogger(__name__)


class ConfigError(Exception):
    """The app settings are missing or invalid."""


class DataError(Exception):
    """A worksheet holds missing or invalid data."""


def show_error(message):
    """Print an error message in red."""
    print(f"{Fore.RED}{Style.BRIGHT}{message}\n")


# Google Sheets access

def load_credentials():
    """Load credentials from the CREDS variable, or else from creds.json."""
    raw = os.environ.get("CREDS")
    try:
        if raw:
            return Credentials.from_service_account_info(
                json.loads(raw), scopes=SCOPES
            )
        return Credentials.from_service_account_file(
            CREDS_FILE, scopes=SCOPES
        )
    except FileNotFoundError as error:
        raise ConfigError(
            f"Set the CREDS variable or add a {CREDS_FILE} file."
        ) from error
    except (ValueError, AttributeError, GoogleAuthError):
        # The original error is not chained, so no key text can be logged.
        raise ConfigError("The Google credentials are not valid.") from None


def connect():
    """Open the spreadsheet named by the SPREADSHEET_ID variable."""
    spreadsheet_id = os.environ.get("SPREADSHEET_ID", "").strip()
    if not spreadsheet_id:
        raise ConfigError("Set the SPREADSHEET_ID variable.")
    client = gspread.authorize(load_credentials())
    return client.open_by_key(spreadsheet_id)


def read_rows(spreadsheet, name):
    """Return every row of a worksheet that is not blank."""
    rows = spreadsheet.worksheet(name).get_all_values(
        value_render_option="UNFORMATTED_VALUE"
    )
    return [row for row in rows if any(cell != "" for cell in row)]


def last_numbers(rows, name):
    """Return one number per spice from the last row of a worksheet."""
    if not rows:
        raise DataError(f"The {name} worksheet has no data.")
    cells = rows[-1][:len(SPICES)]
    if len(cells) != len(SPICES):
        raise DataError(
            f"The last row of {name} needs {len(SPICES)} values, "
            f"but it has {len(cells)}."
        )
    try:
        numbers = [Decimal(str(cell).strip()) for cell in cells]
    except InvalidOperation as error:
        raise DataError(
            f"The last row of {name} has a value that is not a number."
        ) from error
    if not all(number.is_finite() for number in numbers):
        raise DataError(
            f"The last row of {name} has a value that is not a number."
        )
    return numbers


def read_prices(spreadsheet, name):
    """Return the current price of each spice."""
    prices = last_numbers(read_rows(spreadsheet, name), name)
    if any(price < 0 for price in prices):
        raise DataError(f"The {name} worksheet has a negative price.")
    return prices


def to_cell(value):
    """Convert a value to the cell format of the Google Sheets API."""
    if isinstance(value, str):
        return {"userEnteredValue": {"stringValue": value}}
    return {"userEnteredValue": {"numberValue": float(value)}}


def save_rows(spreadsheet, rows_by_sheet):
    """
    Add one row to each worksheet in a single request.
    Google applies the whole request or none of it, so a failure
    cannot leave a record that is only partly saved.
    """
    requests = [
        {
            "appendCells": {
                "sheetId": spreadsheet.worksheet(name).id,
                "rows": [{"values": [to_cell(value) for value in row]}],
                "fields": "userEnteredValue",
            }
        }
        for name, row in rows_by_sheet.items()
    ]
    spreadsheet.batch_update({"requests": requests})


# Calculations

def multiply(quantities, prices):
    """Multiply each quantity by its price, rounded to two decimals."""
    return [
        (quantity * price).quantize(PENNY)
        for quantity, price in zip(quantities, prices, strict=True)
    ]


def subtract(revenue, cost):
    """Return revenue minus cost for each spice. A loss is negative."""
    return [
        income - expense
        for income, expense in zip(revenue, cost, strict=True)
    ]


def has_date(rows, market_day):
    """Return True if a row is already recorded for the market day."""
    return any(
        len(row) > DATE_COLUMN and row[DATE_COLUMN] == market_day
        for row in rows
    )


# User input

def ask_quantity(spice):
    """Ask until the user enters a whole number in range."""
    while True:
        raw = input(f"Enter the {spice} quantity sold:\n").strip()
        if raw.isascii() and raw.isdigit() and len(raw) <= 4:
            if int(raw) <= MAX_QUANTITY:
                return int(raw)
        show_error(f"Enter a whole number from 0 to {MAX_QUANTITY}.")


def ask_market_day():
    """Ask for the market day. An empty answer means today."""
    while True:
        raw = input(
            "Enter the market day as YYYY-MM-DD, or press Enter for today:\n"
        ).strip()
        if not raw:
            return date.today().isoformat()
        try:
            market_day = date.fromisoformat(raw)
        except ValueError:
            show_error("Enter a valid date, for example 2026-01-31.")
            continue
        if market_day > date.today():
            show_error("The market day cannot be in the future.")
            continue
        return market_day.isoformat()


def confirm(question):
    """Ask a yes or no question until the answer is clear."""
    while True:
        answer = input(f"{question} (y/n):\n").strip().lower()
        if answer in ("y", "yes"):
            return True
        if answer in ("n", "no"):
            return False
        show_error("Enter y or n.")


# Menu actions

def show_totals(revenue, cost, profit):
    """Print the totals for one market day."""
    total_profit = sum(profit)
    label = "loss" if total_profit < 0 else "profit"
    print(f"{Fore.LIGHTYELLOW_EX}\nTotals for the last market day:")
    print(f"Revenue: {sum(revenue):.2f}")
    print(f"Cost: {sum(cost):.2f}")
    print(f"Total {label}: {abs(total_profit):.2f}\n")


def add_sales(spreadsheet):
    """Collect sales, calculate the results, then save everything."""
    selling_prices = read_prices(spreadsheet, SELLING_PRICES)
    cost_prices = read_prices(spreadsheet, COST_PRICES)

    market_day = ask_market_day()
    if has_date(read_rows(spreadsheet, SALES), market_day):
        print(f"{Fore.YELLOW}Sales for {market_day} are already recorded.")
        if not confirm("Do you want to add another record for this day?"):
            print("Nothing was saved.\n")
            return

    quantities = [ask_quantity(spice) for spice in SPICES]
    revenue = multiply(quantities, selling_prices)
    cost = multiply(quantities, cost_prices)
    profit = subtract(revenue, cost)

    print("Saving...\n")
    try:
        save_rows(spreadsheet, {
            SALES: [*quantities, market_day],
            REVENUE: [*revenue, market_day],
            COST: [*cost, market_day],
            PROFIT: [*profit, market_day],
        })
    except RequestException:
        show_error(
            "The connection failed while saving. "
            "Use option 2 to check the record before you try again."
        )
        raise
    print(f"{Fore.MAGENTA}Sales for {market_day} saved.")
    show_totals(revenue, cost, profit)


def display_data(spreadsheet):
    """Print the last totals and every saved record."""
    tables = {name: read_rows(spreadsheet, name) for name in REPORT_SHEETS}
    show_totals(*(
        last_numbers(tables[name], name) for name in (REVENUE, COST, PROFIT)
    ))
    for name, rows in tables.items():
        print(f"{Fore.CYAN}{name}")
        print(tabulate(rows))


def run_action(action, spreadsheet):
    """Run a menu action and explain any failure to the user."""
    try:
        action(spreadsheet)
    except DataError as error:
        show_error(str(error))
    except SHEET_ERRORS:
        logger.exception("Google Sheets request failed")
        show_error("Google Sheets could not be reached. Please try again.")


def menu(spreadsheet):
    """Show the menu until the user chooses to exit."""
    while True:
        print(f"{Fore.LIGHTGREEN_EX}{Style.BRIGHT}"
              "\nWelcome to Ekpaw Spicies Data Automation\n\n"
              "Menu:\n1. Input new data\n2. Display old data\n3. Exit\n")
        choice = input("Enter your choice from above (1, 2, or 3):\n").strip()
        if choice == "1":
            run_action(add_sales, spreadsheet)
        elif choice == "2":
            run_action(display_data, spreadsheet)
        elif choice == "3":
            print(f"{Fore.RED}{Style.BRIGHT}Program exited")
            return
        else:
            show_error("Invalid choice. Please choose 1, 2, or 3.")


def main():
    """Connect to the spreadsheet and start the menu."""
    colorama.init(autoreset=True)
    logging.basicConfig(filename=LOG_FILE, level=logging.WARNING)
    try:
        spreadsheet = connect()
    except ConfigError as error:
        show_error(str(error))
        return 1
    except SHEET_ERRORS:
        logger.exception("Could not open the spreadsheet")
        show_error(
            "The spreadsheet could not be opened. Check SPREADSHEET_ID "
            "and that the sheet is shared with the service account."
        )
        return 1
    try:
        menu(spreadsheet)
    except (EOFError, KeyboardInterrupt):
        print("\nProgram exited")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
