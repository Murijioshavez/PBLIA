<?php

namespace App\Http\Controllers;

use App\Models\Team;
use Illuminate\Http\Request;

abstract class Controller
{
    /**
     * Slug of the team in the current URL ({current_team} prefix).
     */
    protected function teamSlug(Request $request): string
    {
        $team = $request->route('current_team');

        return $team instanceof Team ? $team->slug : (string) $team;
    }
}
