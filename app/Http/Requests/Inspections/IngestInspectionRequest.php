<?php

namespace App\Http\Requests\Inspections;

use App\Enums\Verdict;
use App\Models\DefectType;
use Closure;
use Illuminate\Contracts\Validation\ValidationRule;
use Illuminate\Foundation\Http\FormRequest;
use Illuminate\Validation\Rule;

/**
 * Payload sent by the edge device: the captured image plus the result of the
 * inference that already ran next to the camera.
 */
class IngestInspectionRequest extends FormRequest
{
    public function authorize(): bool
    {
        return true; // authenticated by EnsureIngestToken
    }

    /**
     * @return array<string, ValidationRule|array<mixed>|string>
     */
    public function rules(): array
    {
        return [
            'station' => ['required', 'string', Rule::exists('stations', 'code')],
            // Cameras send raster images only.
            'image' => ['required', 'file', 'mimes:jpg,jpeg,png,webp', 'max:'.config('inspection.max_upload_kb')],
            'verdict' => ['required', Rule::enum(Verdict::class)],
            'defect' => [
                'nullable',
                'required_if:verdict,'.Verdict::Defect->value,
                'prohibited_if:verdict,'.Verdict::Ok->value,
                'string',
                $this->defectBelongsToStation(...),
            ],
            'confidence' => ['required', 'numeric', 'between:0,1'],
            'model_name' => ['nullable', 'string', 'max:64'],
            'model_version' => ['nullable', 'string', 'max:32'],
            'latency_ms' => ['nullable', 'integer', 'min:0'],
            'device_id' => ['nullable', 'string', 'max:64'],
            'captured_at' => ['nullable', 'date'],
            'meta' => ['nullable', 'json'],
        ];
    }

    /**
     * The defect must exist, belong to the station and be detectable by a
     * camera: an "instrument" defect can never come from the vision system.
     */
    private function defectBelongsToStation(string $attribute, mixed $value, Closure $fail): void
    {
        $type = DefectType::query()
            ->where('code', $value)
            ->whereHas('stations', fn ($q) => $q->where('code', $this->input('station')))
            ->first();

        if ($type === null) {
            $fail('The defect does not belong to this station.');

            return;
        }

        if (! $type->viability->detectableByCamera()) {
            $fail('This defect is measured with an instrument, not by the vision system.');
        }
    }
}
