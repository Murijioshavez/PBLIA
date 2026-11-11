<?php

namespace Database\Seeders;

use App\Models\Station;
use App\Services\Inspections\InspectionSimulator;
use Illuminate\Database\Seeder;
use Random\Randomizer;

/**
 * Two weeks of simulated history for the three stations, so the history
 * view and the board have something to show in the demo.
 */
class DemoInspectionSeeder extends Seeder
{
    public function run(InspectionSimulator $simulator): void
    {
        $random = new Randomizer;
        $stations = Station::query()->with('defectTypes')->get();

        for ($daysAgo = 13; $daysAgo >= 0; $daysAgo--) {
            foreach ($stations as $station) {
                $count = $random->getInt(6, 14);

                for ($i = 0; $i < $count; $i++) {
                    $capturedAt = now()->subDays($daysAgo)->setTime($random->getInt(7, 16), $random->getInt(0, 59), $random->getInt(0, 59));

                    if ($capturedAt->isFuture()) {
                        $capturedAt = now()->subMinutes($random->getInt(1, 240));
                    }

                    $simulator->generate($station, $capturedAt);
                }
            }
        }
    }
}
