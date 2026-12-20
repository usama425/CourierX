<div align="center">

<img src="courier_x/public/images/courierx-logo.svg" width="72" alt="CourierX logo">

# CourierX

**Courier and parcel operations on Frappe**

AWBs with Check Digits · Rate Cards & Chargeable Weight · Pickups · Hub Scanning · Line-haul Manifests · Rider App with Proof of Delivery · Failed Attempts & Returns · SLA Tracking · COD Remittances · Billing · Public Tracking · Merchant API

![Frappe](https://img.shields.io/badge/Frappe-v14%20%7C%20v15%20%7C%20v16-0089FF?logo=frappe&logoColor=white)
![ERPNext](https://img.shields.io/badge/ERPNext-optional-2F9E44)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-yellow)

</div>

---

CourierX runs a parcel network from booking to cash in the bank.

- **Booking**: merchants book shipments on the desk or through the **merchant API**. Each shipment gets an **AWB** with a check digit, so a mistyped number is caught at the first scan. On saving, CourierX:
  - works out the **chargeable weight** (actual or volume weight, whichever is more)
  - finds the destination **zone** and delivering hub from the postcode
  - prices the shipment from the right **rate card**
  - promises a delivery date in working days
- **Hubs**: staff scan parcels in at the **Scan Station** and load them onto **manifests** for the trucks between hubs. When a truck is unloaded, the scans are reconciled and anything missing is flagged.
- **Riders**: delivery runs are put in **route order**, and riders work from the **Rider App**:
  - call the receiver or open the map
  - deliver with the receiver's name, a photo and, for cash on delivery, the exact amount and an optional one-time code sent to the receiver
  - or record why the delivery failed
- **Failures and returns**: failed parcels go back on the shelf for another try. After the last attempt, or a refusal, they **return to the sender**.
- **Money**: COD cash is tracked from the rider's pocket to the merchant's **remittance**. Shipping charges are deducted from the COD or billed on a **statement**, which becomes an ERPNext Sales Invoice when ERPNext is installed.
- **Tracking**: anyone can follow a parcel on the public **tracking page**, which shows no names or addresses.

## Table of contents

- [Features](#features)
- [Modules and DocTypes](#modules-and-doctypes)
- [Installation](#installation)
- [Getting started](#getting-started)
- [How a parcel moves](#how-a-parcel-moves)
- [Charges](#charges)
- [Promised dates and SLAs](#promised-dates-and-slas)
- [Cash on delivery](#cash-on-delivery)
- [Merchant API](#merchant-api)
- [Roles](#roles)
- [Reports, pages and print formats](#reports-pages-and-print-formats)
- [Automation](#automation)
- [Demo data](#demo-data)
- [Running tests](#running-tests)
- [Project structure](#project-structure)
- [License](#license)

## Features

### Setup
- **Zones** made of postcode prefixes and cities. The longest matching prefix wins, and areas can be marked **remote** for a surcharge. Each zone has a delivering hub.
- **Services** (e.g. Standard, Express) with working days within and between zones, a daily cut-off and whether COD is allowed.
- **Rate cards** for each service, optionally for a pair of zones:
  - weight slabs, then a price for each extra half-kilo
  - fuel surcharge, COD fee (with a minimum), insurance on the declared value and a remote area fee
  - the most specific card wins, and a merchant can have their own
- **Hubs** with locations, **riders** linked to users and hubs, and **failure reasons** (some send the parcel straight back, some don't count as an attempt).

### Shipments
- **Merchants** with a pickup address and hub, a COD cycle, whether charges come out of COD, and an **API key** (only its hash is stored).
- **Shipments**:
  - named by their AWB, with the merchant reference, sender and receiver (with optional coordinates) and pieces with dimensions
  - actual, volume and chargeable weight, COD amount and declared value
  - charges, the promised date, an SLA flag and attempts
  - proof of delivery: who received it, a photo, and the COD collected
- **Tracking history**: every scan writes an event with time, status, hub and note. Internal notes (e.g. "missing from manifest") are hidden from the public page.
- **Status by scanning only**: the status cannot be edited by hand, and every change is checked against the allowed transitions.
- **Pickup requests**: the rider scans each parcel at the merchant's door.

### Operations
- **Scan Station**:
  - modes: inbound, load manifest, receive manifest, load run
  - takes a USB/Bluetooth scanner, typing or the camera
  - a live feed with sounds for good and bad scans
  - the hub's floor grouped by next step: deliver from here, send to another hub, return or hand back
- **Manifests** between hubs, with vehicle and seal numbers. Dispatch moves every parcel to *In Transit*. Receiving reconciles the scans against the manifest and marks parcels **matched, missing or extra**, and operations get an alert for any shortage.
- **Delivery runs**:
  - stops in nearest-neighbour route order from the hub
  - a start step that tells receivers their parcel is coming
  - delivery and failure for each stop, and a completion step that puts failures back on the shelf or starts their return
  - cash hand-in, which clears what the rider holds
- **Returns**: once a parcel reaches its last attempt (or is refused), it is flagged *returning*, routed back to its origin hub and **handed back** to the merchant.

### Billing
- **COD remittances** are filled with the delivered COD parcels whose cash the rider has handed in. They deduct the shipping charges when the merchant settles that way, and email the merchant a remittance advice.
- **Billing statements** collect unbilled charges for a period and skip parcels already settled from COD. With ERPNext they become a **draft Sales Invoice**.

## Modules and DocTypes

22 DocTypes in 4 modules, all prefixed **CX**.

| Module | DocTypes |
|---|---|
| **CX Setup** | CourierX Settings, CX Zone (+ Area), CX Service, CX Rate Card (+ Slab), CX Hub, CX Rider, CX Failure Reason |
| **CX Shipments** | CX Merchant, CX Shipment (+ Piece), CX Tracking Event, CX Pickup Request |
| **CX Operations** | CX Manifest (+ Item), CX Delivery Run (+ Stop) |
| **CX Billing** | CX COD Remittance (+ Line), CX Billing Statement (+ Line) |

## Installation

| Branch | Frappe | Python |
|---|---|---|
| [`version-16`](https://github.com/usama425/CourierX/tree/version-16) | v16 | 3.14 |
| [`version-15`](https://github.com/usama425/CourierX/tree/version-15) | v15 | 3.10 or newer |
| [`version-14`](https://github.com/usama425/CourierX/tree/version-14) | v14 | 3.10 or newer |

```bash
cd ~/frappe-bench
bench get-app https://github.com/usama425/CourierX --branch version-16   # or version-15 / version-14

bench --site your-site.local install-app courier_x
bench --site your-site.local migrate
```

On install, CourierX adds:
- **Roles**: CX Manager, CX Operations, CX Hub Staff, CX Rider and CX Finance.
- **Six failure reasons** and a **Standard** service.
- **With ERPNext installed**: a company and a courier charges item in settings, a customer on merchants and a Sales Invoice link on statements.

Barcodes are drawn by CourierX itself (Code 128). QR codes use PyQRCode, which Frappe already depends on. There are no other dependencies.

## Getting started

1. In **CourierX Settings**, set the AWB prefix, currency, volumetric divisor and the number of attempts before a return.
2. Add **hubs**, then **zones** with their postcode prefixes or cities and delivering hub.
3. Check the **services** and add **rate cards**. *Try a Weight* on a card shows the full price breakdown.
4. Add **riders**. Each needs a user, and the CX Rider role is given automatically.
5. Add **merchants**, and generate an API key for those who integrate.
6. Book shipments, print **labels**, and work from the **Scan Station** and the **Rider App**.

## How a parcel moves

```
Booked ─pickup─▶ Picked Up ─scan─▶ At Hub ─manifest─▶ In Transit ─receive─▶ At Hub (delivering hub)
                                                                              │
                                     ┌──────────── run start ─────────────────┘
                                     ▼
                              Out for Delivery ─▶ Delivered
                                     │
                                     └─▶ Failed Attempt ─run complete─▶ At Hub (try again)
                                                                 └─▶ Return to Origin ─▶ … ─▶ Returned
```

- A parcel can only be **cancelled** before pickup.
- A *Lost* parcel can be found again at any hub.

## Charges

| Step | Rule |
|---|---|
| Volume weight | L × W × H (cm) ÷ divisor (5000 by default) |
| Chargeable weight | each piece at the greater of its weight and volume weight, the total rounded up to 0.5 kg |
| Freight | the first slab the weight fits in; above the last slab, its rate plus the extra-weight rate for each started step |
| Surcharges | fuel % of freight, COD % (with a minimum), insurance % of the declared value, the remote area fee |
| Tax | the tax % in settings, on the total |

Charges are recalculated whenever the shipment is saved, until they are billed or settled.

## Promised dates and SLAs

- The promised date is the booking date plus the service's working days: within a zone or between zones.
- A booking after the cut-off starts from the next working day.
- Sundays and the holidays listed in settings are skipped.

| SLA flag | When |
|---|---|
| On Time | before the promised date, or delivered by it |
| At Risk | still on its way on the promised date |
| Late | after the promised date, or delivered after it |

## Cash on delivery

1. The rider must confirm collecting **exactly** the COD amount. With delivery codes switched on, the receiver gets a six-digit code by email when the parcel goes out, and the rider enters it. Only a hash of the code is stored.
2. What riders hold is tracked on the rider, and the hub or finance confirms the **hand-in** after the run.
3. Handed-in cash is **remitted** to the merchant, less charges for merchants who settle that way. A daily job drafts remittances when a merchant's cycle comes round.

## Merchant API

Send the merchant's key in the `X-CourierX-Key` header. Requests are rate limited.

| Method | Endpoint | Does |
|---|---|---|
| POST | `/api/method/courier_x.merchant_api.create_shipment` | books a shipment and returns the AWB, promised date, charges and tracking link |
| POST | `/api/method/courier_x.merchant_api.quote` | prices a parcel without booking it |
| GET | `/api/method/courier_x.merchant_api.track?awb=…` | status, events, attempts and COD collected |
| POST | `/api/method/courier_x.merchant_api.cancel` | cancels a shipment not yet picked up |
| POST | `/api/method/courier_x.merchant_api.request_pickup` | asks for a pickup |

```bash
curl -X POST https://your-site/api/method/courier_x.merchant_api.create_shipment \
  -H "X-CourierX-Key: cxk_..." -H "Content-Type: application/json" \
  -d '{"reference": "ORD-1001", "receiver_name": "Ivy Chen", "receiver_phone": "+1 555 0101",
       "receiver_address": "12 Market Street", "receiver_city": "Northgate", "receiver_postcode": "20045",
       "cod_amount": 40, "pieces": [{"weight": 1.2, "length": 30, "width": 20, "height": 10}]}'
```

A merchant reference can only be used once, so retrying the same order does not book it twice.

## Roles

| Role | Can |
|---|---|
| CX Manager | everything: settings, rate cards, API keys |
| CX Operations | merchants, shipments, pickups, runs, cancellations, lost parcels |
| CX Hub Staff | scanning, manifests, delivery runs, hand-backs, cash hand-ins |
| CX Rider | the Rider App: **only their own** runs, pickups and the shipments on them |
| CX Finance | COD remittances and billing statements |

## Reports, pages and print formats

**Pages**
- **Scan Station**: scanning for every hub step, and the hub's floor.
- **Rider App**: a phone-friendly list of runs and pickups.
- **/track** (public): status, timeline and promised date by AWB.

**Reports**
| Report | Shows |
|---|---|
| CX Shipment Register | every shipment with status, SLA, dates, weights, COD and charges |
| CX SLA Performance | on-time %, first-attempt % and average days by service and zone, merchant or delivering hub |
| CX Delivery Performance | riders' stops, deliveries, failures, success and first-attempt rates and COD |
| CX Failed Deliveries | failure reasons, their share and how many parcels are now returning |
| CX Hub Throughput | parcels in, dispatched, out for delivery and returned per hub per day |
| CX COD Outstanding | COD owed to each merchant, split by cash still with riders and ready to remit |
| CX Merchant Revenue | freight, surcharges, tax and totals per merchant, with billed, deducted and unbilled amounts |

**Print formats**
- CX Shipping Label: 100 mm wide, with a Code 128 barcode, a tracking QR code, the delivering hub and a COD banner
- CX Manifest Sheet
- CX Delivery Run Sheet
- CX COD Remittance Advice

**Workspace**: six number cards, four charts, shortcuts and links to every list and report. On Frappe v16, a dock with one sidebar per module.

## Automation

| Every | Job |
|---|---|
| Hour | refresh the At Risk and Late flags on open shipments |
| Day | alert operations about late shipments and shipments not scanned for a while (48 hours by default), alert finance about riders holding cash, draft COD remittances that are due |

Settings has a *Run Scheduled Checks Now* button.

## Demo data

*CourierX Settings → Load Demo Data* creates:
- three hubs and zones (one with a remote area), an Express service and three rate cards
- three riders with their users, and three merchants
- two weeks of shipments that go through the real code: pickups, inbound scans, manifests between hubs, delivery runs with failures, redeliveries, returns to the sender and hand-backs
- today's run still on the road, and today's bookings half picked up
- a submitted COD remittance and a billing statement

## Running tests

```bash
# pure logic: AWBs, barcodes, rates, zones, promised dates, statuses, reconciliation, COD, stop order
bench --site your-site.local run-tests --app courier_x --module courier_x.tests.test_calculations

# integration: booking, routing, charges, manifests, deliveries, COD, delivery codes, returns, billing
bench --site your-site.local run-tests --app courier_x --module courier_x.tests.test_courier_x
```

## Project structure

```
courier_x/
├── api.py                  # scan station, hub floor, rider app, quotes, settings buttons
├── merchant_api.py         # the merchant API (key in X-CourierX-Key)
├── hooks.py · install.py · tasks.py
├── utils/
│   ├── awb.py              # AWB numbers and check digits (pure)
│   ├── barcode.py          # Code 128 barcodes as SVG (pure)
│   ├── rates.py            # volume and chargeable weight, slabs, surcharges (pure)
│   ├── transit.py          # zones, working days, promised dates, SLA flags (pure)
│   ├── lifecycle.py        # allowed status changes, the return rule (pure)
│   ├── reconcile.py        # manifest reconciliation, COD settlement, stop order (pure)
│   ├── shipments.py · operations.py · billing.py
│   ├── permissions.py      # riders see only their own work
│   ├── labels.py           # barcodes and QR codes for print formats (jinja)
│   ├── erpnext.py          # optional Sales Invoices for statements
│   └── notify.py · reports.py · demo.py · settings.py · roles.py
├── cx_setup/ cx_shipments/ cx_operations/ cx_billing/
├── www/track.html          # the public tracking page
├── templates/emails/       # out for delivery, remittance advice
└── tests/
```

## Contributing

Bug reports, ideas and pull requests are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for the development setup, code style and how to run the tests, and use the [issue forms](https://github.com/usama425/CourierX/issues/new/choose) to report a bug or request a feature.

Security problems should be reported privately as described in [SECURITY.md](SECURITY.md).

## License

MIT. See [license.txt](license.txt).
