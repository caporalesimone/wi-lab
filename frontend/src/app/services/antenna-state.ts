import { AntennaStatus } from '../models/network.models';

/** How a card colours the state: ok (green), idle (blue), neutral (grey), wait (amber), fault (red). */
export type StateTone = 'ok' | 'idle' | 'neutral' | 'wait' | 'fault';

const STATES: Record<AntennaStatus, { label: string; tone: StateTone; hint: string }> = {
  unavailable: { label: 'Unavailable', tone: 'fault', hint: 'Quarantined; no USB reset runs. Wi-Lab examines it again, up to every 15 min.' },
  recovering: { label: 'Recovering', tone: 'wait', hint: 'Quarantined; Wi-Lab resets the antenna and examines it.' },
  cleaning_up: { label: 'Cleaning up', tone: 'wait', hint: 'A cleanup failed; Wi-Lab holds the antenna and repeats it.' },
  stop_failed: { label: 'Stop not complete', tone: 'fault', hint: 'The stop of the owner did not complete; the owner repeats it.' },
  starting: { label: 'Starting', tone: 'wait', hint: 'A create runs.' },
  start_failed: { label: 'Start failed', tone: 'fault', hint: 'The last create failed; the reservation is valid.' },
  restoring_ap: { label: 'Restoring the access point', tone: 'wait', hint: 'The watchdog restarts the access point.' },
  restoring_dhcp: { label: 'Restarting DHCP', tone: 'wait', hint: 'The watchdog restarts DHCP; the access point stays up.' },
  dhcp_failed: { label: 'DHCP failed', tone: 'wait', hint: 'In 5 s the watchdog restarts the full access point.' },
  restore_failed: { label: 'Restore failed', tone: 'fault', hint: 'The restart failed; the watchdog tries again.' },
  active: { label: 'Access point active', tone: 'ok', hint: 'The access point runs.' },
  reserved: { label: 'Reserved', tone: 'neutral', hint: 'A reservation holds the antenna; no access point runs.' },
  free: { label: 'Free', tone: 'idle', hint: 'A reservation can get it.' },
};

/** The label, colour and tooltip of `state` of GET /antennas. */
export function antennaState(state: AntennaStatus): { label: string; tone: StateTone; hint: string } {
  return STATES[state] ?? { label: state, tone: 'neutral', hint: '' };
}
