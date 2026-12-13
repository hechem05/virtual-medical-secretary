I found **two concrete rule bugs** and **one concurrency-test gap**.

1. **Off-grid seconds are accepted, and the stored appointment can be shorter than its service duration.**  
   **Files/functions:** `app/booking/engine.py`, `_check_slot`, `book`, and `reschedule`.  
   **Scenario:** A request starts at `10:00:30`. `_check_slot` strips seconds for grid validation and computes the end from `10:00:00`, but `book` and `reschedule` store the original start. A 20-minute service is therefore stored as `10:00:30–10:20:00`, with an off-grid start and a 19½-minute interval.  
   **Fix:** Reject nonzero seconds and microseconds, or normalize once and use the normalized start consistently for validation, conflict checks, and persistence.

2. **Staff bookings bypass the three-future-appointments limit.**  
   **File/function:** `app/booking/engine.py`, `book`.  
   **Scenario:** A receptionist books four or more future appointments for one patient. The limit check runs only when `not staff`, although SPEC section 2 says the maximum is three per patient without a staff exception.  
   **Fix:** Enforce the limit for staff bookings too, unless the product policy is explicitly changed. Add a receptionist booking test at the limit.

3. **The parallel test helper can leave timed-out workers running.**  
   **File/function:** `tests/test_concurrency.py`, `run_parallel`.  
   **Scenario:** If a worker is still active after `join(timeout=120)`, the helper returns without checking that thread. That worker can continue changing the shared test database after the test reports results, contaminating later tests or making a passing result incomplete.  
   **Fix:** After joining, assert every thread terminated; report the timed-out workers and fail the test.

**Transaction review:** In the supplied `app/db/base.py`, the `connect` handler sets `isolation_level=None`, so pysqlite does not emit its own `BEGIN`. The `begin` handler then issues `BEGIN {mode}` using the connection’s execution options; the write session factory binds to an `OptionEngine` with `sqlite_begin="IMMEDIATE"`, while the ordinary factory uses the default `DEFERRED`. In the supplied booking operations, the first database access occurs inside `db.write()`, so I see no pre-lock ORM query or autoflush before the immediate transaction begins. I found no double-booking path in these supplied flows.