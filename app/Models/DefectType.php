<?php

namespace App\Models;

use App\Enums\Viability;
use Illuminate\Database\Eloquent\Attributes\Fillable;
use Illuminate\Database\Eloquent\Collection;
use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\BelongsToMany;
use Illuminate\Support\Carbon;

/**
 * @property int $id
 * @property string $code
 * @property string $name
 * @property string|null $description
 * @property Viability $viability
 * @property string|null $ml_task
 * @property string|null $capture
 * @property Carbon|null $created_at
 * @property Carbon|null $updated_at
 * @property-read Collection<int, Station> $stations
 */
#[Fillable(['code', 'name', 'description', 'viability', 'ml_task', 'capture'])]
class DefectType extends Model
{
    /**
     * Get the attributes that should be cast.
     *
     * @return array<string, string>
     */
    protected function casts(): array
    {
        return [
            'viability' => Viability::class,
        ];
    }

    /**
     * @return BelongsToMany<Station, $this>
     */
    public function stations(): BelongsToMany
    {
        return $this->belongsToMany(Station::class);
    }

    /**
     * @return array<string, mixed>
     */
    public function toSummary(): array
    {
        return [
            'id' => $this->id,
            'code' => $this->code,
            'name' => $this->name,
            'viability' => $this->viability->value,
            'viabilityLabel' => $this->viability->label(),
            'mlTask' => $this->ml_task,
            'capture' => $this->capture,
        ];
    }
}
