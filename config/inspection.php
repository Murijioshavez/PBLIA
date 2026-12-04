<?php

return [

    /*
    |--------------------------------------------------------------------------
    | Image storage disk
    |--------------------------------------------------------------------------
    |
    | Inspection images are never stored in the database or in git. They are
    | written to a Laravel filesystem disk and the database only keeps the
    | disk name + relative path. In development this is the private "local"
    | disk (storage/app/private). In production point it at an S3-compatible
    | bucket (Cloudflare R2, AWS S3, MinIO) by setting INSPECTIONS_DISK=s3 and
    | the AWS_* variables. No code changes are needed to switch.
    |
    */

    'disk' => env('INSPECTIONS_DISK', 'local'),

    // Accepted upload size, in kilobytes (a 12 MP JPEG is ~3-6 MB).
    'max_upload_kb' => (int) env('INSPECTIONS_MAX_UPLOAD_KB', 15360),

    // Lifetime of presigned URLs when the disk is S3-compatible.
    'signed_url_minutes' => (int) env('INSPECTIONS_SIGNED_URL_MINUTES', 5),

    /*
    |--------------------------------------------------------------------------
    | Retention
    |--------------------------------------------------------------------------
    |
    | OK images are only useful for a short while (re-training, audits), so
    | they are pruned sooner than defect images, which feed the dataset and
    | the quality history. The inspection row is kept; only the file goes.
    |
    */

    'retention_days' => [
        'ok' => (int) env('INSPECTIONS_RETENTION_OK_DAYS', 30),
        'defect' => (int) env('INSPECTIONS_RETENTION_DEFECT_DAYS', 365),
    ],

    /*
    |--------------------------------------------------------------------------
    | Ingest API
    |--------------------------------------------------------------------------
    |
    | Shared secret used by the edge device (camera PC) to push inspections to
    | POST /api/v1/inspections as "Authorization: Bearer <token>".
    |
    */

    'ingest_token' => env('INSPECTION_INGEST_TOKEN'),

    // Password of the seeded demo account (inspector@imacasa.test).
    'demo_password' => env('DEMO_USER_PASSWORD', 'imacasa2026'),
    'legacy_upload_owner' => env('INSPECTION_LEGACY_UPLOAD_OWNER'),

    /*
    |--------------------------------------------------------------------------
    | Inference service (Entrega 2)
    |--------------------------------------------------------------------------
    |
    | Docker service exposing POST /predict (inference-service/). When the URL
    | is set, manual uploads from the UI are classified by the real model;
    | otherwise the deterministic mock model is used.
    |
    */

    'inference' => [
        'url' => env('INFERENCE_URL'),
        'station' => env('INFERENCE_STATION'),
        'user' => env('INFERENCE_USER', 'imacasa'),
        'password' => env('INFERENCE_PASSWORD'),
        'timeout' => (int) env('INFERENCE_TIMEOUT', 30),
    ],

];
