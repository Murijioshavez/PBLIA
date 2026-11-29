<?php

namespace App\Services\Inspections;

use App\Enums\Verdict;
use Illuminate\Http\Client\ConnectionException;
use Illuminate\Http\Client\RequestException;
use Illuminate\Support\Facades\Http;
use RuntimeException;

/**
 * Client for the Docker inference service (POST /predict, scope "b").
 *
 * Scope b returns a verdict and bounding boxes but no defect class, so the
 * inspection is stored as DEFECTO without a defect type ("anomalía") and the
 * boxes are kept in meta.detections, normalised to 0..1 for the UI.
 */
class RemoteInference
{
    public function enabled(): bool
    {
        return filled(config('inspection.inference.url'));
    }

    /**
     * @return array{verdict: Verdict, defect_type_id: null, confidence: float, model_name: string, model_version: string|null, latency_ms: int, meta: array<string, mixed>}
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

        return [
            'verdict' => $body['verdict'] === 'DEFECTO' ? Verdict::Defect : Verdict::Ok,
            'defect_type_id' => null, // scope b: no class
            'confidence' => (float) $body['confidence'],
            'model_name' => 'patchcore-resnet18',
            'model_version' => $body['model_version'] ?? null,
            'latency_ms' => (int) round($body['inference_ms'] ?? 0),
            'meta' => [
                'mode' => $body['mode'] ?? 'b',
                'detections' => $detections,
                'bbox' => $detections[0]['bbox'] ?? null,
                'anomaly_score' => $body['anomaly_score'] ?? null,
                'threshold' => $body['threshold'] ?? null,
                'data_version' => $body['data_version'] ?? null,
                'image_size' => $body['image_size'] ?? null,
            ],
        ];
    }
}
