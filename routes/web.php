<?php

use App\Http\Controllers\DashboardController;
use App\Http\Controllers\InspectionController;
use App\Http\Controllers\InspectionImageController;
use App\Http\Controllers\LiveController;
use App\Http\Controllers\Teams\TeamInvitationController;
use App\Http\Middleware\EnsureTeamMembership;
use Illuminate\Support\Facades\Route;

Route::inertia('/', 'welcome')->name('home');

Route::prefix('{current_team}')
    ->middleware(['auth', 'verified', EnsureTeamMembership::class])
    ->group(function () {
        Route::get('dashboard', DashboardController::class)->name('dashboard');

        // Visual inspection (PC08 / PC10 / PC12)
        Route::get('live', LiveController::class)->name('live');
        Route::get('inspections', [InspectionController::class, 'index'])->name('inspections.index');
        Route::post('inspections', [InspectionController::class, 'store'])->name('inspections.store');
        Route::get('inspections/{inspection}', [InspectionController::class, 'show'])->name('inspections.show');
        Route::delete('inspections/{inspection}', [InspectionController::class, 'destroy'])->name('inspections.destroy');
        Route::get('inspections/{inspection}/image', InspectionImageController::class)->name('inspections.image');
    });

Route::middleware(['auth'])->group(function () {
    Route::post('invitations/{invitation}/accept', [TeamInvitationController::class, 'accept'])->name('invitations.accept');
    Route::delete('invitations/{invitation}', [TeamInvitationController::class, 'decline'])->name('invitations.decline');
});

require __DIR__.'/settings.php';
