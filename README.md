# Ekpaw Spicies Data Automation

Ekpaw Spicies is a Python terminal app that records market day sales in Google Sheets and works out the revenue, cost and profit or loss. It tracks four products sold by the kilogram: garlic, leek, onion and okra.

**[Open the live app](https://ekpaw-spicies-e70a831cb30f.herokuapp.com/)**

![Main menu of the Ekpaw Spicies app](documentation/menu.png)

## Contents

- [Features](#features)
- [How the app works](#how-the-app-works)
- [Technologies used](#technologies-used)
- [Google Sheet setup](#google-sheet-setup)
- [Run the project locally](#run-the-project-locally)
- [Testing](#testing)
- [Deployment to Heroku](#deployment-to-heroku)
- [Security](#security)
- [Bugs](#bugs)
- [Future plans](#future-plans)
- [Credits](#credits)
- [Acknowledgements](#acknowledgements)

## Features

The menu has three options:

1. Input new data
2. Display old data
3. Exit

After options 1 and 2, the app returns to the menu.

### Input new data

1. **Enter the market day.** Type a date as `YYYY-MM-DD`, or press Enter to use today. Future dates are rejected.
2. **Confirm a repeated day.** If sales are already recorded for that date, the app asks whether you want to add another record.
3. **Enter the quantities.** Type the kilograms sold for each product as a whole number from 0 to 99.
4. **See the results.** The app calculates the revenue, cost and profit or loss, saves them to Google Sheets and shows the totals.

Example with sample prices:

```text
Enter the market day as YYYY-MM-DD, or press Enter for today:
2026-01-31
Enter the garlic quantity sold:
5
Enter the leek quantity sold:
5
Enter the onion quantity sold:
5
Enter the okra quantity sold:
0
Saving...

Sales for 2026-01-31 saved.

Totals for the last market day:
Revenue: 32.50
Cost: 15.00
Total profit: 17.50
```

### Display old data

This option shows the totals for the most recent record, followed by tables of all saved sales, revenue, cost and profit or loss.

### Exit

This option ends the program.

![Terminal showing the message Program exited](documentation/exit_program.png)

### Input validation

The app explains what is wrong with an invalid answer and lets the user try again.

| Input        | Accepted values                | Message for an invalid value                                                               |
| ------------ | ------------------------------ | ------------------------------------------------------------------------------------------ |
| Menu choice  | 1, 2 or 3                      | `Invalid choice. Please choose 1, 2, or 3.`                                                |
| Market day   | A valid date, today or earlier | `Enter a valid date, for example 2026-01-31.` or `The market day cannot be in the future.` |
| Quantity     | A whole number from 0 to 99    | `Enter a whole number from 0 to 99.`                                                       |
| Confirmation | y, yes, n or no                | `Enter y or n.`                                                                            |

![Error message for an invalid menu choice](documentation/wrong_message1.png)

### Reliable records

- All four result worksheets are updated in one request, so a record cannot be partly saved.
- Prices are checked before any sales are requested. Missing, invalid or negative prices stop the process.
- Money is calculated with exact decimals and rounded to two decimal places.
- If Google Sheets cannot be reached, the app shows a clear message and returns to the menu.

## How the app works

```mermaid
flowchart TD
    A([Start]) --> B[Connect to Google Sheets]
    B --> C{Menu}
    C -->|1| D[Read and check prices]
    D --> E[Ask for the market day]
    E --> F{Day already recorded?}
    F -->|Yes| G{Add another record?}
    G -->|No| C
    G -->|Yes| H[Ask for four quantities]
    F -->|No| H
    H --> I[Calculate revenue, cost and profit]
    I --> J[Save all worksheets in one request]
    J --> K[Show totals]
    K --> C
    C -->|2| L[Show totals and saved records]
    L --> C
    C -->|3| M([Exit])
```

For each product:

- Revenue = quantity × selling price
- Cost = quantity × cost price
- Profit or loss = revenue − cost

## Technologies used

### Languages

- **Python** runs the application logic.
- **JavaScript (Node.js)** runs the web server and connects the browser to the Python program.
- **HTML** provides the web page that holds the terminal.

### Python libraries

- **gspread** reads and updates Google Sheets.
- **google-auth** signs in to Google with a service account.
- **tabulate** formats the saved records as tables.
- **colorama** adds colour to the terminal.
- **pytest** runs the automated tests.

### Node.js packages

- **total4** serves the web page and the WebSocket connection.
- **node-pty** runs the Python program in a terminal.

### Tools and services

- **Git** and **GitHub** for version control and code hosting.
- **Heroku** for deployment.
- **Google Sheets** for data storage.
- **Gitpod** for the original development work.
- **Lucidchart** for the original diagram.

## Google Sheet setup

1. In [Google Cloud](https://console.cloud.google.com/), create a project and enable the Google Sheets API.
2. Create a service account and download its JSON key.
3. Create a Google Sheet with these six worksheets, using exactly these names:

   | Worksheet         | Contents                        |
   | ----------------- | ------------------------------- |
   | `sales`           | Quantities sold                 |
   | `spicies_revenue` | Revenue for each product        |
   | `spicies_cost`    | Cost for each product           |
   | `profit_loss`     | Profit or loss for each product |
   | `selling_prices`  | Selling price per kilogram      |
   | `cost_prices`     | Cost price per kilogram         |

4. Use columns A to D for garlic, leek, onion and okra, in that order. The app writes the market day in column E of the first four worksheets.
5. Enter one row of prices in both `selling_prices` and `cost_prices`. The app always uses the last row, so add a new row when prices change.
6. Share the sheet with the service account email address and give it Editor access.

## Run the project locally

You need Python 3.12 and Git. These commands are for macOS and Linux.

1. Clone the repository:

   ```bash
   git clone https://github.com/Eyongtarh/Ekpaw-Spicies.git
   cd Ekpaw-Spicies
   ```

2. Create a virtual environment and install the packages:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

3. Save the service account key as `creds.json` in the project folder. Git ignores this file.

4. Set the spreadsheet ID, which is the part of the sheet address between `/d/` and `/edit`:

   ```bash
   export SPREADSHEET_ID="your_spreadsheet_id"
   ```

5. Start the app:

   ```bash
   python run.py
   ```

To use the browser version, install Node.js, then run these commands and open `http://localhost:8000`:

```bash
npm install
PORT=8000 node index.js
```

## Testing

### Automated tests

The tests use a fake spreadsheet, so they need no Google credentials:

```bash
pip install -r requirements-dev.txt
python -m pytest
```

They cover input validation, calculations, saving, repeated market days, network failures and missing or invalid settings.

### Code style

`run.py` follows the PEP 8 style guide. You can check it with the [CI Python Linter](https://pep8ci.herokuapp.com/).

### Lighthouse

These results were recorded in December 2024:

![Lighthouse scores: Performance 95, Accessibility 95, Best Practices 100, SEO 90](documentation/testing3.png)

## Deployment to Heroku

1. Create a [Heroku account](https://signup.heroku.com/) and sign in.

2. Create a new app from the [Heroku dashboard](https://dashboard.heroku.com/apps).

   ![Creating a new Heroku app](documentation/heroku-create.png)

3. Open the **Settings** tab.

   ![Heroku Settings tab](documentation/heroku-setting.png)

4. Select **Add buildpack** and add these buildpacks in this order:
   1. `heroku/python`
   2. `heroku/nodejs`

   ![Python buildpack listed above the Node.js buildpack](documentation/heroku_buildpack.png)

5. Select **Reveal Config Vars** and add:

   | Key              | Value                                                   |
   | ---------------- | ------------------------------------------------------- |
   | `CREDS`          | The full contents of `creds.json`                       |
   | `PORT`           | `8000`                                                  |
   | `SPREADSHEET_ID` | The part of the sheet address between `/d/` and `/edit` |

6. Open the **Deploy** tab.

   ![Heroku Deploy tab](documentation/heroku-deploy1.png)

7. Connect your GitHub account and choose the repository.

   ![Connecting a GitHub repository to Heroku](documentation/heroku-github.png)

8. Under **Manual deploy**, select **Deploy Branch**.

   ![Heroku manual deployment](documentation/heroku-manual.png)

9. When the build finishes, select **View** to open the app.

   ![Heroku button that opens the deployed app](documentation/heroku-view.png)

## Security

- Never commit `creds.json` or share a screenshot of its contents.
- Keep `CREDS` and `SPREADSHEET_ID` in environment variables or Heroku Config Vars.
- Share only the required Google Sheet with the service account.
- If a key is ever exposed, create a new one, update `CREDS` and delete the old key in Google Cloud.

## Bugs

### Solved

**The app crashed when there was no data to display.** Choosing option 2 with no saved records stopped the program.

![Error shown when there was no saved data](documentation/bug-python.png)

The app now catches the problem, shows a message and returns to the menu. This screenshot shows the first version of the fix:

![First version of the message for missing data](documentation/solved-bug.png)

**An invalid quantity restarted the whole form.** Each product now has its own input loop, so the user only has to enter the invalid value again.

### Unsolved

There are no known bugs.

## Future plans

- Add averages, longer term totals and stock tracking.
- Allow records to be edited and deleted.
- Add a sign in step.

## Credits

This project was guided by the Love Sandwiches project and other Code Institute course content.

## Acknowledgements

Thank you to the [Code Institute](https://codeinstitute.net/) tutors and to my mentor, Iuliia Konovalova, for their continued support.
