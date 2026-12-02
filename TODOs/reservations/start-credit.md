# Reservation: The Start Uses Time of the Reservation (START-CREDIT)

**Priority:** not planned  
**Status:** PROPOSED. It waits for a decision of the user.  
**Estimated Effort:** ~1 day  

**Problem.** The time of the reservation starts when the reservation is made, and it does not stop.
The start of the access point uses this time: usually 0.5 s to 6 s, but up to approximately 80 s
with the retries, and approximately 7 minutes on a DFS channel. A reservation of 10 minutes can keep
only 3 minutes after a slow DFS start.

**Proposal.** At the end of the start (`active` or `start_failed`), add the time from the `202` to
the result to the expiry of the reservation.

- A maximum credit for each reservation, for example 10 minutes. Without a maximum, an API client
  that sends a failing create in a loop can make the reservation longer without limit.
- Only the time from the `202` to the result counts. The time between the reservation and the create
  does not count.
- An unlimited reservation does not change.
- A field shows the credit, for example `start_credit_seconds`.
- An API client that waits for the antenna sees a later `next_available_at`.

Open decisions: the maximum credit, and whether the restores of the watchdog also count.
