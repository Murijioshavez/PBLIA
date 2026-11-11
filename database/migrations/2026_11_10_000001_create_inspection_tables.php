<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    /**
     * Run the migrations.
     */
    public function up(): void
    {
        Schema::create('stations', function (Blueprint $table) {
            $table->id();
            $table->string('code', 8)->unique();             // PC08, PC10, PC12
            $table->string('name');                           // Enderezado, Montaje, Inyectado
            $table->text('description')->nullable();
            $table->boolean('implemented')->default(false);   // station built by this team
            $table->unsignedSmallInteger('sort_order')->default(0);
            $table->timestamps();
        });

        // One row per defect *concept*. A defect that appears in several
        // stations (e.g. "desface de cacha" in PC10 and PC12) is a single
        // row linked to both stations through the pivot table, so the
        // history can filter by defect and still show where it was found.
        Schema::create('defect_types', function (Blueprint $table) {
            $table->id();
            $table->string('code', 64)->unique();
            $table->string('name');
            $table->text('description')->nullable();
            $table->string('viability', 16);                  // App\Enums\Viability
            $table->string('ml_task', 64)->nullable();        // detection, anomaly, measurement...
            $table->string('capture', 160)->nullable();       // capture needed (raking light, profile...)
            $table->timestamps();
        });

        Schema::create('defect_type_station', function (Blueprint $table) {
            $table->foreignId('defect_type_id')->constrained()->cascadeOnDelete();
            $table->foreignId('station_id')->constrained()->cascadeOnDelete();
            $table->primary(['defect_type_id', 'station_id']);
        });

        Schema::create('inspections', function (Blueprint $table) {
            $table->id();
            $table->uuid('uuid')->unique();
            $table->foreignId('station_id')->constrained()->restrictOnDelete();
            $table->string('verdict', 8);                     // App\Enums\Verdict
            $table->foreignId('defect_type_id')->nullable()->constrained()->nullOnDelete();
            $table->decimal('confidence', 5, 4);              // 0.0000 - 1.0000

            // The image itself lives on a filesystem disk (local or S3/R2),
            // never in the database: we only keep a pointer to it.
            $table->string('image_disk', 32)->nullable();
            $table->string('image_path')->nullable();
            $table->string('image_mime', 64)->nullable();
            $table->unsignedInteger('image_size')->nullable();

            $table->string('model_name', 64)->nullable();
            $table->string('model_version', 32)->nullable();
            $table->unsignedInteger('latency_ms')->nullable();
            $table->string('source', 16);                     // App\Enums\InspectionSource
            $table->string('device_id', 64)->nullable();
            $table->json('meta')->nullable();                 // bounding boxes, extra scores...
            $table->timestamp('captured_at');
            $table->timestamps();

            $table->index(['station_id', 'captured_at']);
            $table->index(['defect_type_id', 'captured_at']);
            $table->index(['verdict', 'captured_at']);
        });
    }

    /**
     * Reverse the migrations.
     */
    public function down(): void
    {
        Schema::dropIfExists('inspections');
        Schema::dropIfExists('defect_type_station');
        Schema::dropIfExists('defect_types');
        Schema::dropIfExists('stations');
    }
};
