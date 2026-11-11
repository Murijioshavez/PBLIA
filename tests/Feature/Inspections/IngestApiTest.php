<?php

use App\Models\Inspection;
use Database\Seeders\StationCatalogSeeder;
use Illuminate\Http\UploadedFile;
use Illuminate\Support\Facades\Storage;

beforeEach(function () {
    Storage::fake('local');
    config(['inspection.disk' => 'local', 'inspection.ingest_token' => 'test-token']);
    $this->seed(StationCatalogSeeder::class);
});

function pngUpload(): UploadedFile
{
    return UploadedFile::fake()->createWithContent(
        'frame.png',
        base64_decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=='),
    );
}

test('the ingest API rejects requests without the device token', function () {
    $this->postJson('/api/v1/inspections', ['station' => 'PC08'])->assertUnauthorized();
    $this->withToken('wrong')->postJson('/api/v1/inspections', ['station' => 'PC08'])->assertUnauthorized();
});

test('the edge device can push an inspection with its image', function () {
    $response = $this->withToken('test-token')->post('/api/v1/inspections', [
        'station' => 'PC08',
        'image' => pngUpload(),
        'verdict' => 'defect',
        'defect' => 'poros',
        'confidence' => 0.87,
        'model_name' => 'patchcore-wrn50',
        'latency_ms' => 31,
        'device_id' => 'jetson-pc08',
        'meta' => json_encode(['bbox' => [0.4, 0.45, 0.05, 0.1]]),
    ], ['Accept' => 'application/json']);

    $response->assertCreated()->assertJsonPath('verdict', 'defect');

    $inspection = Inspection::sole();
    expect($inspection->defectType->code)->toBe('poros')
        ->and($inspection->meta['bbox'])->toBe([0.4, 0.45, 0.05, 0.1]);
    Storage::disk('local')->assertExists($inspection->image_path);
});

test('the API refuses defects that belong to another station or to an instrument', function (string $defect) {
    $this->withToken('test-token')->post('/api/v1/inspections', [
        'station' => 'PC08',
        'image' => pngUpload(),
        'verdict' => 'defect',
        'defect' => $defect,
        'confidence' => 0.9,
    ], ['Accept' => 'application/json'])->assertUnprocessable()->assertJsonValidationErrors('defect');

    expect(Inspection::count())->toBe(0);
})->with([
    'other station' => 'mal_remachado',
    'instrument only' => 'enconchado',
]);
