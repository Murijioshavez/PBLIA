<?php

namespace App\Http\Requests\Inspections;

use Illuminate\Contracts\Validation\ValidationRule;
use Illuminate\Foundation\Http\FormRequest;
use Illuminate\Validation\Rule;

/**
 * Manual upload from the UI: an inspector submits a photo and the (mock)
 * model classifies it.
 */
class UploadInspectionRequest extends FormRequest
{
    public function authorize(): bool
    {
        return $this->user() !== null;
    }

    /**
     * @return array<string, ValidationRule|array<mixed>|string>
     */
    public function rules(): array
    {
        return [
            'station' => ['required', 'string', Rule::exists('stations', 'code')],
            'image' => ['required', 'file', 'mimes:jpg,jpeg,png,webp', 'max:'.config('inspection.max_upload_kb')],
        ];
    }
}
