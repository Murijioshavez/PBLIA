<?php

namespace App\Http\Controllers;

use App\Models\Station;
use App\Services\Inspections\StationBoard;
use Illuminate\Http\Request;
use Inertia\Inertia;
use Inertia\Response;

/**
 * Real-time view of one station (selector) — the page polls every 2 s.
 */
class LiveController extends Controller
{
    public function __invoke(Request $request, StationBoard $board): Response
    {
        $teamSlug = $this->teamSlug($request);
        $stations = $board->stations();

        /** @var Station $station */
        $station = $stations->firstWhere('code', $request->query('station'))
            ?? $stations->firstWhere('implemented', true)
            ?? $stations->first();

        return Inertia::render('inspections/live', [
            'stations' => $stations->map(fn (Station $s) => $board->stationInfo($s))->values()->all(),
            'selected' => $station->code,
            'summary' => fn () => $board->summary($station, $teamSlug),
            'recent' => fn () => $board->recent($station, $teamSlug),
        ]);
    }
}
