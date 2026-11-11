<?php

namespace App\Services\Inspections;

use App\Enums\InspectionSource;
use App\Enums\Verdict;
use App\Models\DefectType;
use App\Models\Inspection;
use App\Models\Station;
use Carbon\CarbonInterface;
use Random\Randomizer;

/**
 * Generates fake inspections (synthetic image + coherent result) so the UI
 * can be demonstrated end to end before real photos exist.
 */
class InspectionSimulator
{
    public function __construct(
        private readonly InspectionRecorder $recorder,
        private readonly SyntheticMachete $drawer,
    ) {}

    public function generate(Station $station, ?CarbonInterface $capturedAt = null, float $defectRate = 0.25): Inspection
    {
        $random = new Randomizer;
        $capturedAt ??= now();

        /** @var list<DefectType> $candidates */
        $candidates = $station->defectTypes
            ->filter(fn (DefectType $type) => $type->viability->detectableByCamera())
            ->values()
            ->all();

        $defect = ($candidates !== [] && $random->nextFloat() < $defectRate)
            ? $candidates[$random->getInt(0, count($candidates) - 1)]
            : null;

        $meta = $defect !== null
            ? MockInference::metaFor($defect, $random)
            : ['anomaly_score' => round($random->nextFloat() * 0.3, 3)];

        $result = [
            'verdict' => $defect !== null ? Verdict::Defect : Verdict::Ok,
            'defect_type_id' => $defect?->id,
            'confidence' => $defect !== null
                ? round(0.62 + $random->nextFloat() * 0.36, 4)
                : round(0.85 + $random->nextFloat() * 0.145, 4),
            'model_name' => MockInference::MODEL_NAME,
            'model_version' => MockInference::MODEL_VERSION,
            'latency_ms' => $random->getInt(18, 45),
            'meta' => $meta,
        ];

        $svg = $this->drawer->svg($station, $defect, $meta, 'SIMULADO · '.$capturedAt->format('Y-m-d H:i:s'));

        return $this->recorder->record(
            $station,
            $result,
            $svg,
            'svg',
            'image/svg+xml',
            InspectionSource::Simulator,
            $capturedAt,
            'sim-'.strtolower($station->code),
        );
    }
}
