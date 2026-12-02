<?php

namespace App\Console\Commands;

use App\Models\Station;
use App\Services\Inspections\InspectionSimulator;
use Illuminate\Console\Command;

/**
 * Feeds the live view during a demo: php artisan inspections:simulate --station=PC08
 */
class SimulateInspections extends Command
{
    /** @var string */
    protected $signature = 'inspections:simulate {--station=* : Station codes (default: all)} {--count=0 : Number of inspections, 0 = endless} {--interval=3 : Seconds between inspections} {--defect-rate=0.25 : Probability of a defect}';

    /** @var string */
    protected $description = 'Generate simulated inspections (synthetic images) for the demo';

    public function handle(InspectionSimulator $simulator): int
    {
        /** @var list<string> $codes */
        $codes = $this->option('station');

        $stations = Station::query()
            ->with('defectTypes')
            ->when($codes !== [], fn ($q) => $q->whereIn('code', $codes))
            ->orderBy('sort_order')
            ->get();

        if ($stations->isEmpty()) {
            $this->error('No stations found. Run: php artisan db:seed --class=StationCatalogSeeder');

            return self::FAILURE;
        }

        $count = (int) $this->option('count');
        $interval = max(0, (float) $this->option('interval'));
        $rate = (float) $this->option('defect-rate');

        for ($i = 0; $count === 0 || $i < $count; $i++) {
            $station = $stations[$i % $stations->count()];
            $inspection = $simulator->generate($station, now(), $rate);

            $this->line(sprintf(
                '[%s] %s %s %s (%.0f%%)',
                $inspection->captured_at->format('H:i:s'),
                $station->code,
                strtoupper($inspection->verdict->value),
                $inspection->defect_type_id !== null ? $inspection->defectType->name : '',
                $inspection->confidence * 100,
            ));

            if ($interval > 0 && ($count === 0 || $i < $count - 1)) {
                usleep((int) ($interval * 1_000_000));
            }
        }

        return self::SUCCESS;
    }
}
