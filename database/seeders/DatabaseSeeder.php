<?php

namespace Database\Seeders;

use App\Models\User;
use Illuminate\Database\Console\Seeds\WithoutModelEvents;
use Illuminate\Database\Seeder;

class DatabaseSeeder extends Seeder
{
    use WithoutModelEvents;

    /**
     * Seed the application's database.
     */
    public function run(): void
    {
        $this->call(StationCatalogSeeder::class);

        // Demo account for the class presentation (change it outside the demo).
        if (! User::where('email', 'inspector@imacasa.test')->exists()) {
            User::factory()->create([
                'name' => 'Inspector Demo',
                'email' => 'inspector@imacasa.test',
                'password' => env('DEMO_USER_PASSWORD', 'imacasa2026'),
            ]);
        }

        $this->call(DemoInspectionSeeder::class);
    }
}
