<?php

namespace App\Console\Commands;

use App\Enums\Verdict;
use App\Models\Inspection;
use App\Services\Inspections\InspectionImageStore;
use Illuminate\Console\Command;

/**
 * Retention policy: delete old image files, keep the inspection rows.
 */
class PruneInspectionImages extends Command
{
    /** @var string */
    protected $signature = 'inspections:prune-images {--dry-run : Only report what would be deleted}';

    /** @var string */
    protected $description = 'Delete inspection images older than the configured retention';

    public function handle(InspectionImageStore $images): int
    {
        $deleted = 0;

        foreach (Verdict::cases() as $verdict) {
            $days = (int) config('inspection.retention_days.'.$verdict->value);

            Inspection::query()
                ->where('verdict', $verdict)
                ->whereNotNull('image_path')
                ->where('captured_at', '<', now()->subDays($days))
                ->chunkById(200, function ($inspections) use ($images, &$deleted) {
                    foreach ($inspections as $inspection) {
                        if (! $this->option('dry-run')) {
                            $images->delete($inspection);
                            $inspection->forceFill(['image_path' => null, 'image_disk' => null])->save();
                        }
                        $deleted++;
                    }
                });
        }

        $this->info(($this->option('dry-run') ? 'Would delete ' : 'Deleted ').$deleted.' image(s).');

        return self::SUCCESS;
    }
}
