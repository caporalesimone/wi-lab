export type RecoveryState = 'recovering' | 'unavailable';
/** `state` of an antenna in GET /antennas: one value, the first that applies in this order. */
export type AntennaStatus =
  'unavailable' | 'recovering' | 'cleaning_up' | 'stop_failed' |
  'starting' | 'start_failed' | 'restoring_ap' | 'restoring_dhcp' | 'dhcp_failed' | 'restore_failed' |
  'active' | 'reserved' | 'free';
/** `state` of GET /access-point/{reservation_id}: an operation in progress, or `active` / `reserved`. */
export type AccessPointState = RuntimeState | 'active' | 'reserved';
export type RuntimeState =
  'starting' | 'start_failed' |
  'restoring_ap' | 'restoring_dhcp' | 'dhcp_failed' | 'restore_failed' | 'stop_failed';

/** Why the last create failed (state start_failed). */
export interface StartError {
  code: number;
  reason: string;
  message: string;
  stage?: string | null;
}

/** Watchdog repairs over the whole reservation; the counters never decrease. */
export interface Restarts {
  ap: number;
  dhcp: number;
  last_at: string | null;
  last_reason: string | null;
}

export type ChannelWidth = 20 | 40 | 80;
export type WifiGeneration = 4 | 5 | 6;

export type Band = '2.4ghz' | '5ghz';

/** A channel a create can use on an antenna, with the widths it can be the primary of. */
export interface ChannelOption {
  channel: number;
  frequency_mhz: number;
  max_power_dbm: number;
  dfs: boolean;
  channel_widths: ChannelWidth[];
}

export interface BandOptions {
  wifi_generations: { wifi_generation: WifiGeneration; channel_widths: ChannelWidth[] }[];
  channels: ChannelOption[];
}

/** GET /antennas/{interface}/capabilities: what a network on the antenna can use. */
export interface AntennaCapabilities {
  interface: string;
  encryptions: string[];
  bands: Record<Band, BandOptions>;
}

/** The same reservation object as in the reservation and network answers. */
export interface StatusReservation {
  /** ID of the reservation: every API client with the token can read it. */
  reservation_id: string;
  expires_at: string | null;
  expires_in: number | null;
  /** IP address of the API client that made the reservation; null if not known. */
  api_client_ip?: string | null;
}

export interface InterfaceInfo {
  interface: string;
  display_name: string;
  state: AntennaStatus;
  /** null: no reservation holds the antenna. Unlimited: both fields null. */
  reservation: StatusReservation | null;
  /** Real time that reservations held the antenna since the server started. */
  reserved_seconds: number;
}

export interface ReservationPolicy {
  min_seconds: number;
  max_seconds: number;
  allow_unlimited: boolean;
}

export interface ServiceState {
  /** `degraded`: at least one entry in `degraded_reasons`. */
  health: 'good' | 'degraded';
  /** Antennas a reservation would get now. */
  free_antennas: number;
  /** Why the service is degraded; empty when health is good. */
  degraded_reasons: { code: string; interface: string | null; message: string }[];
  /** Security updates installed on the host that need a restart; never done automatically. */
  restart_required: RestartRequired | null;
}

/** GET /status: version, service health and the detail of the health checks. */
export interface StatusResponse {
  version: string;
  /** When the service started (UTC, RFC 3339). */
  started_at?: string;
  /** Seconds since the service started. */
  uptime_seconds?: number;
  service: ServiceState;
  checked_at?: string | null;
  check_interval_seconds?: number;
  checks?: Record<string, unknown>;
}

/** GET /antennas: the antennas, how many are free and the reservation limits. */
export interface AntennaListResponse {
  free_antennas: number;
  reservation_policy: ReservationPolicy;
  antennas: InterfaceInfo[];
}

export interface RestartRequired {
  /** A library Wi-Lab loaded was replaced: `systemctl restart wi-lab`. */
  service: boolean;
  /** An update asks for a reboot of the host. */
  system: boolean;
  since: string | null;
  message: string;
}

export interface ReservationRequest {
  duration_seconds: number;
  /** Reserve this antenna only (from antennas[] of GET /antennas); null: the server selects one. */
  interface: string | null;
  /** Required: a new value for each new reservation; the same value only to repeat the same request. */
  idempotency_key: string;
}

/** What the reservation dialog returns: the key is added when the request is sent. */
export type ReservationChoice = Omit<ReservationRequest, 'idempotency_key'>;

/** Body and answer of PUT /access-point/{reservation_id}/internet; also `internet` of the network. */
export interface InternetState {
  enabled: boolean;
}

export interface ReservationResponse {
  reservation_id: string;
  display_name: string;
  interface: string;
  expires_at: string | null;
  expires_in: number | null;
  idempotency_key: string | null;
}

/** GET /access-point/{reservation_id}: sections are null while the network is not running. */
export interface NetworkStatus {
  interface: string;
  active: boolean;
  state: AccessPointState;
  reservation: {
    expires_at: string | null;
    expires_in: number | null;
  };
  restarts?: Restarts;
  error?: StartError | null;
  radio: {
    band: string;
    channel: number;
    channel_width: { requested: ChannelWidth; reported: number | null };
    wifi_generation: WifiGeneration;
    enable_generation_fallback?: boolean;
    enable_ht_vht_capab?: boolean;
    tx_power?: {
      requested_level: number;
      reported_level?: number | null;
      reported_dbm?: number | null;
    } | null;
  } | null;
  wifi: {
    ssid: string;
    hidden: boolean;
    security: { encryption: string; password: string | null };
  } | null;
  ip: {
    subnet: string;
    gateway: string | null;
    dhcp_range: { start: string; end: string } | null;
    dns_server: string | null;
  } | null;
  internet: InternetState | null;
  captive_portal: { enabled: boolean; url: string | null } | null;
  clients: ClientInfo[] | null;
}

/** POST /access-point/{reservation_id} body: only radio and wifi are required. */
export interface NetworkCreateRequest {
  radio: {
    band: string;
    channel: number;
    channel_width?: ChannelWidth;
    wifi_generation?: WifiGeneration;
    /** Default true; false: only clients of wifi_generation or newer. */
    enable_generation_fallback?: boolean;
    /** Default true; false: the AP announces none of the optional 802.11n/ac features. */
    enable_ht_vht_capab?: boolean;
    tx_power_level: number;
  };
  wifi: {
    ssid: string;
    hidden?: boolean;
    security: { encryption: string; password?: string };
  };
  internet?: { enabled?: boolean };
  captive_portal?: { enabled?: boolean };
}

export interface ClientInfo {
  mac: string;
  ip: string;
  captive_authorized?: boolean;
}

export interface ApiErrorDetail {
  code: number;
  reason: string;
  message?: string;
}

export interface NoDeviceAvailableError extends ApiErrorDetail {
  next_available_at: string | null;
  next_available_in: number | null;
}
