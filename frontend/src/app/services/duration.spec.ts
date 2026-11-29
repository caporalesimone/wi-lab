/**
 * formatDuration: only the units that are not zero, except the seconds, which are always shown
 * with two digits (the total reserved time of a card and the uptime of the toolbar).
 *
 * Runs with Node's test runner (`make frontend-test`), no browser.
 */
import { strict as assert } from 'node:assert';
import { describe, it } from 'node:test';
import { formatDuration } from './duration';

describe('formatDuration', () => {
  it('always shows the seconds with two digits', () => {
    assert.equal(formatDuration(0), '00s');
    assert.equal(formatDuration(5), '05s');
    assert.equal(formatDuration(45), '45s');
    assert.equal(formatDuration(240), '4m 00s');
    assert.equal(formatDuration(275), '4m 35s');
  });

  it('leaves out the larger units that are zero', () => {
    assert.equal(formatDuration(3 * 86400 + 5), '3d 05s');
    assert.equal(formatDuration(3600), '1h 00s');
    assert.equal(formatDuration(22 * 86400 + 23 * 3600 + 14 * 60 + 22), '22d 23h 14m 22s');
  });

  it('drops the fraction and never goes below zero', () => {
    assert.equal(formatDuration(59.9), '59s');
    assert.equal(formatDuration(-3), '00s');
  });
});
