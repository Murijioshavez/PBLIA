<?php

namespace App\Models;

use App\Enums\InspectionSource;
use App\Enums\Verdict;
use Illuminate\Database\Eloquent\Attributes\Fillable;
use Illuminate\Database\Eloquent\Builder;
use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\BelongsTo;
use Illuminate\Support\Carbon;

/**
 * @property int $id
 * @property string $uuid
 * @property int $station_id
 * @property Verdict $verdict
 * @property int|null $defect_type_id
 * @property float $confidence
 * @property string|null $image_disk
 * @property string|null $image_path
 * @property string|null $image_mime
 * @property int|null $image_size
 * @property string|null $model_name
 * @property string|null $model_version
 * @property int|null $latency_ms
 * @property InspectionSource $source
 * @property string|null $device_id
 * @property int|null $uploaded_by_id
 * @property array<string, mixed>|null $meta
 * @property Carbon $captured_at
 * @property Carbon|null $created_at
 * @property Carbon|null $updated_at
 * @property-read Station $station
 * @property-read DefectType|null $defectType
 */
#[Fillable([
    'uuid', 'station_id', 'verdict', 'defect_type_id', 'confidence',
    'image_disk', 'image_path', 'image_mime', 'image_size',
    'model_name', 'model_version', 'latency_ms', 'source', 'device_id',
    'meta', 'captured_at', 'uploaded_by_id',
])]
class Inspection extends Model
{
    /**
     * Get the attributes that should be cast.
     *
     * @return array<string, string>
     */
    protected function casts(): array
    {
        return [
            'verdict' => Verdict::class,
            'source' => InspectionSource::class,
            'confidence' => 'float',
            'meta' => 'array',
            'captured_at' => 'datetime',
        ];
    }

    /**
     * @return BelongsTo<Station, $this>
     */
    public function station(): BelongsTo
    {
        return $this->belongsTo(Station::class);
    }

    /**
     * @return BelongsTo<DefectType, $this>
     */
    public function defectType(): BelongsTo
    {
        return $this->belongsTo(DefectType::class);
    }

    /**
     * Apply the history filters coming from the query string.
     *
     * @param  Builder<Inspection>  $query
     * @param  array<string, mixed>  $filters
     */
    public function scopeFilter(Builder $query, array $filters): void
    {
        $query
            ->when($filters['station'] ?? null, fn (Builder $q, string $code) => $q
                ->whereHas('station', fn (Builder $s) => $s->where('code', $code)))
            ->when($filters['defect'] ?? null, fn (Builder $q, string $code) => $q
                ->whereHas('defectType', fn (Builder $d) => $d->where('code', $code)))
            ->when($filters['verdict'] ?? null, fn (Builder $q, string $verdict) => $q
                ->where('verdict', $verdict))
            ->when($filters['from'] ?? null, fn (Builder $q, string $from) => $q
                ->where('captured_at', '>=', Carbon::parse($from)->startOfDay()))
            ->when($filters['to'] ?? null, fn (Builder $q, string $to) => $q
                ->where('captured_at', '<=', Carbon::parse($to)->endOfDay()));
    }

    /**
     * Serialize for the UI. The image URL points to an authenticated route,
     * never to the raw storage location.
     *
     * @return array<string, mixed>
     */
    public function toCard(string $teamSlug): array
    {
        return [
            'id' => $this->id,
            'uuid' => $this->uuid,
            'station' => $this->station->toSummary(),
            'verdict' => $this->verdict->value,
            'verdictLabel' => $this->verdict->label(),
            'defectType' => $this->defectType?->toSummary(),
            'confidence' => round($this->confidence, 4),
            'imageUrl' => $this->image_path
                ? route('inspections.image', ['current_team' => $teamSlug, 'inspection' => $this->id])
                : null,
            'modelName' => $this->model_name,
            'modelVersion' => $this->model_version,
            'latencyMs' => $this->latency_ms,
            'source' => $this->source->value,
            'deviceId' => $this->device_id,
            'meta' => $this->meta,
            'capturedAt' => $this->captured_at->toIso8601String(),
        ];
    }
}
