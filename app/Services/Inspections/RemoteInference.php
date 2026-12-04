<?php

namespace App\Services\Inspections;

use App\Enums\Verdict;
use App\Models\DefectType;
use Illuminate\Http\Client\ConnectionException;
use Illuminate\Http\Client\RequestException;
use Illuminate\Support\Facades\Http;
use RuntimeException;

/**
 * Client for the Docker inference service (POST /predict).
 *
 * Mode c (current) returns a label per detection plus measurements in mm: the
 * label is mapped to the PC08 defect catalog and the measurements go to meta.
 * Mode b has no class, so the inspection is stored without a defect type.
 * Boxes are kept in meta.detections, normalised to 0..1 for the UI.
 */
class RemoteInference
{
    public function enabled(string $stationCode): bool
    {
        $station = config('inspection.inference.station');

        return filled(config('inspection.inference.url')) && (blank($station) || $station === $stationCode);
    }

    /**
     * @return array{verdict: Verdict, defect_type_id: int|null, confidence: float, model_name: string, model_version: string|null, latency_ms: int, meta: array<string, mixed>}
     */
    public function infer(string $contents, string $filename): array
    {
        $url = rtrim((string) config('inspection.inference.url'), '/').'/predict';

        try {
            $body = Http::withBasicAuth(
                (string) config('inspection.inference.user'),
                (string) config('inspection.inference.password'),
            )
                ->timeout((int) config('inspection.inference.timeout', 30))
                ->attach('file', $contents, $filename)
                ->post($url)
                ->throw()
                ->json();
        } catch (ConnectionException|RequestException $e) {
            throw new RuntimeException('El servicio de inferencia no respondió: '.$e->getMessage(), previous: $e);
        }

        [$w, $h] = $body['image_size'] ?? [1, 1];
        $detections = array_map(fn (array $d) => [
            'bbox' => [
                round($d['bbox'][0] / max(1, $w), 4),
                round($d['bbox'][1] / max(1, $h), 4),
                round($d['bbox'][2] / max(1, $w), 4),
                round($d['bbox'][3] / max(1, $h), 4),
            ],
            'bbox_px' => $d['bbox'],
            'score' => $d['score'],
        ], $body['detections'] ?? []);

        $mode = $body['mode'] ?? 'b';
        $label = $body['detections'][0]['label'] ?? null;

        return [
            'verdict' => $body['verdict'] === 'DEFECTO' ? Verdict::Defect : Verdict::Ok,
            'defect_type_id' => $this->defectTypeId($label),
            'confidence' => (float) $body['confidence'],
            'model_name' => $mode === 'c' ? 'pc08-medicion-superficie' : 'patchcore-resnet18',
            'model_version' => $body['model_version'] ?? null,
            'latency_ms' => (int) round($body['inference_ms'] ?? 0),
            'meta' => [
                'mode' => $mode,
                'label' => $label,
                'measurements' => $body['measurements'] ?? null,
                'detections' => $detections,
                'bbox' => $detections[0]['bbox'] ?? null,
                'anomaly_score' => $body['anomaly_score'] ?? null,
                'threshold' => $body['threshold'] ?? null,
                'data_version' => $body['data_version'] ?? null,
                'image_size' => $body['image_size'] ?? null,
            ],
        ];
    }

    /**
     * Mode c labels map to the PC08 defect catalog; mode b has no label.
     */
    private function defectTypeId(?string $label): ?int
    {
        $code = match ($label) {
            'deflexion' => 'deflexion',
            'panda' => 'panda',
            'torcida' => 'torcido',
            'enconchado' => 'enconchado',
            'mancha_superficial', 'marca_lineal' => $label,
            default => null,
        };

        return $code === null ? null : DefectType::where('code', $code)->value('id');
    }
}
