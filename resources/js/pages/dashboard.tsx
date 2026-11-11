import { Head, usePage, usePoll } from '@inertiajs/react';
import { useState } from 'react';
import { StationCard } from '@/components/inspections/station-card';
import PendingInvitationsModal from '@/components/pending-invitations-modal';
import { dashboard } from '@/routes';
import type { DashboardInvitation, StationDaySummary } from '@/types';

type Props = {
    pendingInvitations?: DashboardInvitation[];
    board?: StationDaySummary[];
};

/**
 * General board: the three stations side by side with today's KPIs and
 * the last inspected piece. Refreshes every 5 s.
 */
export default function Dashboard({
    pendingInvitations = [],
    board = [],
}: Props) {
    const teamSlug = usePage().props.currentTeam?.slug;
    const [showInvitations, setShowInvitations] = useState(
        pendingInvitations.length > 0,
    );

    usePoll(5000, { only: ['board'] });

    return (
        <>
            <Head title="Tablero general" />
            <PendingInvitationsModal
                invitations={pendingInvitations}
                open={pendingInvitations.length > 0 && showInvitations}
                onOpenChange={setShowInvitations}
            />
            <div className="flex h-full flex-1 flex-col gap-4 p-4">
                <div>
                    <h1 className="text-xl font-semibold">Tablero general</h1>
                    <p className="text-sm text-muted-foreground">
                        Inspección visual de machetes · PC08 Enderezado · PC10
                        Montaje · PC12 Inyectado
                    </p>
                </div>
                <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
                    {board.map((summary) => (
                        <StationCard
                            key={summary.station.code}
                            summary={summary}
                            teamSlug={teamSlug}
                        />
                    ))}
                </div>
                {board.length === 0 && (
                    <p className="text-sm text-muted-foreground">
                        No hay estaciones. Ejecuta{' '}
                        <code>php artisan db:seed</code>.
                    </p>
                )}
            </div>
        </>
    );
}

Dashboard.layout = (props: { currentTeam?: { slug: string } | null }) => ({
    breadcrumbs: [
        {
            title: 'Tablero general',
            href: props.currentTeam ? dashboard(props.currentTeam.slug) : '/',
        },
    ],
});
