import { CircleAlert, CircleCheck } from 'lucide-react';
import { cn } from '@/lib/utils';
import type { Verdict } from '@/types/inspections';

export function VerdictBadge({
    verdict,
    size = 'sm',
}: {
    verdict: Verdict;
    size?: 'sm' | 'lg';
}) {
    const ok = verdict === 'ok';
    const Icon = ok ? CircleCheck : CircleAlert;

    return (
        <span
            className={cn(
                'inline-flex items-center gap-1.5 rounded-md font-semibold',
                ok ? 'bg-emerald-600 text-white' : 'bg-red-600 text-white',
                size === 'lg' ? 'px-4 py-2 text-2xl' : 'px-2 py-0.5 text-xs',
            )}
        >
            <Icon className={size === 'lg' ? 'size-6' : 'size-3.5'} />
            {ok ? 'OK' : 'DEFECTO'}
        </span>
    );
}
