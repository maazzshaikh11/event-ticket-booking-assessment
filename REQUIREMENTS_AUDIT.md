# Assessment requirements audit

This audit is based on the four-page “TDD Kata: Event Ticket Booking System” assessment supplied with the invitation. Status distinguishes implemented behavior from evidence still needed for submission.

## Backend and business rules

- **Allowed backend and persistent database — implemented:** Python/FastAPI with an on-disk SQLite database. Setup is in the README.
- **Registration, login and token authentication — implemented:** register and login issue signed, expiring tokens; event and booking endpoints require authentication. The API tests cover valid registration, login failure, duplicate accounts and unauthenticated access.
- **Admin event creation, update and deletion — implemented:** API endpoints enforce the admin role. The admin interface has create/edit/delete controls. Automated tests cover create, update, delete, duplicate codes and role checks; the browser check opened the editor but did not exercise every admin action end-to-end.
- **List upcoming events and search — implemented:** name, venue, category, inclusive date range and price range are supported. The API suite exercises matching and nonmatching searches; direct search, optional filters, category filtering and pagination were also checked in a browser; the catalogue shows up to 50 events per page.
- **Event fields and unique code — implemented:** ID, code, name, venue, category, timezone-aware date/time, price and remaining seats are stored. Duplicate codes are rejected on creation and update. Deleted events retain their code and booking history.
- **Book a whole number of tickets without exceeding availability — implemented:** input and availability are validated in a database write transaction. Invalid requests do not change seats. Tests cover zero, negative, fractional, boolean and excessive counts, as well as concurrent attempts at the final seat.
- **Do not book past events — implemented and tested.**
- **Booking record — implemented and tested:** user, event, quantity, purchase-time total, booking timestamp and status are stored. User-specific listing excludes other users’ bookings.
- **Cancellation — implemented and tested:** only the owner can cancel, only before the event starts, only once; seats are restored and the status becomes cancelled.
- **Add seats — implemented:** admin endpoint and interface; admin authorization and a successful API request are tested.

## Frontend

- **HTML5, CSS3, Tailwind and React SPA — implemented:** served by the backend; CDN access is required.
- **Registration and login, dashboard, search, booking and My Bookings — implemented:** manual browser checks covered sign-in, catalogue, search category, pagination, booking review and confirmation, and bookings page. Automated browser tests are not present.
- **Ticket choice and sold-out/started state — implemented:** the review dialog validates quantity and the button is disabled when sold out or started. Past events are omitted from the upcoming list. The API enforces the rules independently. Sold-out and started UI states have not been separately browser-tested.
- **Cancellable-booking button — implemented:** disabled for cancelled bookings or after the event start. The API independently enforces ownership and timing.
- **Admin forms and controls — implemented:** create, update, delete and add seats. See the backend note above for browser-test limits.
- **Responsive and visually appealing — implemented with responsive styles; partial verification:** desktop browser was checked; mobile layouts and assistive-technology behavior require a complete manual review before submission.
- **Ticket sections — optional extension:** sample concerts have Bronze, Silver, Gold and Platinum inventory and an illustrative zone map. Each section is general admission; no seat numbers or holds are provided. Prices and remaining inventory are validated transactionally.
- **Payment — optional extension:** the checkout screen is explicitly a simulation; no payment provider is required by the assessment and no money is collected.
- **At least 50 events — user-requested addition:** the optional seeder creates 60 fictional sample events in five categories. A fresh-seed test verifies count, categories, unique codes and repeatability.

## Process and submission

- **TDD and meaningful tests — partial evidence:** the repository starts with a failing test-first commit, and a later admin/checkout test-first commit precedes its implementation. Sixteen meaningful integration/seed tests pass. This is not proof that every feature followed a complete red-green-refactor cycle; no coverage percentage has been measured.
- **Clean code and Git history — present, review still advised:** the repository is fresh and has descriptive AI-attributed commits. The API and UI are relatively compact and would benefit from further modularization and independent review.
- **AI co-authorship and README disclosure — present:** existing commits include an AI co-author trailer and the README explains AI usage. The candidate must personally review and make the reflection accurate to their own experience.
- **Comprehensive README and test report — present:** setup, limitations and test instructions are documented in README.md and TEST_REPORT.md.
- **Application screenshots in README — missing:** capture and add screenshots of the finished app before submission.
- **Complete, unedited AI history in `prompts/` — missing:** export every assessment-related chat as required, with only the allowed redactions. This assistant cannot access a complete chat export through its current tools.
- **Public repository or verified Git bundle — draft bundle available:** a bundle can be generated and verified after all required material is committed. The current bundle is not final while screenshots and chat history are missing. Confirm the first commit was created after receiving the assessment; the assistant cannot independently verify when the invitation arrived.
- **Optional deployment — not provided.**
