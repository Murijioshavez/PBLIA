<?php

use App\Enums\InspectionSource;
use App\Enums\Verdict;
use App\Models\DefectType;
use App\Models\Inspection;
use App\Models\Station;
use App\Models\User;
use App\Services\Inspections\InspectionRecorder;
use Database\Seeders\StationCatalogSeeder;
use Illuminate\Http\UploadedFile;
use Illuminate\Support\Facades\Storage;
use Inertia\Testing\AssertableInertia as Assert;

// 1x1 transparent PNG
const TINY_PNG = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==';

beforeEach(function () {
    Storage::fake('local');
    config(['inspection.disk' => 'local']);
    $this->seed(StationCatalogSeeder::class);
    $this->user = User::factory()->create();
    $this->team = $this->user->currentTeam;
});

function recordInspection(string $station, ?string $defect = null): Inspection
{
    return app(InspectionRecorder::class)->record(
        Station::where('code', $station)->firstOrFail(),
        [
            'verdict' => $defect ? Verdict::Defect : Verdict::Ok,
            'defect_type_id' => $defect ? DefectType::where('code', $defect)->value('id') : null,
            'confidence' => 0.9,
        ],
        base64_decode(TINY_PNG),
        'png',
        'image/png',
        InspectionSource::Manual,
    );
}

test('guests cannot see the inspection pages', function () {
    $this->get("/{$this->team->slug}/live")->assertRedirect(route('login'));
    $this->get("/{$this->team->slug}/inspections")->assertRedirect(route('login'));
});

test('the live view defaults to the implemented station (PC08)', function () {
    recordInspection('PC08', 'golpes');

    $this->actingAs($this->user)
        ->get("/{$this->team->slug}/live")
        ->assertOk()
        ->assertInertia(fn (Assert $page) => $page
            ->component('inspections/live')
            ->where('selected', 'PC08')
            ->has('stations', 3)
            ->where('summary.latest.verdict', 'defect')
            ->where('summary.latest.defectType.code', 'golpes'));
});

test('the dashboard shows the board of the three stations', function () {
    $this->actingAs($this->user)
        ->get(route('dashboard', ['current_team' => $this->team->slug]))
        ->assertOk()
        ->assertInertia(fn (Assert $page) => $page->has('board', 3));
});

test('the history only offers defects the camera can detect', function () {
    $this->actingAs($this->user)
        ->get("/{$this->team->slug}/inspections")
        ->assertInertia(fn (Assert $page) => $page
            ->where('defectTypes', fn ($types) => collect($types)->pluck('code')->doesntContain('enconchado')
                && collect($types)->pluck('code')->doesntContain('espesor_fuera_medida')
                && collect($types)->pluck('code')->contains('desface_cacha')));
});

test('history can be filtered by station and by a defect shared by two stations', function () {
    recordInspection('PC08', 'golpes');
    recordInspection('PC10', 'desface_cacha');
    recordInspection('PC12', 'desface_cacha');
    recordInspection('PC12');

    $this->actingAs($this->user)
        ->get("/{$this->team->slug}/inspections?defect=desface_cacha")
        ->assertInertia(fn (Assert $page) => $page
            ->component('inspections/index')
            ->where('inspections.total', 2));

    $this->actingAs($this->user)
        ->get("/{$this->team->slug}/inspections?defect=desface_cacha&station=PC12")
        ->assertInertia(fn (Assert $page) => $page->where('inspections.total', 1));

    $this->actingAs($this->user)
        ->get("/{$this->team->slug}/inspections?station=PC12&verdict=ok")
        ->assertInertia(fn (Assert $page) => $page->where('inspections.total', 1));
});

test('images are stored on the disk, not in the database, and served only to logged-in users', function () {
    $inspection = recordInspection('PC08');

    expect($inspection->image_path)->toStartWith('inspections/PC08/'.now()->format('Y/m/d').'/');
    Storage::disk('local')->assertExists($inspection->image_path);

    $url = "/{$this->team->slug}/inspections/{$inspection->id}/image";

    $this->get($url)->assertRedirect(route('login'));
    $this->actingAs($this->user)->get($url)->assertOk();
});

test('a manual upload is stored and classified by the mock model', function () {
    $this->actingAs($this->user)
        ->post("/{$this->team->slug}/inspections", [
            'station' => 'PC08',
            'image' => UploadedFile::fake()->createWithContent('pieza.png', base64_decode(TINY_PNG)),
        ])
        ->assertRedirect();

    $inspection = Inspection::sole();
    expect($inspection->source)->toBe(InspectionSource::Manual);
    Storage::disk('local')->assertExists($inspection->image_path);

    // The vision system never reports a defect that is measured with an instrument.
    if ($inspection->defectType) {
        expect($inspection->defectType->viability->detectableByCamera())->toBeTrue();
    }
});
