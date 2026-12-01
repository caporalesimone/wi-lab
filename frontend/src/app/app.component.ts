import { Component, OnInit, OnDestroy } from '@angular/core';
import { CommonModule } from '@angular/common';
import { MatToolbarModule } from '@angular/material/toolbar';
import { MatCardModule } from '@angular/material/card';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { MatSnackBar, MatSnackBarModule } from '@angular/material/snack-bar';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { MatTooltipModule } from '@angular/material/tooltip';
import { NetworkCardComponent } from './components/network-card/network-card.component';
import { AntennaChoice, ReservationDialogComponent } from './components/reservation-dialog/reservation-dialog.component';
import { ConfirmReleaseAllDialogComponent } from './components/confirm-release-all-dialog/confirm-release-all-dialog.component';
import { TokenDialogComponent } from './components/token-dialog/token-dialog.component';
import { forkJoin } from 'rxjs';
import { WilabApiService } from './services/wilab-api.service';
import { AuthService } from './services/auth.service';
import {
  AntennaStatus,
  InterfaceInfo,
  RecoveryState,
  RuntimeState,
  ReservationPolicy,
  ReservationRequest,
  ReservationResponse,
  AntennaListResponse, NoDeviceAvailableError, RestartRequired, StatusResponse } from './models/network.models';
import { ApiError, RecoveryCode, apiErrorToast, retryAfterSeconds } from './services/recovery-response';
import { formatDuration } from './services/duration';

/** The values of `state` of an antenna that are an operation in progress on its access point. */
const RUNTIME_STATES = new Set<AntennaStatus>([
  'stop_failed', 'starting', 'start_failed', 'restoring_ap', 'restoring_dhcp', 'dhcp_failed', 'restore_failed',
]);

/** Unified view-model for each interface card. */
export interface InterfaceSlot {
  display_name: string;
  interface: string;
  /** True when reserved by another user (regardless of unlimited or timed) */
  occupiedByOther: boolean;
  /** Remaining seconds for other user's timed reservation, null if unlimited or not occupied */
  otherReservationSeconds: number | null;
  /** IP address of the API client that holds another user's reservation, null if not known */
  otherReservationIp: string | null;
  /** ID of another user's reservation: the card reads its access point, read only */
  otherReservationId: string | null;
  /** Real time reserved since the server started, when the list arrived (Date.now() in `reservedAt`) */
  reservedSeconds: number;
  reservedAt: number;
  /** A reservation holds the antenna now: the reserved time grows between two lists */
  reservedRunning: boolean;
  /** `state` of GET /antennas: shown on the card */
  state: AntennaStatus;
  recoveryState?: RecoveryState;
  runtimeState?: RuntimeState | null;
  /** Set when this client owns the reservation */
  myReservation: ReservationResponse | null;
}

/** A UUID v4. crypto.randomUUID() exists only in a secure context (HTTPS or localhost). */
function newIdempotencyKey(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hex = Array.from(bytes, b => b.toString(16).padStart(2, '0')).join('');
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [
    CommonModule,
    MatToolbarModule,
    MatCardModule,
    MatButtonModule,
    MatIconModule,
    MatProgressSpinnerModule,
    MatSnackBarModule,
    MatDialogModule,
    MatTooltipModule,
    NetworkCardComponent
  ],
  templateUrl: './app.component.html',
  styleUrl: './app.component.scss'
})
export class AppComponent implements OnInit, OnDestroy {
  title = 'Wi-Lab Network Management';
  version: string | null = null;
  /** Server uptime for the toolbar ("3d 4h"), and the start time for its tooltip. */
  uptimeText: string | null = null;
  startedAtText = '';
  /** Uptime of the last status and when it arrived: the toolbar counts the seconds between two statuses. */
  private uptimeBase: { seconds: number; at: number } | null = null;
  private uptimeTimer: ReturnType<typeof setInterval> | null = null;
  loading = true;
  error: string | null = null;
  lockIcon = 'lock';

  /** All interface slots (one per system interface) */
  slots: InterfaceSlot[] = [];
  /** Why the service is degraded (GET /status service.degraded_reasons), with antenna names. */
  degradedReasons: string[] = [];
  /** Security updates that need a restart (GET /status service.restart_required): the red bar. */
  restartRequired: RestartRequired | null = null;

  /** Whether the server allows unlimited reservations */
  allowUnlimitedReservation = false;
  reservationPolicy: ReservationPolicy = { min_seconds: 60, max_seconds: 86400, allow_unlimited: false };

  /** Error info when all devices are busy */
  capacityError: NoDeviceAvailableError | null = null;
  /** The antenna asked in the reservation that answered 409 / 1005; null: any free antenna. */
  capacityInterface: string | null = null;
  capacityCountdown = 0;
  reservationPending = false;
  releaseAllPending = false;
  recoveryRequest: ReservationRequest | null = null;
  /** The Idempotency-Key of recoveryRequest: the retry repeats the same request. */
  private recoveryKey: string | null = null;
  recoveryCountdown = 0;
  private recoveryTimer: ReturnType<typeof setInterval> | null = null;
  private capacityTimer: ReturnType<typeof setInterval> | null = null;
  private statusTimer: ReturnType<typeof setInterval> | null = null;

  private static readonly STORAGE_KEY = 'wilab_my_reservations';

  /** Keep track of my reservations by interface name */
  private myReservations = new Map<string, ReservationResponse>();

  constructor(
    private apiService: WilabApiService,
    private authService: AuthService,
    private dialog: MatDialog,
    private snackBar: MatSnackBar
  ) {}

  public ngOnInit(): void {
    if (!this.authService.hasToken()) {
      this.promptForToken(true);
    } else {
      this.restoreReservations();
    }
  }

  public ngOnDestroy(): void {
    this.clearCapacityTimer();
    this.cancelRecoveryRetry();
    if (this.statusTimer !== null) {
      clearInterval(this.statusTimer);
      this.statusTimer = null;
    }
    if (this.uptimeTimer !== null) {
      clearInterval(this.uptimeTimer);
      this.uptimeTimer = null;
    }
  }

  public get availableCount(): number {
    return this.slots.filter(s => s.myReservation === null && !s.occupiedByOther && !s.recoveryState).length;
  }

  public get reservedCount(): number {
    return this.slots.filter(s => s.myReservation !== null || s.occupiedByOther).length;
  }

  public get hasAnyReservation(): boolean {
    return this.myReservations.size > 0;
  }

  /** Restore saved reservations from localStorage, validate each against API. */
  private restoreReservations(): void {
    const saved = localStorage.getItem(AppComponent.STORAGE_KEY);
    if (!saved) {
      this.finishRestore();
      return;
    }

    let entries: Array<{ key: string; value: ReservationResponse }> = [];
    try {
      entries = JSON.parse(saved);
    } catch {
      localStorage.removeItem(AppComponent.STORAGE_KEY);
      this.finishRestore();
      return;
    }

    if (entries.length === 0) {
      this.finishRestore();
      return;
    }

    // Validate each saved reservation against the API
    let pending = entries.length;
    for (const entry of entries) {
      this.apiService.getReservation(entry.value.reservation_id).subscribe({
        next: (res: ReservationResponse) => {
          this.myReservations.set(res.interface, res);
          pending--;
          if (pending === 0) this.finishRestore();
        },
        error: (err: ApiError) => {
          // Only a 404 means the reservation is gone (REV-14). A server restarting
          // (status 0), a 401 or a 5xx must not lose the ID: keep the saved one and
          // let the card find out; a later 404 releases it there.
          if (err.originalError?.status !== 404) {
            this.myReservations.set(entry.key, entry.value);
            this.snackBar.open(apiErrorToast('Could not check a saved reservation; it is kept', err), 'Close', {
              duration: 8000, panelClass: ['error-snackbar'],
            });
          }
          pending--;
          if (pending === 0) this.finishRestore();
        }
      });
    }
  }

  private finishRestore(): void {
    this.persistReservations();
    this.loadStatus();
    this.statusTimer = setInterval(() => this.refreshStatus(), 10000);
  }

  private persistReservations(): void {
    const entries = Array.from(this.myReservations.entries()).map(
      ([key, value]) => ({ key, value })
    );
    if (entries.length > 0) {
      localStorage.setItem(AppComponent.STORAGE_KEY, JSON.stringify(entries));
    } else {
      localStorage.removeItem(AppComponent.STORAGE_KEY);
    }
  }

  public loadStatus(): void {
    this.loading = true;
    this.error = null;
    this.overview().subscribe({
      next: ({ status, antennas }) => {
        this.version = status.version;
        this.reservationPolicy = antennas.reservation_policy ?? this.reservationPolicy;
        this.allowUnlimitedReservation = this.reservationPolicy.allow_unlimited;
        this.title = `Wi-Lab Network Management - ${this.version}`;
        this.buildSlots(antennas.antennas);
        this.showDegradedReasons(status, antennas);
        this.loading = false;
      },
      error: (err) => {
        this.error = `Failed to load status: ${err.message}`;
        this.snackBar.open(apiErrorToast('Failed to load status', err), 'Close', {
          duration: 10000, panelClass: ['error-snackbar']
        });
        this.loading = false;
      }
    });
  }

  /** Silent refresh (no loading spinner). */
  private refreshStatus(): void {
    this.overview().subscribe({
      next: ({ status, antennas }) => {
        this.reservationPolicy = antennas.reservation_policy ?? this.reservationPolicy;
        this.allowUnlimitedReservation = this.reservationPolicy.allow_unlimited;
        this.buildSlots(antennas.antennas);
        this.showDegradedReasons(status, antennas);
      }
    });
  }

  /** GET /status (service health) and GET /antennas (the antennas and the policy) together. */
  private overview() {
    return forkJoin({ status: this.apiService.getStatus(), antennas: this.apiService.getAntennas() });
  }

  private tickUptime(): void {
    this.uptimeText = this.uptimeBase === null
      ? null : formatDuration(this.uptimeBase.seconds + (Date.now() - this.uptimeBase.at) / 1000);
  }

  private showDegradedReasons(status: StatusResponse, list: AntennaListResponse): void {
    this.uptimeBase = status.uptime_seconds == null ? null : { seconds: status.uptime_seconds, at: Date.now() };
    this.tickUptime();
    if (this.uptimeTimer === null) this.uptimeTimer = setInterval(() => this.tickUptime(), 1000);
    this.startedAtText = status.started_at ? new Date(status.started_at).toLocaleString() : '';
    const names = new Map(list.antennas.map(a => [a.interface, a.display_name]));
    this.degradedReasons = (status.service?.degraded_reasons ?? []).map(r =>
      r.interface ? `${names.get(r.interface) ?? r.interface}: ${r.message}` : r.message);
    this.restartRequired = status.service?.restart_required ?? null;
  }

  private buildSlots(antennas: InterfaceInfo[]): void {
    this.slots = antennas.map(n => {
      const myRes = this.myReservations.get(n.interface) ?? null;
      return {
        display_name: n.display_name,
        interface: n.interface,
        occupiedByOther: !myRes && n.reservation !== null,
        otherReservationSeconds: myRes ? null : n.reservation?.expires_in ?? null,
        otherReservationIp: myRes ? null : n.reservation?.api_client_ip ?? null,
        otherReservationId: myRes ? null : n.reservation?.reservation_id ?? null,
        reservedSeconds: n.reserved_seconds ?? 0,
        reservedAt: Date.now(),
        reservedRunning: n.reservation !== null,
        state: n.state,
        recoveryState: n.state === 'recovering' || n.state === 'unavailable' ? n.state : undefined,
        runtimeState: RUNTIME_STATES.has(n.state) ? n.state as RuntimeState : null,
        myReservation: myRes,
      };
    });
  }

  public trackSlot(_index: number, slot: InterfaceSlot): string {
    return slot.interface;
  }

  public openReservationDialog(): void {
    this.cancelRecoveryRetry();
    this.capacityError = null;
    this.clearCapacityTimer();
    const dialogRef = this.dialog.open(ReservationDialogComponent, {
      width: '520px',
      maxWidth: '95vw',
      data: {
        allowUnlimited: this.allowUnlimitedReservation,
        minSeconds: this.reservationPolicy.min_seconds,
        maxSeconds: this.reservationPolicy.max_seconds,
        antennas: this.antennaChoices()
      }
    });

    dialogRef.afterClosed().subscribe((result: ReservationRequest | undefined) => {
      if (result) {
        // One key for each choice in the dialog: the retry after a recovery
        // sends the same request, thus the same key, and never a second reservation.
        this.createReservation(result, newIdempotencyKey());
      }
    });
  }

  /** The antennas for the reservation dialog, from the last GET /antennas (the server still decides). */
  private antennaChoices(): AntennaChoice[] {
    return this.slots.map(slot => {
      const note = slot.recoveryState ? 'quarantined'
        : (slot.myReservation || slot.occupiedByOther) ? 'reserved' : '';
      return { interface: slot.interface, display_name: slot.display_name, available: note === '', note };
    });
  }

  private createReservation(req: ReservationRequest, key: string): void {
    if (this.reservationPending) return;
    this.cancelRecoveryRetry();
    this.reservationPending = true;
    this.capacityError = null;
    this.clearCapacityTimer();
    this.apiService.createReservation(req, key).subscribe({
      next: (res: ReservationResponse) => {
        this.myReservations.set(res.interface, res);
        this.persistReservations();
        this.refreshStatus();
        this.reservationPending = false;
        this.snackBar.open('Device reserved successfully', 'Close', { duration: 3000 });
      },
      error: (err: ApiError) => {
        this.reservationPending = false;
        const raw = err.originalError;
        const detail = raw?.error?.detail;
        const recoveryDelay = raw && retryAfterSeconds(raw, 503, RecoveryCode.DeviceRecovering);
        if (raw?.status === 409 && detail?.code === RecoveryCode.NoDeviceAvailable &&
            (typeof detail.next_available_in === 'number' || detail.next_available_in === null)) {
          this.capacityError = detail as NoDeviceAvailableError;
          this.capacityInterface = req.interface ?? null;
          if (typeof detail.next_available_in === 'number') {
            this.startCapacityTimer(detail.next_available_in);
          }
        } else if (recoveryDelay) {
          this.waitForRecovery(req, key, recoveryDelay);
          this.refreshStatus();
        } else {
          const unavailable = raw?.status === 503 && detail?.code === RecoveryCode.DeviceUnavailable;
          if (unavailable) this.refreshStatus();
          const message = unavailable
            ? (req.interface
              ? `Antenna ${req.interface} is quarantined: reserve without choosing an antenna, or choose another one.`
              : 'No devices can be reserved: the antennas are unavailable and no recovery is running.')
            : 'Reservation failed';
          this.snackBar.open(apiErrorToast(message, err), 'Close', {
            duration: 10000,
            panelClass: ['error-snackbar']
          });
        }
      }
    });
  }

  public onReservationReleased(interfaceName: string, reservationId: string): void {
    if (this.myReservations.get(interfaceName)?.reservation_id !== reservationId) return;
    this.myReservations.delete(interfaceName);
    this.persistReservations();
    this.slots = this.slots.map(slot => slot.interface === interfaceName
      ? { ...slot, myReservation: null, occupiedByOther: true, otherReservationId: null, reservedRunning: false } : slot);
    this.capacityError = null;
    this.clearCapacityTimer();
    this.refreshStatus();
  }

  private waitForRecovery(req: ReservationRequest, key: string, seconds: number): void {
    this.recoveryRequest = req;
    this.recoveryKey = key;
    this.recoveryCountdown = seconds;
    const deadline = performance.now() + seconds * 1000;
    this.recoveryTimer = setInterval(() => {
      this.recoveryCountdown = Math.max(0, Math.ceil((deadline - performance.now()) / 1000));
      if (this.recoveryCountdown === 0 && this.recoveryTimer !== null) {
        clearInterval(this.recoveryTimer);
        this.recoveryTimer = null;
      }
    }, 250);
  }

  public retryReservation(): void {
    if (this.recoveryRequest && this.recoveryKey && this.recoveryCountdown === 0) {
      this.createReservation(this.recoveryRequest, this.recoveryKey);
    }
  }

  public cancelRecoveryRetry(): void {
    if (this.recoveryTimer !== null) {
      clearInterval(this.recoveryTimer);
      this.recoveryTimer = null;
    }
    this.recoveryRequest = null;
    this.recoveryKey = null;
    this.recoveryCountdown = 0;
  }

  private startCapacityTimer(seconds: number): void {
    this.clearCapacityTimer();
    this.capacityCountdown = Math.max(0, Math.round(seconds));
    this.capacityTimer = setInterval(() => {
      this.capacityCountdown--;
      if (this.capacityCountdown <= 0) {
        this.clearCapacityTimer();
        this.capacityError = null;
      }
    }, 1000);
  }

  private clearCapacityTimer(): void {
    if (this.capacityTimer !== null) {
      clearInterval(this.capacityTimer);
      this.capacityTimer = null;
    }
  }

  public releaseAll(): void {
    const dialogRef = this.dialog.open(ConfirmReleaseAllDialogComponent, {
      width: '450px'
    });

    dialogRef.afterClosed().subscribe((password: string | null | undefined) => {
      if (!password || this.releaseAllPending || this.reservationPending) return;
      this.releaseAllPending = true;
      this.apiService.deleteAllReservations(password).subscribe({
        next: () => {
          this.myReservations.clear();
          this.persistReservations();
          this.slots = this.slots.map(slot => ({ ...slot, myReservation: null }));
          this.capacityError = null;
          this.clearCapacityTimer();
          this.refreshStatus();
          this.releaseAllPending = false;
          this.snackBar.open('All reservations released', 'Close', { duration: 3000 });
        },
        error: (err) => {
          this.releaseAllPending = false;
          this.snackBar.open(apiErrorToast('Failed to release all', err), 'Close', {
            duration: 10000,
            panelClass: ['error-snackbar']
          });
        }
      });
    });
  }

  /** Open the token dialog. When required=true the dialog cannot be dismissed. */
  public promptForToken(required: boolean): void {
    const dialogRef = this.dialog.open(TokenDialogComponent, {
      width: '450px',
      disableClose: required,
      data: { required }
    });

    dialogRef.afterClosed().subscribe((token: string | null) => {
      if (token) {
        this.authService.setToken(token);
        this.snackBar.open('Token saved', 'Close', { duration: 2000 });
        // If this was the initial prompt, start the app
        if (required) {
          this.restoreReservations();
        }
      }
    });
  }

  public openTokenDialog(): void {
    this.promptForToken(false);
  }
}
