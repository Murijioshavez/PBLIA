<?php

use App\Enums\Verdict;
use App\Models\Inspection;
use App\Models\User;
use Database\Seeders\StationCatalogSeeder;
use Illuminate\Http\UploadedFile;
use Illuminate\Support\Facades\Http;
use Illuminate\Support\Facades\Storage;

beforeEach(function () {
    Storage::fake('local');
    config([
        'inspection.disk' => 'local',
        'inspection.inference.url' => 'https://inference.test',
        'inspection.inference.password' => 'secret',
    ]);
    $this->seed(StationCatalogSeeder::class);
    $this->user = User::factory()->create();
    $this->team = $this->user->currentTeam;
});

function uploadPiece($test)
{
    return $test->actingAs($test->user)->post("/{$test->team->slug}/inspections", [
        'station' => 'PC08',
        'image' => UploadedFile::fake()->createWithContent(
            'pieza.png',
            base64_decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=='),
        ),
    ]);
}

test('a manual upload is classified by the real inference service (mode b)', function () {
    Http::fake([
        'inference.test/predict' => Http::response([
            'verdict' => 'DEFECTO',
            'confidence' => 0.91,
            'mode' => 'b',
            'detections' => [['bbox' => [100, 50, 200, 100], 'score' => 0.88]],
            'image_size' => [1000, 500],
            'inference_ms' => 42.5,
            'anomaly_score' => 3.1,
            'threshold' => 2.4,
            'model_version' => 'patchcore-r18-test',
            'data_version' => 'data-abc',
        ]),
    ]);

    uploadPiece($this)->assertRedirect();

    $inspection = Inspection::sole();
    expect($inspection->verdict)->toBe(Verdict::Defect)
        ->and($inspection->defect_type_id)->toBeNull()   // mode b: no class
        ->and($inspection->model_version)->toBe('patchcore-r18-test')
        ->and($inspection->latency_ms)->toBe(43)
        ->and($inspection->meta['detections'][0]['bbox'])->toBe([0.1, 0.1, 0.2, 0.2])
        ->and($inspection->meta['data_version'])->toBe('data-abc');

    Http::assertSent(fn ($request) => $request->url() === 'https://inference.test/predict'
        && $request->hasHeader('Authorization'));
});

test('if the inference service is down nothing is stored and the user is told', function () {
    Http::fake(['inference.test/*' => Http::response('boom', 503)]);

    uploadPiece($this)->assertRedirect();

    expect(Inspection::count())->toBe(0);
});
