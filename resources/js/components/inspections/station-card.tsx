import { Link } from '@inertiajs/react';
import { InspectionImage } from '@/components/inspections/inspection-image';
import { VerdictBadge } from '@/components/inspections/verdict-badge';
import { Badge } from '@/components/ui/badge';
import {
    Card,
    CardContent,
    CardDescription,
    CardHeader,
    CardTitle,
} from '@/components/ui/card';
import { formatPercent, teamPath, timeAgo } from '@/lib/inspections';
import type { StationDaySummary } from '@/types/inspections';

export function StationCard({
    summary,
    teamSlug,
}: {
    summary: StationDaySummary;
    teamSlug?: string;
}) {
    const { station, today, latest } = summary;

    return (
        <Card className="gap-4">
            <CardHeader>
                <div className="flex items-center justify-between gap-2">
                    <CardTitle>
                        {station.code} · {station.name}
                    </CardTitle>
                    {station.implemented && (
                        <Badge variant="secondary">Implementada</Badge>
                    )}
                </div>
                <CardDescription>
                    {latest
                        ? `Última pieza ${timeAgo(latest.capturedAt)}`
                        : 'Sin inspecciones'}
                </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
                {latest ? (
                    <Link
                        href={teamPath(teamSlug, `inspections/${latest.id}`)}
                        className="block space-y-2"
                    >
                        <InspectionImage inspection={latest} />
                        <div className="flex items-center justify-between text-sm">
                            <VerdictBadge verdict={latest.verdict} />
                            <span className="truncate pl-2 text-muted-foreground">
                                {latest.defectType?.name ?? 'Sin defecto'} ·{' '}
                                {formatPercent(latest.confidence)}
                            </span>
                        </div>
                    </Link>
                ) : (
                    <div className="aspect-[3/1] rounded-lg bg-muted" />
                )}
                <dl className="grid grid-cols-3 gap-2 text-center">
                    <div className="rounded-md bg-muted/60 p-2">
                        <dt className="text-xs text-muted-foreground">Hoy</dt>
                        <dd className="text-lg font-semibold tabular-nums">
                            {today.total}
                        </dd>
                    </div>
                    <div className="rounded-md bg-muted/60 p-2">
                        <dt className="text-xs text-muted-foreground">
                            Defectos
                        </dt>
                        <dd className="text-lg font-semibold tabular-nums">
                            {today.defects}
                        </dd>
                    </div>
                    <div className="rounded-md bg-muted/60 p-2">
                        <dt className="text-xs text-muted-foreground">Tasa</dt>
                        <dd className="text-lg font-semibold tabular-nums">
                            {formatPercent(today.defectRate, 1)}
                        </dd>
                    </div>
                </dl>
                <p className="text-xs text-muted-foreground">
                    Defecto más frecuente hoy:{' '}
                    <span className="font-medium text-foreground">
                        {today.topDefect ?? '—'}
                    </span>
                </p>
                <Link
                    href={teamPath(teamSlug, `live?station=${station.code}`)}
                    className="text-sm font-medium underline underline-offset-4"
                >
                    Abrir vista en vivo →
                </Link>
            </CardContent>
        </Card>
    );
}
