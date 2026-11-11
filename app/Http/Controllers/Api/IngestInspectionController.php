<?php

namespace App\Http\Controllers\Api;

use App\Enums\InspectionSource;
use App\Enums\Verdict;
use App\Http\Controllers\Controller;
use App\Http\Requests\Inspections\IngestInspectionRequest;
use App\Models\DefectType;
use App\Models\Station;
use App\Services\Inspections\InspectionRecorder;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\UploadedFile;
use Illuminate\Support\Carbon;

/**
 * POST /api/v1/inspections — entry point for the camera/edge device.
 */
class IngestInspectionController extends Controller
{
    public function __invoke(IngestInspectionRequest $request, InspectionRecorder $recorder): JsonResponse
    {
        $station = Station::where('code', (string) $request->input('station'))->firstOrFail();
        $verdict = Verdict::from($request->string('verdict')->value());

        /** @var UploadedFile $image */
        $image = $request->file('image');

        $defectId = $verdict === Verdict::Defect
            ? DefectType::where('code', (string) $request->input('defect'))->value('id')
            : null;

        $inspection = $recorder->record(
            $station,
            [
                'verdict' => $verdict,
                'defect_type_id' => $defectId,
                'confidence' => (float) $request->input('confidence'),
                'model_name' => $request->input('model_name'),
                'model_version' => $request->input('model_version'),
                'latency_ms' => $request->filled('latency_ms') ? $request->integer('latency_ms') : null,
                'meta' => $request->filled('meta') ? json_decode((string) $request->input('meta'), true) : null,
            ],
            (string) $image->get(),
            $image->guessExtension() ?? 'jpg',
            $image->getMimeType() ?? 'image/jpeg',
            InspectionSource::Camera,
            $request->filled('captured_at') ? Carbon::parse((string) $request->input('captured_at')) : null,
            $request->input('device_id'),
        );

        return response()->json([
            'id' => $inspection->id,
            'uuid' => $inspection->uuid,
            'station' => $station->code,
            'verdict' => $inspection->verdict->value,
            'image_path' => $inspection->image_path,
        ], 201);
    }
}
