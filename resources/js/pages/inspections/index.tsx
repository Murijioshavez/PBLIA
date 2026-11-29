import { Head, Link, router, usePage } from '@inertiajs/react';
import { FilterX } from 'lucide-react';
import { useMemo } from 'react';
import { VerdictBadge } from '@/components/inspections/verdict-badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import {
    defectLabel,
    formatDateTime,
    formatPercent,
    teamPath,
} from '@/lib/inspections';
import type {
    DefectTypeSummary,
    InspectionCard,
    Paginated,
    StationSummary,
} from '@/types/inspections';

type Filters = {
    station: string;
    defect: string;
    verdict: string;
    from: string;
    to: string;
};

type Props = {
    filters: Filters;
    stations: StationSummary[];
    defectTypes: DefectTypeSummary[];
    inspections: Paginated<InspectionCard>;
};

const fieldClass =
    'h-9 w-full rounded-md border border-input bg-transparent px-3 text-sm shadow-xs focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:outline-none dark:bg-input/30';

export default function History({
    filters,
    stations,
    defectTypes,
    inspections,
}: Props) {
    const teamSlug = usePage().props.currentTeam?.slug;
    const url = teamPath(teamSlug, 'inspections');

    // Only offer defects that exist in the selected station. A shared defect
    // (e.g. Desface de cacha) shows the stations it belongs to.
    const defectOptions = useMemo(
        () =>
            defectTypes.filter(
                (d) =>
                    !filters.station || d.stations?.includes(filters.station),
            ),
        [defectTypes, filters.station],
    );

    const apply = (changes: Partial<Filters>) => {
        const next = { ...filters, ...changes };

        // Changing station clears a defect that does not exist there.
        if (changes.station && next.defect) {
            const defect = defectTypes.find((d) => d.code === next.defect);

            if (!defect?.stations?.includes(changes.station)) {
                next.defect = '';
            }
        }

        const query = Object.fromEntries(
            Object.entries(next).filter(([, v]) => v !== ''),
        );

        router.get(url, query, {
            preserveState: true,
            preserveScroll: true,
            replace: true,
        });
    };

    return (
        <>
            <Head title="Historial" />
            <div className="flex flex-1 flex-col gap-4 p-4">
                <h1 className="text-xl font-semibold">
                    Historial de inspecciones
                </h1>

                <Card>
                    <CardHeader>
                        <CardTitle className="text-base">Filtros</CardTitle>
                    </CardHeader>
                    <CardContent className="grid gap-3 sm:grid-cols-2 lg:grid-cols-6">
                        <label className="space-y-1 text-sm">
                            <span className="text-muted-foreground">
                                Estación
                            </span>
                            <select
                                className={fieldClass}
                                value={filters.station}
                                onChange={(e) =>
                                    apply({ station: e.target.value })
                                }
                            >
                                <option value="">Todas</option>
                                {stations.map((s) => (
                                    <option key={s.code} value={s.code}>
                                        {s.code} · {s.name}
                                    </option>
                                ))}
                            </select>
                        </label>
                        <label className="space-y-1 text-sm lg:col-span-2">
                            <span className="text-muted-foreground">
                                Defecto
                            </span>
                            <select
                                className={fieldClass}
                                value={filters.defect}
                                onChange={(e) =>
                                    apply({ defect: e.target.value })
                                }
                            >
                                <option value="">Todos</option>
                                {defectOptions.map((d) => (
                                    <option key={d.code} value={d.code}>
                                        {d.name}
                                        {d.stations && d.stations.length > 1
                                            ? ` (${d.stations.join(', ')})`
                                            : ''}
                                    </option>
                                ))}
                            </select>
                        </label>
                        <label className="space-y-1 text-sm">
                            <span className="text-muted-foreground">
                                Veredicto
                            </span>
                            <select
                                className={fieldClass}
                                value={filters.verdict}
                                onChange={(e) =>
                                    apply({ verdict: e.target.value })
                                }
                            >
                                <option value="">Todos</option>
                                <option value="ok">OK</option>
                                <option value="defect">Defecto</option>
                            </select>
                        </label>
                        <label className="space-y-1 text-sm">
                            <span className="text-muted-foreground">Desde</span>
                            <input
                                type="date"
                                className={fieldClass}
                                value={filters.from}
                                onChange={(e) =>
                                    apply({ from: e.target.value })
                                }
                            />
                        </label>
                        <label className="space-y-1 text-sm">
                            <span className="text-muted-foreground">Hasta</span>
                            <input
                                type="date"
                                className={fieldClass}
                                value={filters.to}
                                onChange={(e) => apply({ to: e.target.value })}
                            />
                        </label>
                        <div className="flex items-end lg:col-span-6">
                            <Button
                                variant="outline"
                                size="sm"
                                onClick={() => router.get(url)}
                            >
                                <FilterX className="size-4" /> Limpiar filtros
                            </Button>
                            <span className="ml-auto text-sm text-muted-foreground">
                                {inspections.total} resultado(s)
                            </span>
                        </div>
                    </CardContent>
                </Card>

                <Card className="py-0">
                    <div className="overflow-x-auto">
                        <table className="w-full text-sm">
                            <thead className="border-b bg-muted/50 text-left text-muted-foreground">
                                <tr>
                                    <th className="px-4 py-2 font-medium">
                                        Imagen
                                    </th>
                                    <th className="px-4 py-2 font-medium">
                                        Fecha
                                    </th>
                                    <th className="px-4 py-2 font-medium">
                                        Estación
                                    </th>
                                    <th className="px-4 py-2 font-medium">
                                        Veredicto
                                    </th>
                                    <th className="px-4 py-2 font-medium">
                                        Defecto
                                    </th>
                                    <th className="px-4 py-2 text-right font-medium">
                                        Confianza
                                    </th>
                                </tr>
                            </thead>
                            <tbody className="divide-y">
                                {inspections.data.map((item) => (
                                    <tr
                                        key={item.id}
                                        className="hover:bg-muted/40"
                                    >
                                        <td className="px-4 py-2">
                                            <Link
                                                href={teamPath(
                                                    teamSlug,
                                                    `inspections/${item.id}`,
                                                )}
                                            >
                                                {item.imageUrl ? (
                                                    <img
                                                        src={item.imageUrl}
                                                        alt=""
                                                        loading="lazy"
                                                        className="aspect-[3/1] w-30 max-w-none min-w-30 rounded bg-black object-contain"
                                                    />
                                                ) : (
                                                    <span className="text-xs text-muted-foreground">
                                                        depurada
                                                    </span>
                                                )}
                                            </Link>
                                        </td>
                                        <td className="px-4 py-2 whitespace-nowrap tabular-nums">
                                            {formatDateTime(item.capturedAt)}
                                        </td>
                                        <td className="px-4 py-2 whitespace-nowrap">
                                            {item.station.code} ·{' '}
                                            {item.station.name}
                                        </td>
                                        <td className="px-4 py-2">
                                            <VerdictBadge
                                                verdict={item.verdict}
                                            />
                                        </td>
                                        <td className="px-4 py-2">
                                            {defectLabel(item)}
                                        </td>
                                        <td className="px-4 py-2 text-right tabular-nums">
                                            {formatPercent(item.confidence, 1)}
                                        </td>
                                    </tr>
                                ))}
                                {inspections.data.length === 0 && (
                                    <tr>
                                        <td
                                            colSpan={6}
                                            className="px-4 py-10 text-center text-muted-foreground"
                                        >
                                            No hay inspecciones con estos
                                            filtros.
                                        </td>
                                    </tr>
                                )}
                            </tbody>
                        </table>
                    </div>
                </Card>

                <div className="flex items-center justify-between text-sm">
                    <span className="text-muted-foreground">
                        Página {inspections.current_page} de{' '}
                        {inspections.last_page}
                    </span>
                    <div className="flex gap-2">
                        <Button
                            variant="outline"
                            size="sm"
                            disabled={!inspections.prev_page_url}
                            asChild={!!inspections.prev_page_url}
                        >
                            {inspections.prev_page_url ? (
                                <Link
                                    href={inspections.prev_page_url}
                                    preserveScroll
                                >
                                    Anterior
                                </Link>
                            ) : (
                                <span>Anterior</span>
                            )}
                        </Button>
                        <Button
                            variant="outline"
                            size="sm"
                            disabled={!inspections.next_page_url}
                            asChild={!!inspections.next_page_url}
                        >
                            {inspections.next_page_url ? (
                                <Link
                                    href={inspections.next_page_url}
                                    preserveScroll
                                >
                                    Siguiente
                                </Link>
                            ) : (
                                <span>Siguiente</span>
                            )}
                        </Button>
                    </div>
                </div>
            </div>
        </>
    );
}

History.layout = (props: { currentTeam?: { slug: string } | null }) => ({
    breadcrumbs: [
        {
            title: 'Historial',
            href: teamPath(props.currentTeam?.slug, 'inspections'),
        },
    ],
});
