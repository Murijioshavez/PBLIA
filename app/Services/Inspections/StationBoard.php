<?php

namespace App\Services\Inspections;

use App\Enums\Verdict;
use App\Models\DefectType;
use App\Models\Inspection;
use App\Models\Station;
use Illuminate\Database\Eloquent\Collection;

/**
 * Builds the per-station data used by the general board and the live view.
 */
class StationBoard
{
    /**
     * @return Collection<int, Station>
     */
    public function stations(): Collection
    {
        return Station::query()->with('defectTypes')->orderBy('sort_order')->get();
    }

    /**
     * @return array<string, mixed>
     */
    public function stationInfo(Station $station): array
    {
        return [
            ...$station->toSummary(),
            'description' => $station->description,
            'defectTypes' => $station->defectTypes
                ->sortBy('name')
                ->map(fn (DefectType $type) => $type->toSummary())
                ->values()
                ->all(),
        ];
    }

    /**
     * Today's KPIs and latest inspection for one station.
     *
     * @return array<string, mixed>
     */
    public function summary(Station $station, string $teamSlug): array
    {
        $today = Inspection::query()
            ->where('station_id', $station->id)
            ->where('captured_at', '>=', now()->startOfDay());

        $total = (clone $today)->count();
        $defects = (clone $today)->where('verdict', Verdict::Defect)->count();

        $top = (clone $today)
            ->whereNotNull('defect_type_id')
            ->selectRaw('defect_type_id, count(*) as total')
            ->groupBy('defect_type_id')
            ->orderByDesc('total')
            ->first();

        $latest = Inspection::query()
            ->with(['station', 'defectType'])
            ->where('station_id', $station->id)
            ->latest('captured_at')
            ->first();

        return [
            'station' => $station->toSummary(),
            'today' => [
                'total' => $total,
                'defects' => $defects,
                'defectRate' => $total > 0 ? round($defects / $total, 4) : 0,
                'topDefect' => $top ? DefectType::find($top->defect_type_id)?->name : null,
            ],
            'latest' => $latest?->toCard($teamSlug),
        ];
    }

    /**
     * @return list<array<string, mixed>>
     */
    public function summaries(string $teamSlug): array
    {
        return $this->stations()
            ->map(fn (Station $station) => $this->summary($station, $teamSlug))
            ->values()
            ->all();
    }

    /**
     * @return list<array<string, mixed>>
     */
    public function recent(?Station $station, string $teamSlug, int $limit = 12): array
    {
        return Inspection::query()
            ->with(['station', 'defectType'])
            ->when($station, fn ($q) => $q->where('station_id', $station?->id))
            ->latest('captured_at')
            ->limit($limit)
            ->get()
            ->map(fn (Inspection $inspection) => $inspection->toCard($teamSlug))
            ->values()
            ->all();
    }
}
