# Test report

Command: `python -m unittest discover -s tests -v`

Result: 11 tests passed. Integration tests cover registration and login, authorization, admin listing and management, invalid ticket counts, booking records and cancellation, cancellation ownership and repeat cancellation, unique event codes on creation and update, general search and each search criterion, price snapshots, past-event restrictions, a price change during checkout, concurrent attempts to reserve the final seat, and repeatable seeding of 60 uniquely coded fictional events. Each API test uses a temporary SQLite file and an ephemeral local HTTP server.

Manual browser checks: registration and login, event listing, category filtering and pagination, event details, ticket selection, payment simulation, booking confirmation, admin event listing and loading an event for editing. The payment step is a simulation and does not charge money. Responsive layouts, sold-out states and every admin operation have not been manually checked end-to-end; backend admin operations and booking rules have integration coverage.
