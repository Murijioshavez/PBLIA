<?php

namespace App\Services\Inspections;

use App\Enums\Verdict;
use App\Models\DefectType;
use App\Models\Station;
use Random\Engine\Mt19937;
use Random\Randomizer;

/**
 * Stand-in for the real model while there are no photos to train on.
 *
 * Deterministic: the same image always yields the same result (seeded by a
 * hash of the bytes), so a demo is reproducible. It only ever reports defects
 * that the station can actually detect with a camera; defects classified as
 * "instrument" (e.g. enconchado, espesor) are never produced by the vision
 * system and stay with the operator.
 */
class MockInference
{
    public const MODEL_NAME = 'patchcore-wrn50 (mock)';

    public const MODEL_VERSION = '0.1.0-mock';

    /**
     * @return array{verdict: Verdict, defect_type_id: int|null, confidence: float, model_name: string, model_version: string, latency_ms: int, meta: array<string, mixed>}
     */
    public function infer(Station $station, string $contents, float $defectRate = 0.3): array
    {
        $random = new Randomizer(new Mt19937(crc32($contents)));

        /** @var list<DefectType> $candidates */
        $candidates = $station->defectTypes
            ->filter(fn (DefectType $type) => $type->viability->detectableByCamera())
            ->values()
            ->all();

        $isDefect = $candidates !== [] && $random->nextFloat() < $defectRate;

        if (! $isDefect) {
            return [
                'verdict' => Verdict::Ok,
                'defect_type_id' => null,
                'confidence' => round(0.85 + $random->nextFloat() * 0.145, 4),
                'model_name' => self::MODEL_NAME,
                'model_version' => self::MODEL_VERSION,
                'latency_ms' => $random->getInt(18, 45),
                'meta' => ['anomaly_score' => round($random->nextFloat() * 0.3, 3)],
            ];
        }

        $type = $candidates[$random->getInt(0, count($candidates) - 1)];

        return [
            'verdict' => Verdict::Defect,
            'defect_type_id' => $type->id,
            'confidence' => round(0.62 + $random->nextFloat() * 0.36, 4),
            'model_name' => self::MODEL_NAME,
            'model_version' => self::MODEL_VERSION,
            'latency_ms' => $random->getInt(18, 45),
            'meta' => self::metaFor($type, $random),
        ];
    }

    /**
     * Extra evidence attached to a defect: a normalized bounding box for
     * surface defects, or a measurement vs. tolerance for geometric ones.
     *
     * @return array<string, mixed>
     */
    public static function metaFor(DefectType $type, Randomizer $random): array
    {
        if (self::isMeasurement($type)) {
            $tolerance = 1.5;

            return [
                'measured_mm' => round($tolerance + 0.3 + $random->nextFloat() * 2.5, 2),
                'tolerance_mm' => $tolerance,
                'anomaly_score' => round(0.7 + $random->nextFloat() * 0.3, 3),
            ];
        }

        if ($region = SyntheticMachete::regionFor($type->code)) {
            return ['bbox' => $region, 'anomaly_score' => round(0.7 + $random->nextFloat() * 0.3, 3)];
        }

        // Normalized [x, y, w, h] inside the blade area of a 1200x400 frame.
        $w = 0.04 + $random->nextFloat() * 0.06;
        $h = 0.10 + $random->nextFloat() * 0.10;

        return [
            'bbox' => [
                round(0.32 + $random->nextFloat() * (0.50 - $w), 4),
                round(0.40 + $random->nextFloat() * (0.22 - $h), 4),
                round($w, 4),
                round($h, 4),
            ],
            'anomaly_score' => round(0.7 + $random->nextFloat() * 0.3, 3),
        ];
    }

    public static function isMeasurement(DefectType $type): bool
    {
        return $type->ml_task !== null && str_starts_with($type->ml_task, 'Medición');
    }
}
