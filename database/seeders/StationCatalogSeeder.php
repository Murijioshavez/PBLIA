<?php

namespace Database\Seeders;

use App\Enums\Viability;
use App\Models\DefectType;
use App\Models\Station;
use Illuminate\Database\Seeder;

/**
 * Stations and defect catalog for the three IMACASA stations.
 *
 * PC08 (Enderezado) is the station analysed by this team (Sofás); its
 * viability column is the one argued in the checkpoint report. PC10 and PC12
 * carry a provisional classification that the other teams should replace.
 */
class StationCatalogSeeder extends Seeder
{
    private const SURFACE = 'Vista superior, domo/luz difusa';

    private const RAKING = 'Iluminación rasante (4 direcciones) + alta resolución';

    private const PROFILE = 'Vista de perfil a contraluz + calibración px→mm';

    private const SCALE = 'Vista superior a contraluz + referencia de escala px→mm';

    public function run(): void
    {
        $stations = [
            'PC08' => Station::updateOrCreate(['code' => 'PC08'], [
                'name' => 'Enderezado',
                'description' => 'Hoja sin cacha después del tratamiento térmico; se endereza y se pule.',
                'implemented' => true,
                'sort_order' => 1,
            ]),
            'PC10' => Station::updateOrCreate(['code' => 'PC10'], [
                'name' => 'Montaje',
                'description' => 'Montaje y remachado de cachas.',
                'implemented' => false,
                'sort_order' => 2,
            ]),
            'PC12' => Station::updateOrCreate(['code' => 'PC12'], [
                'name' => 'Inyectado',
                'description' => 'Cacha inyectada en plástico.',
                'implemented' => false,
                'sort_order' => 3,
            ]),
        ];

        // [code, name, viability, ML task, capture, stations]
        $catalog = [
            // --- PC08 Enderezado (our station) ---
            ['golpes', 'Golpes', Viability::CvSpecial, 'Detección de objetos', self::RAKING, ['PC08']],
            ['huellas', 'Huellas', Viability::Cv2d, 'Detección de anomalías', self::SURFACE, ['PC08']],
            ['poros', 'Poros', Viability::CvSpecial, 'Detección de objetos pequeños (tiles)', self::RAKING, ['PC08']],
            ['ondulado_lomo', 'Ondulado del lomo', Viability::CvSpecial, 'Medición geométrica (visión clásica)', self::PROFILE, ['PC08']],
            ['enconchado', 'Enconchado', Viability::Instrument, null, 'Galga + mármol (deformación transversal fuera de plano)', ['PC08']],
            ['torcido', 'Torcido', Viability::CvSpecial, 'Medición geométrica (visión clásica)', self::PROFILE, ['PC08']],
            ['mal_pulido', 'Mal pulido', Viability::Cv2d, 'Clasificación / detección de anomalías', self::SURFACE, ['PC08']],
            ['mancha_superficial', 'Mancha superficial', Viability::Cv2d, 'Localización de marcas para revisión', self::SURFACE, ['PC08']],
            ['marca_lineal', 'Marca lineal', Viability::Cv2d, 'Localización de marcas para revisión', self::SURFACE, ['PC08']],
            ['hoja_ampollada_quemada', 'Hoja ampollada/quemada', Viability::Cv2d, 'Segmentación', self::SURFACE.' (color calibrado)', ['PC08']],
            ['deflexion', 'Deflexión (despegue > T)', Viability::CvSpecial, 'Medición geométrica (visión clásica)', self::PROFILE.' + galga de 3 mm', ['PC08']],
            ['panda', 'Hoja panda', Viability::CvSpecial, 'Medición geométrica (visión clásica)', self::PROFILE.' + galga de 3 mm', ['PC08']],

            // --- PC10 Montaje (provisional) ---
            ['largo_fuera_tolerancia', 'Largo fuera de tolerancia', Viability::CvSpecial, 'Medición geométrica (visión clásica)', self::SCALE, ['PC10']],
            ['ancho_fuera_tolerancia', 'Ancho fuera de tolerancia', Viability::CvSpecial, 'Medición geométrica (visión clásica)', self::SCALE, ['PC10']],
            ['espesor_fuera_medida', 'Espesor fuera de medida', Viability::Instrument, null, 'Calibrador / micrómetro', ['PC10']],
            ['mal_acabado', 'Mal acabado', Viability::Cv2d, 'Detección de anomalías', self::SURFACE, ['PC10']],
            ['mal_ajuste', 'Mal ajuste', Viability::CvSpecial, 'Detección de objetos', 'Vista de canto con luz rasante', ['PC10']],
            ['mal_remachado', 'Mal remachado', Viability::Cv2d, 'Detección de objetos', self::SURFACE, ['PC10']],
            ['remaches_oxido', 'Remaches con óxido', Viability::Cv2d, 'Detección de objetos', self::SURFACE, ['PC10']],

            // --- Shared by PC10 and PC12: one concept, two stations ---
            ['desface_cacha', 'Desface de cacha', Viability::CvSpecial, 'Detección de keypoints + medición', self::SCALE, ['PC10', 'PC12']],

            // --- PC12 Inyectado (provisional) ---
            ['dimensiones_fuera_espec', 'Dimensiones fuera de especificación', Viability::CvSpecial, 'Medición geométrica (visión clásica)', self::SCALE, ['PC12']],
            ['mal_inyectado', 'Mal inyectado', Viability::Cv2d, 'Detección de objetos', self::SURFACE, ['PC12']],
            ['pollera_tapada', 'Pollera tapada', Viability::Cv2d, 'Clasificación', self::SURFACE, ['PC12']],
            ['oxido_hoja', 'Óxido en hoja', Viability::Cv2d, 'Segmentación', self::SURFACE, ['PC12']],
            ['mal_desbarbado', 'Mal desbarbado', Viability::Cv2d, 'Detección de objetos', self::SURFACE, ['PC12']],
        ];

        foreach ($catalog as [$code, $name, $viability, $task, $capture, $stationCodes]) {
            $type = DefectType::updateOrCreate(['code' => $code], [
                'name' => $name,
                'viability' => $viability,
                'ml_task' => $task,
                'capture' => $capture,
            ]);

            $type->stations()->sync(array_map(fn (string $c) => $stations[$c]->id, $stationCodes));
        }
    }
}
