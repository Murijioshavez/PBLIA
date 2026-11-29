import { Head, Link, useForm, usePage, usePoll } from '@inertiajs/react';
import { Radio, Upload } from 'lucide-react';
import type { FormEvent } from 'react';
import { InspectionImage } from '@/components/inspections/inspection-image';
import { VerdictBadge } from '@/components/inspections/verdict-badge';
import { Button } from '@/components/ui/button';
import {
    Card,
    CardContent,
    CardDescription,
    CardHeader,
    CardTitle,
} from '@/components/ui/card';
import {
    defectLabel,
    formatDateTime,
    formatPercent,
    teamPath,
    timeAgo,
    viabilityStyles,
} from '@/lib/inspections';
import { cn } from '@/lib/utils';
import type {
    InspectionCard,
    StationDaySummary,
    StationInfo,
} from '@/types/inspections';

type Props = {
    stations: StationInfo[];
    selected: string;
    summary: StationDaySummary;
    recent: InspectionCard[];
};

const POLL_MS = 2000;

export default function Live({ stations, selected, summary, recent }: Props) {
    const teamSlug = usePage().props.currentTeam?.slug;
    const station = stations.find((s) => s.code === selected) ?? stations[0];
    const latest = summary.latest;

    // "Real time": re-fetch only the live props every 2 s. Polling is enough
    // for a cycle time of several seconds per machete and needs no extra
    // infrastructure (WebSocket server) in the plant.
    usePoll(POLL_MS, { only: ['summary', 'recent'] });

    const form = useForm<{ station: string; image: File | null }>({
        station: selected,
        image: null,
    });

    const submit = (event: FormEvent) => {
        event.preventDefault();
        form.transform((data) => ({ ...data, station: selected }));
        form.post(teamPath(teamSlug, 'inspections'), {
            forceFormData: true,
            preserveScroll: true,
            onSuccess: () => form.reset('image'),
        });
    };

    return (
        <>
            <Head title={`En vivo · ${station.code}`} />
            <div className="flex flex-1 flex-col gap-4 p-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                        <h1 className="flex items-center gap-2 text-xl font-semibold">
                            <Radio className="size-5 animate-pulse text-red-500" />
                            Inspección en vivo
                        </h1>
                        <p className="text-sm text-muted-foreground">
                            Se actualiza cada {POLL_MS / 1000} s
                        </p>
                    </div>
                    <nav
                        aria-label="Estación"
                        className="inline-flex rounded-lg border p-1"
                    >
                        {stations.map((s) => (
                            <Link
                                key={s.code}
                                href={teamPath(
                                    teamSlug,
                                    `live?station=${s.code}`,
                                )}
                                preserveScroll
                                className={cn(
                                    'rounded-md px-3 py-1.5 text-sm font-medium',
                                    s.code === selected
                                        ? 'bg-primary text-primary-foreground'
                                        : 'text-muted-foreground hover:bg-muted',
                                )}
                            >
                                {s.code} · {s.name}
                            </Link>
                        ))}
                    </nav>
                </div>

                <div className="grid gap-4 lg:grid-cols-3">
                    <Card className="lg:col-span-2">
                        <CardHeader>
                            <CardTitle>Imagen entrante</CardTitle>
                            <CardDescription>
                                {latest
                                    ? `${formatDateTime(latest.capturedAt)} · ${timeAgo(latest.capturedAt)}`
                                    : 'Esperando la primera pieza…'}
                            </CardDescription>
                        </CardHeader>
                        <CardContent>
                            {latest ? (
                                <InspectionImage inspection={latest} />
                            ) : (
                                <div className="aspect-[3/1] rounded-lg bg-muted" />
                            )}
                        </CardContent>
                    </Card>

                    <Card>
                        <CardHeader>
                            <CardTitle>Veredicto</CardTitle>
                            <CardDescription>
                                Estación {station.code} · {station.name}
                            </CardDescription>
                        </CardHeader>
                        <CardContent className="space-y-4">
                            {latest ? (
                                <>
                                    <VerdictBadge
                                        verdict={latest.verdict}
                                        size="lg"
                                    />
                                    <dl className="grid grid-cols-2 gap-x-3 gap-y-2 text-sm">
                                        <dt className="text-muted-foreground">
                                            Tipo de defecto
                                        </dt>
                                        <dd className="font-medium">
                                            {defectLabel(latest)}
                                        </dd>
                                        <dt className="text-muted-foreground">
                                            Confianza
                                        </dt>
                                        <dd className="font-medium tabular-nums">
                                            {formatPercent(
                                                latest.confidence,
                                                1,
                                            )}
                                        </dd>
                                        {latest.meta?.measured_mm !==
                                            undefined && (
                                            <>
                                                <dt className="text-muted-foreground">
                                                    Medición
                                                </dt>
                                                <dd className="font-medium tabular-nums">
                                                    {latest.meta.measured_mm} mm
                                                    (tol.{' '}
                                                    {latest.meta.tolerance_mm}{' '}
                                                    mm)
                                                </dd>
                                            </>
                                        )}
                                        <dt className="text-muted-foreground">
                                            Modelo
                                        </dt>
                                        <dd>{latest.modelName ?? '—'}</dd>
                                        <dt className="text-muted-foreground">
                                            Latencia
                                        </dt>
                                        <dd className="tabular-nums">
                                            {latest.latencyMs ?? '—'} ms
                                        </dd>
                                        <dt className="text-muted-foreground">
                                            Origen
                                        </dt>
                                        <dd>{latest.source}</dd>
                                    </dl>
                                    <Link
                                        href={teamPath(
                                            teamSlug,
                                            `inspections/${latest.id}`,
                                        )}
                                        className="text-sm underline underline-offset-4"
                                    >
                                        Ver detalle
                                    </Link>
                                </>
                            ) : (
                                <p className="text-sm text-muted-foreground">
                                    Sin datos todavía.
                                </p>
                            )}

                            <dl className="grid grid-cols-3 gap-2 border-t pt-4 text-center">
                                <div>
                                    <dt className="text-xs text-muted-foreground">
                                        Hoy
                                    </dt>
                                    <dd className="text-lg font-semibold tabular-nums">
                                        {summary.today.total}
                                    </dd>
                                </div>
                                <div>
                                    <dt className="text-xs text-muted-foreground">
                                        Defectos
                                    </dt>
                                    <dd className="text-lg font-semibold tabular-nums">
                                        {summary.today.defects}
                                    </dd>
                                </div>
                                <div>
                                    <dt className="text-xs text-muted-foreground">
                                        Tasa
                                    </dt>
                                    <dd className="text-lg font-semibold tabular-nums">
                                        {formatPercent(
                                            summary.today.defectRate,
                                            1,
                                        )}
                                    </dd>
                                </div>
                            </dl>
                        </CardContent>
                    </Card>
                </div>

                <Card>
                    <CardHeader>
                        <CardTitle>Últimas piezas</CardTitle>
                    </CardHeader>
                    <CardContent>
                        <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
                            {recent.map((item) => (
                                <li key={item.id}>
                                    <Link
                                        href={teamPath(
                                            teamSlug,
                                            `inspections/${item.id}`,
                                        )}
                                        className="block space-y-1"
                                    >
                                        <InspectionImage
                                            inspection={item}
                                            showBox={false}
                                        />
                                        <div className="flex items-center justify-between gap-1">
                                            <VerdictBadge
                                                verdict={item.verdict}
                                            />
                                            <span className="text-xs text-muted-foreground tabular-nums">
                                                {formatPercent(item.confidence)}
                                            </span>
                                        </div>
                                        <p className="truncate text-xs text-muted-foreground">
                                            {item.verdict === 'ok'
                                                ? 'OK'
                                                : defectLabel(item)}{' '}
                                            · {timeAgo(item.capturedAt)}
                                        </p>
                                    </Link>
                                </li>
                            ))}
                        </ul>
                    </CardContent>
                </Card>

                <div className="grid gap-4 lg:grid-cols-3">
                    <Card className="lg:col-span-2">
                        <CardHeader>
                            <CardTitle>Defectos de {station.name}</CardTitle>
                            <CardDescription>
                                Qué detecta la cámara y qué se queda con
                                instrumento
                            </CardDescription>
                        </CardHeader>
                        <CardContent>
                            <ul className="divide-y text-sm">
                                {station.defectTypes.map((type) => (
                                    <li
                                        key={type.code}
                                        className="flex flex-wrap items-center justify-between gap-2 py-2"
                                    >
                                        <span className="font-medium">
                                            {type.name}
                                        </span>
                                        <span className="flex flex-wrap items-center gap-2">
                                            <span className="text-xs text-muted-foreground">
                                                {type.capture}
                                            </span>
                                            <span
                                                className={cn(
                                                    'rounded px-2 py-0.5 text-xs font-medium',
                                                    viabilityStyles[
                                                        type.viability
                                                    ],
                                                )}
                                            >
                                                {type.viabilityLabel}
                                            </span>
                                        </span>
                                    </li>
                                ))}
                            </ul>
                        </CardContent>
                    </Card>

                    <Card>
                        <CardHeader>
                            <CardTitle>Inspección manual</CardTitle>
                            <CardDescription>
                                Sube una foto (JPG/PNG/WebP) y el modelo la
                                clasifica
                            </CardDescription>
                        </CardHeader>
                        <CardContent>
                            <form onSubmit={submit} className="space-y-3">
                                <input
                                    type="file"
                                    accept="image/jpeg,image/png,image/webp"
                                    aria-label="Imagen de la pieza"
                                    onChange={(e) =>
                                        form.setData(
                                            'image',
                                            e.target.files?.[0] ?? null,
                                        )
                                    }
                                    className="block w-full text-sm file:mr-3 file:rounded-md file:border-0 file:bg-muted file:px-3 file:py-1.5 file:text-sm"
                                />
                                {form.errors.image && (
                                    <p className="text-sm text-red-600">
                                        {form.errors.image}
                                    </p>
                                )}
                                <Button
                                    type="submit"
                                    disabled={
                                        !form.data.image || form.processing
                                    }
                                    className="w-full"
                                >
                                    <Upload className="size-4" />
                                    Inspeccionar en {station.code}
                                </Button>
                            </form>
                        </CardContent>
                    </Card>
                </div>
            </div>
        </>
    );
}

Live.layout = (props: { currentTeam?: { slug: string } | null }) => ({
    breadcrumbs: [
        {
            title: 'En vivo',
            href: teamPath(props.currentTeam?.slug, 'live'),
        },
    ],
});
