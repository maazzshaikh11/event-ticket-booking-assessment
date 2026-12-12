# Test report

Command: `python -m unittest discover -s tests -v`

Result: 4 tests passed. These integration tests cover registration and login, authorization, invalid ticket counts, booking and cancellation, cancellation ownership, duplicate event codes, search, booking price snapshots, and concurrent attempts to reserve the final seat. Each test uses a temporary SQLite file and an ephemeral local HTTP server.

Manual browser check: the registration form, dashboard, and empty bookings page loaded successfully. Admin workflows and responsive layouts have not been manually verified end-to-end.
