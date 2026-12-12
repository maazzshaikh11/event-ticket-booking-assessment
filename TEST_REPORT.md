# Test report

Command: `python -m unittest discover -s tests -v`

Result: 7 tests passed. These integration tests cover registration and login, authorization, admin listing and management, invalid ticket counts, booking and cancellation, cancellation ownership and repeat cancellation, event-code uniqueness on creation and update, search, booking price snapshots, past-event restrictions, a price change during checkout, and concurrent attempts to reserve the final seat. Each test uses a temporary SQLite file and an ephemeral local HTTP server.

Manual browser checks: registration and login, event listing, ticket review, payment simulation, booking confirmation, admin event listing and loading an event for editing. The payment step is a simulation and does not charge money. Responsive layouts and every admin operation have not been manually checked end-to-end; the backend admin operations are covered by integration tests.
