import { Component, Inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormBuilder, FormGroup, Validators, ReactiveFormsModule } from '@angular/forms';
import { MatDialogRef, MatDialogModule, MAT_DIALOG_DATA } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MatSelectModule } from '@angular/material/select';
import { ReservationRequest } from '../../models/network.models';

/** One antenna in the dialog's list: the server still decides, the list only helps. */
export interface AntennaChoice {
  interface: string;
  display_name: string;
  /** False: reserved or quarantined now; shown but not selectable. */
  available: boolean;
  /** Why it is not available, for display ("reserved", "quarantined"). */
  note: string;
}

/**
 * Value of "Any free antenna" in the select. Not null: mat-select shows an empty
 * field for a null value, and the choice must stay visible.
 */
export const ANY_ANTENNA = 'any';

export interface ReservationDialogData {
  allowUnlimited: boolean;
  minSeconds: number;
  maxSeconds: number;
  antennas?: AntennaChoice[];
}

@Component({
  selector: 'app-reservation-dialog',
  standalone: true,
  imports: [
    CommonModule,
    ReactiveFormsModule,
    MatDialogModule,
    MatFormFieldModule,
    MatInputModule,
    MatButtonModule,
    MatIconModule,
    MatCheckboxModule,
    MatSelectModule
  ],
  templateUrl: './reservation-dialog.component.html',
  styleUrl: './reservation-dialog.component.scss'
})
export class ReservationDialogComponent {
  form: FormGroup;
  allowUnlimited: boolean;
  minSeconds: number;
  maxSeconds: number;
  readonly anyAntenna = ANY_ANTENNA;
  antennas: AntennaChoice[];
  /** Quick choices of the duration, only those inside the reservation policy. */
  presets: { label: string; seconds: number }[];

  constructor(
    private formBuilder: FormBuilder,
    private dialogRef: MatDialogRef<ReservationDialogComponent>,
    @Inject(MAT_DIALOG_DATA) data: ReservationDialogData | null
  ) {
    this.allowUnlimited = data?.allowUnlimited ?? false;
    this.minSeconds = data?.minSeconds ?? 60;
    this.maxSeconds = data?.maxSeconds ?? 86400;
    this.antennas = data?.antennas ?? [];
    this.presets = [
      { label: '5 min', seconds: 300 },
      { label: '10 min', seconds: 600 },
      { label: '15 min', seconds: 900 },
      { label: '30 min', seconds: 1800 },
      { label: '1 h', seconds: 3600 },
    ].filter(p => p.seconds >= this.minSeconds && p.seconds <= this.maxSeconds);
    this.form = this.formBuilder.group({
      // ANY_ANTENNA: the first free antenna (the server chooses).
      interface: [ANY_ANTENNA as string],
      unlimited: [false],
      duration_seconds: [3600, [Validators.required, Validators.min(this.minSeconds), Validators.max(this.maxSeconds)]]
    });
  }

  public formatDuration(totalSeconds: number): string {
    const h = Math.floor(totalSeconds / 3600);
    const m = Math.floor((totalSeconds % 3600) / 60);
    const s = totalSeconds % 60;
    const pad = (n: number) => n.toString().padStart(2, '0');
    return `${pad(h)}h ${pad(m)}m ${pad(s)}s`;
  }

  public get currentDurationFormatted(): string {
    const val = this.form.get('duration_seconds')?.value || 0;
    return this.formatDuration(Math.max(0, Math.floor(val)));
  }

  /** The antenna chosen in the form; null: any free antenna. */
  public get selectedAntenna(): AntennaChoice | null {
    return this.antennas.find(a => a.interface === this.chosenInterface) ?? null;
  }

  /** The interface to send, or null for any free antenna. */
  private get chosenInterface(): string | null {
    const value: string | null = this.form.get('interface')?.value ?? null;
    return value === ANY_ANTENNA ? null : value;
  }

  public setDuration(seconds: number): void {
    const ctrl = this.form.get('duration_seconds')!;
    ctrl.setValue(seconds);
    ctrl.markAsTouched();
  }

  public get isUnlimited(): boolean {
    return this.form.get('unlimited')?.value === true;
  }

  public onUnlimitedChange(): void {
    const ctrl = this.form.get('duration_seconds')!;
    if (this.isUnlimited) {
      ctrl.disable();
    } else {
      ctrl.enable();
    }
  }

  public onSubmit(): void {
    const chosen = this.chosenInterface;
    // Sent only when an antenna is chosen: omitted, the server gives the first free one.
    const withInterface = (request: ReservationRequest): ReservationRequest =>
      chosen ? { ...request, interface: chosen } : request;
    if (this.isUnlimited) {
      this.dialogRef.close(withInterface({ duration_seconds: 0 }));
      return;
    }
    if (this.form.valid) {
      this.dialogRef.close(withInterface({ duration_seconds: this.form.value.duration_seconds }));
    }
  }

  public onCancel(): void {
    this.dialogRef.close();
  }
}
