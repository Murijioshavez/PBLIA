<?php

namespace Database\Seeders;

use App\Actions\Teams\CreateTeam;
use App\Models\User;
use Illuminate\Database\Seeder;
use Illuminate\Support\Facades\DB;

class DatabaseSeeder extends Seeder
{
    /**
     * Seed the application's database.
     */
    public function run(CreateTeam $createTeam): void
    {
        $this->call(StationCatalogSeeder::class);

        // Demo account for the class presentation (change it outside the demo).
        if (! User::where('email', 'inspector@imacasa.test')->exists()) {
            DB::transaction(function () use ($createTeam): void {
                $user = new User([
                    'name' => 'Inspector Demo',
                    'email' => 'inspector@imacasa.test',
                    'password' => config('inspection.demo_password'),
                ]);
                $user->email_verified_at = now();
                $user->save();

                $createTeam->handle($user, $user->name."'s Team", isPersonal: true);
            });
        }

        $this->call(DemoInspectionSeeder::class);
    }
}
