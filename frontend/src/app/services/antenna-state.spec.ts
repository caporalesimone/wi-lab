/**
 * antennaState: every `state` of GET /antennas has a label, a colour and a tooltip.
 *
 * Runs with Node's test runner (`make frontend-test`), no browser.
 */
import { strict as assert } from 'node:assert';
import { describe, it } from 'node:test';
import { AntennaStatus } from '../models/network.models';
import { antennaState } from './antenna-state';

const ALL: AntennaStatus[] = [
  'unavailable', 'recovering', 'cleaning_up', 'stop_failed', 'starting', 'start_failed',
  'restoring_ap', 'restoring_dhcp', 'dhcp_failed', 'restore_failed', 'active', 'reserved', 'free',
];

describe('antennaState', () => {
  it('gives every state a label and a tooltip', () => {
    for (const state of ALL) {
      const shown = antennaState(state);
      assert.ok(shown.label.length > 0 && shown.hint.length > 0, state);
    }
  });

  it('colours the states', () => {
    assert.equal(antennaState('active').tone, 'ok');
    assert.equal(antennaState('free').tone, 'idle');
    assert.equal(antennaState('reserved').tone, 'neutral');
    assert.equal(antennaState('restoring_ap').tone, 'wait');
    assert.equal(antennaState('unavailable').tone, 'fault');
  });

  it('shows an unknown state as it is', () => {
    assert.equal(antennaState('new_state' as AntennaStatus).label, 'new_state');
  });
});
