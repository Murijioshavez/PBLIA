<?php

namespace App\Http\Controllers;

use App\Enums\InspectionSource;
use App\Enums\Verdict;
use App\Enums\Viability;
use App\Http\Requests\Inspections\UploadInspectionRequest;
use App\Models\DefectType;
use App\Models\Inspection;
use App\Models\Station;
use App\Models\User;
use App\Services\Inspections\InspectionImageStore;
use App\Services\Inspections\InspectionRecorder;
use App\Services\Inspections\MockInference;
use App\Services\Inspections\RemoteInference;
use Illuminate\Http\RedirectResponse;
use Illuminate\Http\Request;
use Illuminate\Http\UploadedFile;
use Illuminate\Support\Facades\DB;
use Illuminate\Validation\Rule;
use Illuminate\Validation\ValidationException;
use Inertia\Inertia;
use Inertia\Response;
use RuntimeException;

class InspectionController extends Controller
{
    /**
     * History, filterable by station, defect, verdict and date range.
     */
    public function index(Request $request): Response
    {
        $teamSlug = $this->teamSlug($request);

        $filters = $request->validate([
            'station' => ['nullable', 'string', Rule::exists('stations', 'code')],
            'defect' => ['nullable', 'string', Rule::exists('defect_types', 'code')],
            'verdict' => ['nullable', Rule::enum(Verdict::class)],
            'from' => ['nullable', 'date'],
            'to' => ['nullable', 'date', 'after_or_equal:from'],
        ]);

        $inspections = Inspection::query()
            ->with(['station', 'defectType'])
            ->filter($filters)
            ->latest('captured_at')
            ->paginate(20)
            ->withQueryString()
            ->through(fn (Inspection $inspection) => $inspection->toCard($teamSlug));

        return Inertia::render('inspections/index', [
            'filters' => [
                'station' => $filters['station'] ?? '',
                'defect' => $filters['defect'] ?? '',
                'verdict' => $filters['verdict'] ?? '',
                'from' => $filters['from'] ?? '',
                'to' => $filters['to'] ?? '',
            ],
            'stations' => Station::orderBy('sort_order')->get()->map(fn (Station $s) => $s->toSummary()),
            // Only defects the vision system can report; instrument-only
            // checks (enconchado, espesor) never appear in the history.
            'defectTypes' => DefectType::with('stations')
                ->where('viability', '!=', Viability::Instrument)
                ->orderBy('name')
                ->get()
                ->map(fn (DefectType $type) => [
                    ...$type->toSummary(),
                    'stations' => $type->stations->pluck('code')->sort()->values(),
                ]),
            'inspections' => $inspections,
        ]);
    }

    public function show(Request $request, string $current_team, Inspection $inspection): Response
    {
        $inspection->load(['station', 'defectType']);

        return Inertia::render('inspections/show', [
            'inspection' => $inspection->toCard($current_team),
            'canDelete' => $this->canDelete($request->user(), $inspection),
        ]);
    }

    public function destroy(Request $request, string $current_team, Inspection $inspection, InspectionImageStore $images): RedirectResponse
    {
        DB::transaction(function () use ($request, $inspection, $images): void {
            $inspection = Inspection::query()->lockForUpdate()->findOrFail($inspection->id);
            abort_unless($this->canDelete($request->user(), $inspection), 403);

            $inspection->delete();

            if (! $images->delete($inspection)) {
                throw ValidationException::withMessages(['inspection' => 'No se pudo borrar la imagen. Inténtalo de nuevo.']);
            }
        });

        Inertia::flash('toast', ['type' => 'success', 'message' => 'Inspección eliminada.']);

        return to_route('inspections.index', ['current_team' => $current_team]);
    }

    private function canDelete(User $user, Inspection $inspection): bool
    {
        if ($inspection->source !== InspectionSource::Manual) {
            return false;
        }

        if ($inspection->uploaded_by_id !== null) {
            return $inspection->uploaded_by_id === $user->id;
        }

        return $inspection->device_id === 'ui-upload' && config('inspection.legacy_upload_owner') === $user->email;
    }

    /**
     * Manual upload from the live view: store the photo and classify it with
     * the real inference service (POST /predict) or, if it is not configured,
     * with the mock model.
     */
    public function store(UploadInspectionRequest $request, MockInference $mock, RemoteInference $remote, InspectionRecorder $recorder): RedirectResponse
    {
        $station = Station::with('defectTypes')->where('code', (string) $request->input('station'))->firstOrFail();

        /** @var UploadedFile $image */
        $image = $request->file('image');
        $contents = (string) $image->get();

        try {
            $result = $remote->enabled($station->code)
                ? $remote->infer($contents, $image->getClientOriginalName() ?: 'pieza.jpg')
                : $mock->infer($station, $contents);
        } catch (RuntimeException $e) {
            Inertia::flash('toast', ['type' => 'error', 'message' => $e->getMessage()]);

            return back();
        }

        $inspection = $recorder->record(
            $station,
            $result,
            $contents,
            $image->guessExtension() ?? 'jpg',
            $image->getMimeType() ?? 'image/jpeg',
            InspectionSource::Manual,
            deviceId: 'ui-upload',
            uploadedById: $request->user()->id,
        );

        $needsReview = ($result['meta']['measurements']['decision'] ?? null) === 'revision_manual';
        $defectName = $inspection->defectType?->name ?? 'anomalía detectada';

        Inertia::flash('toast', [
            'type' => $inspection->verdict === Verdict::Ok ? 'success' : 'warning',
            'message' => $inspection->verdict === Verdict::Ok
                ? 'Pieza OK'
                : ($needsReview ? 'Revisión manual: ' : 'Defecto: ').$defectName,
        ]);

        return to_route('live', ['current_team' => $this->teamSlug($request), 'station' => $station->code]);
    }
}
