/**
 * A duration with only the units that are not zero, except the seconds, which are always shown
 * with two digits: "22d 23h 14m 22s", "3d 05s", "4m 00s", "45s", "00s".
 */
export function formatDuration(seconds: number): string {
  const total = Math.max(0, Math.floor(seconds));
  const parts: [number, string][] = [
    [Math.floor(total / 86400), 'd'],
    [Math.floor((total % 86400) / 3600), 'h'],
    [Math.floor((total % 3600) / 60), 'm'],
    [total % 60, 's'],
  ];
  const shown = parts.slice(0, 3).filter(([value]) => value > 0).map(([value, unit]) => `${value}${unit}`);
  shown.push(`${String(total % 60).padStart(2, '0')}s`);
  return shown.join(' ');
}
