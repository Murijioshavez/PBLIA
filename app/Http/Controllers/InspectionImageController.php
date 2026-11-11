<?php

namespace App\Http\Controllers;

use App\Models\Inspection;
use App\Services\Inspections\InspectionImageStore;
use Illuminate\Http\Request;
use Symfony\Component\HttpFoundation\Response;

/**
 * Serves an inspection image to authenticated users only.
 */
class InspectionImageController extends Controller
{
    public function __invoke(Request $request, string $current_team, Inspection $inspection, InspectionImageStore $images): Response
    {
        return $images->response($inspection);
    }
}
