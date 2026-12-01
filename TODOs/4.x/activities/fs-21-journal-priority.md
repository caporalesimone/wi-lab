# Diagnostics: Tracebacks Lose the Journal Priority (FS-21)

**Priority:** 4.1.0  
**Status:** NOT STARTED  
**Estimated Effort:** ~2 hours  

**Severity:** Low · **Confidence:** Confirmed (`journalctl -u wi-lab -p err | grep -c Traceback`
gives 0; without `-p` it gives 32) · **File:** [wilab/log.py](../../../wilab/log.py)

**Problem.** The prefix `<N>` is on the first line of a record only, and journald divides the record
into lines. The lines after the first have no priority.

**How to correct it.** A `Formatter` that puts the prefix on each line when it writes to the journal.
