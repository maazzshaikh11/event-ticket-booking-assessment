# Gather — event ticket booking

A single-page event booking application built with FastAPI, SQLite, React, HTML and Tailwind CSS. The event discovery and checkout flow is inspired by District; Gather is an independent assessment prototype and is not affiliated with District. The concert hero image is original AI-generated artwork. Users can register, search upcoming events, reserve tickets and cancel eligible bookings. Administrators can create, edit and remove events and add seats.

## Run locally

Requires Python 3.10+ and an internet connection for the React, Babel and Tailwind CDN scripts. The backend serves the frontend; there is no separate frontend build step.

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export JWT_SECRET="$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')"
python app.py --create-admin --email admin@example.com --password 'choose-a-long-password'
python app.py
```

Visit http://127.0.0.1:8000. Log in as the administrator or register as a user. Create an event dated in the future to start booking. The Admin tab is visible only to administrators and includes past events as well as upcoming ones. Admins can use Manage sections to allocate an unbooked event’s available tickets into sections, edit section prices and add availability. After a booking exists, section names and allocations cannot be replaced, preserving booking history. The default `events.db` persists across restarts. Set `DATABASE_PATH` to choose another SQLite file. Keep `JWT_SECRET` stable across restarts if existing sessions should remain valid. Tokens expire after 24 hours. Never use the sample password in a deployed service. For local convenience the example passes the password as a command argument, which can be visible in shell history and process listings.

### Optional sample data

To try the application with 60 fictional sample events and separate attendee/admin accounts, use a disposable database:

```sh
python seed_demo.py --db demo.db
python app.py --db demo.db
```

Sign in as `demo@example.com` / `password123`, or as `admin@gather.demo` / `DemoAdmin123!`. The sample concerts include Bronze, Silver, Gold and Platinum general-admission sections. These are fictional examples, not real venue layouts. These are public sample credentials for local use only. The seeder is repeatable and will not overwrite existing records. It does not refresh dates or restore seats if records already exist; choose a new database to start fresh.

### Checkout and payment

The booking flow shows event details, available sections (if configured), ticket selection, an order review, a simulated checkout, and a final confirmation. The stage map is illustrative and does not represent an actual seating chart. Sections are general admission; individual seats are not assigned, and no inventory is held while browsing. **Payment is simulated:** no payment provider is connected and no money is collected. The final button creates a confirmed booking through the API. Availability and the displayed ticket price are rechecked in the same database transaction before booking; if either has changed the request is rejected. No card or bank details are collected. The assessment does not specify payment processing; integrating a real provider would require a separately designed payment and reservation lifecycle.

## API

All event and booking endpoints require `Authorization: Bearer <token>`. Authentication uses `POST /api/auth/register` and `/api/auth/login`, with JSON `email` and `password`. New accounts have the user role; administrators are created with the command above.

- `GET /api/events` or `/api/events/search`: upcoming events. Search accepts a general `q` (matching name, venue or category) and optional `name`, `venue`, `category`, `date_from`, `date_to`, `min_price` and `max_price` filters. Dates are timezone-aware ISO 8601 timestamps; bounds are inclusive.
- `POST /api/events`, `PUT /api/events/{id}`, `DELETE /api/events/{id}`: administrator operations. Event JSON contains `code`, `name`, `venue`, `category`, `starts_at` (ISO 8601 with timezone), `price` (decimal currency amount), and `seats_available` (whole number). Updating an event replaces all those fields.
- `GET /api/events/{id}/sections`: list section prices and remaining tickets. `PUT` on the same path creates/replaces sections only before any booking exists; section quantities must sum to remaining event availability. `PUT /api/events/{id}/sections/{section_id}` updates an existing section’s price and description (administrator only).
- `POST /api/events/{id}/add-seats`: administrator operation with `{"seats": 50}`; for a sectioned event, optionally include `section_id`. Otherwise tickets are added to the first section.
- `GET /api/admin/events`: administrator-only list including past events.
- `POST /api/events/{id}/book`: `{"tickets": 2}`. Optionally include `section_id` to select one section and `expected_price` to check the per-ticket price. For compatibility, omitting `section_id` allocates across sections in order as needed; a multi-section booking totals the actual prices. Cancellation restores the precise allocation.
- `GET /api/bookings/me`; `POST /api/bookings/{id}/cancel`.

Prices are stored as integer cents, and bookings record their total at the time of purchase. Booking and cancellation run in SQLite write transactions, preventing overselling and double cancellation. Deleting an event hides it from search while retaining booking history. An administrator can edit the number of available seats directly; that field is remaining availability, not total venue capacity. Currency is displayed as INR for this demo.

## Tests

```sh
python -m unittest discover -s tests -v
```

The suite includes 16 tests covering sample-data seeding, authentication and role restrictions, admin event management, past-event restrictions, validation and seat restoration, cancellation ownership and repeat cancellation, event-code uniqueness, search, price snapshots and stale checkout prices, and concurrent requests for the last seat. The suite starts an ephemeral server with a temporary on-disk SQLite database.

See [REQUIREMENTS_AUDIT.md](REQUIREMENTS_AUDIT.md) for an item-by-item assessment checklist and remaining submission work.

## My AI Usage

OpenAI Codex was used to interpret the assessment, create the initial tests and implementation, debug test failures, write the React interface and documentation, and check the app in a browser. The first commit records the failing tests before implementation; subsequent commits contain AI co-author trailers. AI accelerated implementation and helped surface edge cases, but generated code and design decisions still need independent review, especially before production or assessment submission. The candidate should replace this workflow reflection with their own accurate experience after reviewing the work.

**Before submission:** Add the complete, unedited export of every AI conversation used for the assessment in `prompts/`, including this one. The assistant cannot access a complete export of the conversation from this environment. Add application screenshots to the README. Review the code, test it personally, and ensure you can explain the design and AI usage. Commit these additions with appropriate AI attribution before creating the final bundle or publishing the repository.

## Scope and limitations

This is an assessment prototype, not a production deployment. It does not implement real payments, email verification, rate limiting, a password reset flow, automated frontend tests, token revocation, a temporary ticket-hold system, individual seat selection, venue-specific maps, or a production configuration. The frontend requires third-party CDNs and is not optimized for offline use. Do not expose the development server to the internet unchanged.
