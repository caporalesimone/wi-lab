# UI-CARDS: The Same Size for All the Cards

**Release:** 4.0.1  
**Type:** correction of the web UI  

## What changed

A card reserved by another user was higher than a free card. It had one more header line
("Reserved by") and a larger "Access point not active" message.

- The line "Reserved by" keeps its place on each card. It is hidden when nobody else holds the
  antenna.
- The message "Access point not active" has the same size as "This device is available for
  reservation".
- The grid does not make the cards of a row higher. A card with an active access point can be
  higher, and the other cards do not change.

## Why

The cards of the web UI changed their size when another user reserved an antenna.
