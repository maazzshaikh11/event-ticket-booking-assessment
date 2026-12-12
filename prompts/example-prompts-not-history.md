# Illustrative prompts for an event-booking assessment

**These are hypothetical examples written after the project was built. They are not the prompts actually used, an exported chat history, or a substitute for the complete, unedited AI history required by the assessment.**

A student working on a similar assignment might ask:

1. **Understand the requirements**
   > Help me turn this assessment brief into a checklist of API endpoints, business rules, frontend features, tests, and deliverables. Identify ambiguities and distinguish required features from optional enhancements.

2. **Plan the design**
   > Suggest a small, maintainable architecture for a React frontend and Python API backed by SQLite. Explain how to model users, events, bookings, and ticket availability. Keep the design appropriate for an assessment.

3. **Start with tests**
   > Help me identify meaningful test cases for registration, authentication, unique event codes, booking, cancellation, and admin authorization. Include invalid input and boundary cases. I want to write tests before implementing each behavior.

4. **Prevent overselling**
   > Explain how two concurrent booking requests could oversell tickets. How can a SQLite transaction prevent this? Suggest a test that verifies only one request can reserve the final ticket.

5. **Build the API**
   > Review my proposed endpoint design against the brief. Help me implement one endpoint at a time, with validation and clear error responses. Explain each design decision so I can understand and review the code.

6. **Build and review the interface**
   > Help me create a responsive React interface for searching events, booking tickets, viewing bookings, and managing events as an administrator. Make sure loading, error, empty, and sold-out states are understandable.

7. **Explore concert sections**
   > How do general-admission zones and assigned seats differ? Suggest a simple way to show Bronze, Silver, Gold, and Platinum sections without implying that an illustrative stage map is the venue’s real seating plan.

8. **Review booking integrity**
   > Review my booking and cancellation logic for race conditions, incorrect prices, unauthorized cancellations, and inventory that is not restored correctly. Suggest tests for any concrete problems you find.

9. **Document the work**
   > Review my README against the assessment deliverables. Help me write setup instructions and explain AI usage accurately. Clearly label any simulated payment functionality and other limitations.

10. **Prepare for review**
    > Ask me interview questions about my implementation, trade-offs, tests, and use of AI. After I answer, point out gaps and suggest what I should revisit in the code.
