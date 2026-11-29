import { Head, Link, usePage } from '@inertiajs/react';
import { ArrowLeft } from 'lucide-react';
import { InspectionImage } from '@/components/inspections/inspection-image';
import { VerdictBadge } from '@/components/inspections/verdict-badge';
import {
    Card,
    CardContent,
    CardDescription,
    CardHeader,
    CardTitle,
} from '@/components/ui/card';
import {
    formatDateTime,
    formatPercent,
    teamPath,
    viabilityStyles,
} from '@/lib/inspections';
import { cn } from '@/lib/utils';
import type { InspectionCard } from '@/types/inspections';

export default function Show({ inspection }: { inspection: InspectionCard }) {
    const teamSlug = usePage().props.currentTeam?.slug;
    const defect = inspection.defectType;

    const rows: [string, string][] = [
        ['Estación', `${inspection.station.code} · ${inspection.station.name}`],
        ['Fecha de captura', formatDateTime(inspection.capturedAt)],
        ['Confianza', formatPercent(inspection.confidence, 2)],
        [
            'Modelo',
            `${inspection.modelName ?? '—'} ${inspection.modelVersion ?? ''}`,
        ],
        ['Latencia', `${inspection.latencyMs ?? '—'} ms`],
        ['Origen', `${inspection.source} (${inspection.deviceId ?? '—'})`],
        ['UUID', inspection.uuid],
    ];

    // Traceability from the real inference service (mode b).
    if (inspection.meta?.data_version) {
        rows.splice(
            4,
            0,
            ['Versión de datos', inspection.meta.data_version],
            [
                'Puntaje / umbral',
                `${inspection.meta.anomaly_score ?? '—'} / ${inspection.meta.threshold ?? '—'}`,
            ],
            ['Cajas (modo b)', String(inspection.meta.detections?.length ?? 0)],
        );
    }

    if (inspection.meta?.measured_mm !== undefined) {
        rows.splice(3, 0, [
            'Medición',
            `${inspection.meta.measured_mm} mm (tolerancia ${inspection.meta.tolerance_mm} mm)`,
        ]);
    }

    return (
        <>
            <Head title={`Inspección #${inspection.id}`} />
            <div className="flex flex-1 flex-col gap-4 p-4">
                <Link
                    href={teamPath(teamSlug, 'inspections')}
                    className="inline-flex w-fit items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
                >
                    <ArrowLeft className="size-4" /> Volver al historial
                </Link>
                <div className="grid gap-4 lg:grid-cols-3">
                    <Card className="lg:col-span-2">
                        <CardContent>
                            <InspectionImage inspection={inspection} />
                        </CardContent>
                    </Card>
                    <Card>
                        <CardHeader>
                            <CardTitle>Inspección #{inspection.id}</CardTitle>
                            <CardDescription>
                                <VerdictBadge
                                    verdict={inspection.verdict}
                                    size="lg"
                                />
                            </CardDescription>
                        </CardHeader>
                        <CardContent className="space-y-4">
                            {defect && (
                                <div className="space-y-1 rounded-md border p-3">
                                    <p className="font-medium">{defect.name}</p>
                                    <p className="text-xs text-muted-foreground">
                                        Tarea: {defect.mlTask ?? '—'}
                                    </p>
                                    <p className="text-xs text-muted-foreground">
                                        Captura: {defect.capture ?? '—'}
                                    </p>
                                    <span
                                        className={cn(
                                            'inline-block rounded px-2 py-0.5 text-xs font-medium',
                                            viabilityStyles[defect.viability],
                                        )}
                                    >
                                        {defect.viabilityLabel}
                                    </span>
                                </div>
                            )}
                            <dl className="space-y-2 text-sm">
                                {rows.map(([label, value]) => (
                                    <div
                                        key={label}
                                        className="flex justify-between gap-3"
                                    >
                                        <dt className="text-muted-foreground">
                                            {label}
                                        </dt>
                                        <dd className="text-right break-all">
                                            {value}
                                        </dd>
                                    </div>
                                ))}
                            </dl>
                        </CardContent>
                    </Card>
                </div>
            </div>
        </>
    );
}

Show.layout = (props: { currentTeam?: { slug: string } | null }) => ({
    breadcrumbs: [
        {
            title: 'Historial',
            href: teamPath(props.currentTeam?.slug, 'inspections'),
        },
        { title: 'Detalle', href: '#' },
    ],
});
