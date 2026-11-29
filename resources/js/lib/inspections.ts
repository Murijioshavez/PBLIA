import type { InspectionCard, Viability } from '@/types/inspections';

/** Defect label; the real service (mode b) finds anomalies without a class. */
export function defectLabel(item: InspectionCard): string {
    if (item.defectType) {
        return item.defectType.name;
    }

    return item.verdict === 'defect' ? 'Anomalía (sin clase)' : '—';
}

/** Base path of the team-scoped inspection routes. */
export function teamPath(teamSlug: string | undefined, path: string): string {
    return teamSlug ? `/${teamSlug}/${path}` : '/';
}

export function formatPercent(value: number, digits = 0): string {
    return `${(value * 100).toFixed(digits)}%`;
}

export function formatDateTime(iso: string): string {
    return new Date(iso).toLocaleString('es-SV', {
        dateStyle: 'short',
        timeStyle: 'medium',
    });
}

export function timeAgo(iso: string): string {
    const seconds = Math.max(
        0,
        Math.round((Date.now() - new Date(iso).getTime()) / 1000),
    );

    if (seconds < 60) {
        return `hace ${seconds} s`;
    }

    if (seconds < 3600) {
        return `hace ${Math.round(seconds / 60)} min`;
    }

    return `hace ${Math.round(seconds / 3600)} h`;
}

export const viabilityStyles: Record<Viability, string> = {
    cv_2d: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300',
    cv_special: 'bg-sky-100 text-sky-800 dark:bg-sky-950 dark:text-sky-300',
    instrument: 'bg-zinc-200 text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300',
};
