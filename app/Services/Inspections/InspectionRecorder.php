<?php

namespace App\Services\Inspections;

use App\Enums\InspectionSource;
use App\Enums\Verdict;
use App\Models\Inspection;
use App\Models\Station;
use Carbon\CarbonInterface;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Str;
use Throwable;

/**
 * Persists one inspection: image to the storage disk, metadata to the DB.
 */
class InspectionRecorder
{
    public function __construct(private readonly InspectionImageStore $images) {}

    /**
     * @param  array{verdict: Verdict, defect_type_id: int|null, confidence: float, model_name?: string|null, model_version?: string|null, latency_ms?: int|null, meta?: array<string, mixed>|null}  $result
     */
    public function record(
        Station $station,
        array $result,
        string $contents,
        string $extension,
        string $mime,
        InspectionSource $source,
        ?CarbonInterface $capturedAt = null,
        ?string $deviceId = null,
        ?int $uploadedById = null,
    ): Inspection {
        $uuid = (string) Str::uuid();
        $capturedAt ??= now();

        // Write the file first; if the DB insert fails we remove it again so
        // we never leave orphan images behind.
        $path = $this->images->put($station, $uuid, $contents, $extension, $capturedAt);

        try {
            return DB::transaction(fn () => Inspection::create([
                'uuid' => $uuid,
                'station_id' => $station->id,
                'verdict' => $result['verdict'],
                'defect_type_id' => $result['verdict'] === Verdict::Defect ? $result['defect_type_id'] : null,
                'confidence' => $result['confidence'],
                'image_disk' => $this->images->diskName(),
                'image_path' => $path,
                'image_mime' => $mime,
                'image_size' => strlen($contents),
                'model_name' => $result['model_name'] ?? null,
                'model_version' => $result['model_version'] ?? null,
                'latency_ms' => $result['latency_ms'] ?? null,
                'source' => $source,
                'device_id' => $deviceId,
                'uploaded_by_id' => $uploadedById,
                'meta' => $result['meta'] ?? null,
                'captured_at' => $capturedAt,
            ]));
        } catch (Throwable $e) {
            $this->images->disk()->delete($path);

            throw $e;
        }
    }
}
