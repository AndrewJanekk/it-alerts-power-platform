# IT Alerts – Power Apps + SharePoint + Python

A small IT incident-handling system built on the Microsoft Power Platform: a low-code app for triaging infrastructure alerts, backed by a SharePoint list, with a Python agent that detects host outages.

## Architecture

```
┌──────────────┐   HTTP POST (JSON)   ┌──────────────────┐   Create item   ┌───────────────────┐
│ monitor.py   │ ───────────────────▶ │ Azure Logic App  │ ──────────────▶ │ SharePoint list   │
│ (ICMP ping)  │                      │ (HTTP trigger)   │                 │ "Alerts"          │
└──────────────┘                      └────────┬─────────┘                 └─────────┬─────────┘
                                               │ severity = high                     │
                                               ▼                                     ▼
                                        e-mail notification               Power App "IT Alerts"
                                                                          (triage & close alerts)
```

## Components

### 1. Power App "IT Alerts" (canvas app) – done

Responsive single-screen canvas app on top of the SharePoint list.

- List / detail layout with search, create, edit and delete
- Severity colour coding of rows (high, medium, low), written in Power Fx:
  ```
  If(ThisItem.IsSelected; RGBA(210; 225; 245; 1);
     Switch(ThisItem.Severity.Value;
         "high";   RGBA(253; 226; 226; 1);
         "medium"; RGBA(255; 241; 214; 1);
         RGBA(255; 255; 255; 1)))
  ```
- Status filter (all / new / in progress / closed) combined with text search:
  ```
  Search(
      Filter(Alerts; Or(Dropdown1.Selected.Value = "all"; Status.Value = Dropdown1.Selected.Value));
      SearchInput1.Text; Title)
  ```
- "Close alert" action that updates the record in SharePoint and refreshes the detail view:
  ```
  UpdateContext({selectedRecord:
      Patch(Alerts; RecordsGallery1.Selected; {Status: {Value: "closed"}})})
  ```

(Formulas use `;` as the separator because the environment runs in a Polish locale.)

### 2. SharePoint list "Alerts" – done

| Column   | Type                 | Values                        |
|----------|----------------------|-------------------------------|
| Title    | Single line of text  | alert title                   |
| Device   | Single line of text  | hostname, e.g. SW-CORE-01     |
| Severity | Choice               | low, medium, high             |
| Status   | Choice (default new) | new, in progress, closed      |
| Message  | Multiple lines       | details                       |

### 3. Python monitoring agent – done

`python/monitor.py` pings the hosts defined in `hosts.json` and sends a JSON alert to an HTTP endpoint.

- Alerts only on a **state change** (up → down, down → up), so a dead host does not flood the list
- "back online" alert with severity low when a host recovers
- State persisted in `state.json`; a failed send keeps the old state, so the alert is retried on the next run
- Cross-platform `ping` (Windows / macOS / Linux)
- Endpoint URL kept in `.env` (never committed)
- `--once` and `--dry-run` modes for testing

Payload (`logic-app/request-schema.json`):

```json
{ "title": "FAKE-SRV-01 down", "device": "FAKE-SRV-01", "severity": "high",
  "message": "10.255.255.1 does not respond to ping (2026-12-14 13:40 UTC)" }
```

### 4. Azure Logic App – designed, deployment pending

HTTP trigger with the schema above, then SharePoint "Create item", a condition sending an e-mail for `severity = high`, and a 200 response. The flow is described in `logic-app/README.md`; deployment is waiting for an active Azure subscription.

## Running the monitor

```bash
cd python
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python monitor.py --dry-run --once   # test without sending anything
cp .env.example .env                 # paste the HTTP trigger URL
python monitor.py                    # check every INTERVAL_SECONDS (default 60)
```

Example dry run:

```
DNS-GOOGLE   8.8.8.8          UP
DNS-CF       1.1.1.1          UP
FAKE-SRV-01  10.255.255.1     DOWN
[dry-run] would send: {"title": "FAKE-SRV-01 down", "device": "FAKE-SRV-01", "severity": "high", ...}
```

## Repository structure

```
.
├── python/
│   ├── monitor.py          # monitoring agent
│   ├── hosts.json          # monitored hosts
│   ├── requirements.txt
│   └── .env.example
├── logic-app/
│   ├── README.md           # flow definition
│   └── request-schema.json # HTTP trigger schema
├── power-app/              # exported .msapp
└── docs/                   # screenshots
```

## Screenshots

![Power App – alert list with severity colours](docs/app-list.png)
![Power App – status filter](docs/app-filter.png)

## Tech stack

Power Apps (canvas, Power Fx) · SharePoint Lists · Azure Logic Apps · Python 3 (requests, python-dotenv)

## Author

Andrzej Olech – Computer Science (Eng.) student, WSB Merito University, Wrocław
