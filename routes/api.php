<?php

use App\Http\Controllers\Api\IngestInspectionController;
use App\Http\Middleware\EnsureIngestToken;
use Illuminate\Support\Facades\Route;

// Edge device -> server. Authenticated with a shared bearer token.
Route::post('v1/inspections', IngestInspectionController::class)
    ->middleware([EnsureIngestToken::class, 'throttle:120,1'])
    ->name('api.inspections.store');
