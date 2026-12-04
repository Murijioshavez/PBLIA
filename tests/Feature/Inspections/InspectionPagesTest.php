<?php

use App\Enums\InspectionSource;
use App\Enums\Verdict;
use App\Models\DefectType;
use App\Models\Inspection;
use App\Models\Station;
use App\Models\User;
use App\Services\Inspections\InspectionImageStore;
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
    config(['inspection.inference.url' => null]);

    $this->actingAs($this->user)
        ->post("/{$this->team->slug}/inspections", [
            'station' => 'PC08',
            'image' => UploadedFile::fake()->createWithContent('pieza.png', base64_decode(TINY_PNG)),
        ])
        ->assertRedirect(route('live', ['current_team' => $this->team->slug, 'station' => 'PC08']));

    $inspection = Inspection::sole();
    expect($inspection->source)->toBe(InspectionSource::Manual)
        ->and($inspection->uploaded_by_id)->toBe($this->user->id);
    Storage::disk('local')->assertExists($inspection->image_path);

    // The vision system never reports a defect that is measured with an instrument.
    if ($inspection->defectType) {
        expect($inspection->defectType->viability->detectableByCamera())->toBeTrue();
    }
});

test('the uploader can delete a manual inspection and its image', function () {
    $inspection = recordInspection('PC08');
    $inspection->update(['uploaded_by_id' => $this->user->id]);
    $url = "/{$this->team->slug}/inspections/{$inspection->id}";

    $this->actingAs($this->user)->get($url)
        ->assertInertia(fn (Assert $page) => $page->where('canDelete', true));
    $this->delete($url)->assertRedirect("/{$this->team->slug}/inspections");

    $this->assertModelMissing($inspection);
    Storage::disk('local')->assertMissing($inspection->image_path);
});

test('a different account cannot delete a manual inspection', function () {
    $inspection = recordInspection('PC08');
    $inspection->update(['uploaded_by_id' => User::factory()->create()->id]);
    $url = "/{$this->team->slug}/inspections/{$inspection->id}";

    $this->actingAs($this->user)->get($url)
        ->assertInertia(fn (Assert $page) => $page->where('canDelete', false));
    $this->delete($url)->assertForbidden();

    $this->assertModelExists($inspection);
    Storage::disk('local')->assertExists($inspection->image_path);
});

test('camera and simulator inspections cannot be deleted even when attributed to the caller', function (InspectionSource $source) {
    $inspection = recordInspection('PC08');
    $inspection->update(['source' => $source, 'uploaded_by_id' => $this->user->id]);

    $this->actingAs($this->user)->delete("/{$this->team->slug}/inspections/{$inspection->id}")->assertForbidden();

    $this->assertModelExists($inspection);
    Storage::disk('local')->assertExists($inspection->image_path);
})->with([InspectionSource::Camera, InspectionSource::Simulator]);

test('legacy uploads are deletable by the configured demo account', function () {
    $inspection = recordInspection('PC08');
    $inspection->update(['device_id' => 'ui-upload']);
    $url = "/{$this->team->slug}/inspections/{$inspection->id}";

    $this->actingAs($this->user)->delete($url)->assertForbidden();
    config(['inspection.legacy_upload_owner' => $this->user->email]);
    $this->delete($url)->assertRedirect("/{$this->team->slug}/inspections");

    $this->assertModelMissing($inspection);
});

test('the inspection stays in history if its image cannot be deleted', function () {
    $inspection = recordInspection('PC08');
    $inspection->update(['uploaded_by_id' => $this->user->id]);
    $this->mock(InspectionImageStore::class)->shouldReceive('delete')->once()->andReturnFalse();

    $this->actingAs($this->user)->deleteJson("/{$this->team->slug}/inspections/{$inspection->id}")
        ->assertUnprocessable()->assertJsonValidationErrors('inspection');

    $this->assertModelExists($inspection);
    Storage::disk('local')->assertExists($inspection->image_path);
});
