<?php

namespace App\Services\Inspections;

use App\Models\Inspection;
use App\Models\Station;
use Carbon\CarbonInterface;
use Illuminate\Filesystem\FilesystemAdapter;
use Illuminate\Support\Facades\Storage;
use Symfony\Component\HttpFoundation\Response;

/**
 * Single place that knows where inspection images live.
 *
 * Layout: inspections/{station}/{yyyy}/{mm}/{dd}/{uuid}.{ext}
 * - partitioned by station and date so retention and bucket lifecycle
 *   rules can target whole prefixes;
 * - the file name is the inspection UUID, so it is unique and not guessable.
 */
class InspectionImageStore
{
    public function diskName(): string
    {
        return (string) config('inspection.disk', 'local');
    }

    public function disk(?string $name = null): FilesystemAdapter
    {
        /** @var FilesystemAdapter */
        return Storage::disk($name ?? $this->diskName());
    }

    public function pathFor(Station $station, string $uuid, string $extension, CarbonInterface $capturedAt): string
    {
        return sprintf(
            'inspections/%s/%s/%s.%s',
            $station->code,
            $capturedAt->format('Y/m/d'),
            $uuid,
            strtolower($extension),
        );
    }

    /**
     * Write the image bytes and return the relative path.
     */
    public function put(Station $station, string $uuid, string $contents, string $extension, CarbonInterface $capturedAt): string
    {
        $path = $this->pathFor($station, $uuid, $extension, $capturedAt);

        // Private visibility: images are evidence, they are only served
        // through the authenticated route (see response()).
        $this->disk()->put($path, $contents, ['visibility' => 'private']);

        return $path;
    }

    /**
     * Build the HTTP response that serves an inspection image to a logged-in user.
     *
     * - S3/R2: redirect to a short-lived presigned URL, so the bytes do not
     *   travel through the PHP process.
     * - local: stream the file from disk.
     */
    public function response(Inspection $inspection): Response
    {
        $diskName = $inspection->image_disk ?? $this->diskName();
        $disk = $this->disk($diskName);
        $path = (string) $inspection->image_path;

        abort_unless($path !== '' && $disk->exists($path), 404);

        if (config("filesystems.disks.{$diskName}.driver") === 's3') {
            return redirect()->away($disk->temporaryUrl(
                $path,
                now()->addMinutes((int) config('inspection.signed_url_minutes', 5)),
            ));
        }

        return $disk->response($path, null, [
            'Cache-Control' => 'private, max-age=86400, immutable',
            'X-Content-Type-Options' => 'nosniff',
            // Images (including the simulator SVGs) are rendered inert.
            'Content-Security-Policy' => "default-src 'none'; style-src 'unsafe-inline'; sandbox",
        ]);
    }

    public function delete(Inspection $inspection): void
    {
        if ($inspection->image_path) {
            $this->disk($inspection->image_disk)->delete($inspection->image_path);
        }
    }
}
