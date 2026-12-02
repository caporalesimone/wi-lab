# FS-21: Each Line of a Traceback Has Its Journal Priority

**Release:** 4.1.0  
**Type:** correction (diagnostics)  

## What changed

Under systemd, each line that the service writes starts with its syslog priority (`<3>` for
`ERROR`). Before, only the first line of a record had the prefix. journald divides a record into
lines, thus the lines after the first one got the default priority.

Now `JournalFormatter` in `wilab/log.py` puts the prefix at the start of each line of a record:
the lines of a traceback and the lines of a message on more lines.
`test_logging_rules.py` checks it.

## Why

`journalctl -u wi-lab -p err` showed the first line of an error, but not its traceback
(`journalctl -u wi-lab -p err | grep -c Traceback` gave 0). The commands to read the journal are in
[readme-dev.md](../../readme-dev.md).
