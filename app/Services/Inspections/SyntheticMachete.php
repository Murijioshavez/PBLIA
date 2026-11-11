<?php

namespace App\Services\Inspections;

use App\Models\DefectType;
use App\Models\Station;

/**
 * Draws a schematic machete (SVG) with the given defect, used by the demo
 * simulator while the plant has not provided real photos yet.
 *
 * The frame is 1200x400 px and includes a scale ruler, mirroring the capture
 * protocol (fixed field of view + scale reference in every shot).
 */
class SyntheticMachete
{
    public const WIDTH = 1200;

    public const HEIGHT = 400;

    /**
     * Fixed regions (normalized [x, y, w, h]) for defects that live on the
     * handle rather than on the blade surface.
     */
    private const REGIONS = [
        'desface_cacha' => [0.06, 0.38, 0.24, 0.26],
        'mal_ajuste' => [0.25, 0.38, 0.06, 0.30],
        'mal_remachado' => [0.10, 0.40, 0.20, 0.22],
        'remaches_oxido' => [0.10, 0.40, 0.20, 0.22],
        'mal_inyectado' => [0.06, 0.40, 0.22, 0.22],
        'mal_desbarbado' => [0.06, 0.38, 0.22, 0.10],
        'pollera_tapada' => [0.265, 0.38, 0.035, 0.30],
    ];

    /**
     * @return array{0: float, 1: float, 2: float, 3: float}|null
     */
    public static function regionFor(string $defectCode): ?array
    {
        return self::REGIONS[$defectCode] ?? null;
    }

    /**
     * @param  array<string, mixed>  $meta
     */
    public function svg(Station $station, ?DefectType $defect, array $meta, string $caption): string
    {
        $code = $defect?->code;
        $hasHandle = $station->code !== 'PC08'; // at Enderezado the blade has no handle yet

        $parts = [
            $this->defs(),
            '<rect width="1200" height="400" fill="#1d2126"/>',
            $this->ruler(),
            $hasHandle ? $this->handle($station, $code) : $this->tang(),
            $this->blade($code),
        ];

        if ($defect !== null) {
            $parts[] = $this->defectMark($defect, $meta);
        }

        $parts[] = sprintf(
            '<text x="24" y="36" fill="#e5e7eb" font-family="monospace" font-size="20">%s · %s</text>',
            e($station->code),
            e($station->name),
        );
        $parts[] = sprintf(
            '<text x="1176" y="36" fill="#9ca3af" font-family="monospace" font-size="16" text-anchor="end">%s</text>',
            e($caption),
        );

        return sprintf(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d">%s</svg>',
            self::WIDTH, self::HEIGHT, self::WIDTH, self::HEIGHT, implode('', $parts),
        );
    }

    private function defs(): string
    {
        return '<defs>'
            .'<linearGradient id="steel" x1="0" y1="0" x2="0" y2="1">'
            .'<stop offset="0" stop-color="#eef1f4"/><stop offset="0.55" stop-color="#b7bec6"/><stop offset="1" stop-color="#8d96a0"/>'
            .'</linearGradient>'
            .'<radialGradient id="burn"><stop offset="0" stop-color="#3b4b8c"/><stop offset="0.5" stop-color="#8a5a2b" stop-opacity="0.85"/><stop offset="1" stop-color="#c9a24a" stop-opacity="0"/></radialGradient>'
            .'</defs>';
    }

    private function ruler(): string
    {
        // 1000 px = 500 mm -> 0.5 mm/px; a tick every 50 mm.
        $ticks = '';
        for ($i = 0; $i <= 10; $i++) {
            $x = 100 + $i * 100;
            $ticks .= sprintf('<line x1="%d" y1="352" x2="%d" y2="%d" stroke="#fbbf24" stroke-width="2"/>', $x, $x, $i % 2 === 0 ? 372 : 364);
        }

        return '<line x1="100" y1="352" x2="1100" y2="352" stroke="#fbbf24" stroke-width="2"/>'
            .$ticks
            .'<text x="100" y="392" fill="#fbbf24" font-family="monospace" font-size="14">0</text>'
            .'<text x="1100" y="392" fill="#fbbf24" font-family="monospace" font-size="14" text-anchor="end">500 mm</text>';
    }

    private function tang(): string
    {
        return '<rect x="150" y="182" width="190" height="40" rx="6" fill="#7d858f"/>'
            .'<circle cx="210" cy="202" r="6" fill="#1d2126"/><circle cx="285" cy="202" r="6" fill="#1d2126"/>';
    }

    private function handle(Station $station, ?string $code): string
    {
        $transform = $code === 'desface_cacha' ? ' transform="translate(0 18) rotate(2.5 210 202)"' : '';
        $rivetFill = $code === 'remaches_oxido' ? '#a0522d' : '#c9ced4';

        $rivets = '';
        foreach ([150, 215, 280] as $i => $cx) {
            if ($code === 'mal_remachado' && $i === 1) {
                $rivets .= '<circle cx="221" cy="195" r="5" fill="#c9ced4"/><path d="M205 210 L232 186" stroke="#111" stroke-width="2"/>';

                continue;
            }
            $rivets .= sprintf('<circle cx="%d" cy="202" r="8" fill="%s" stroke="#6b7280" stroke-width="2"/>', $cx, $rivetFill);
        }

        $extra = match ($code) {
            'mal_inyectado' => '<path d="M95 190 Q140 175 185 192 T275 188" stroke="#8b6b4f" stroke-width="3" fill="none"/>'
                .'<circle cx="120" cy="220" r="4" fill="#d6d3d1"/><circle cx="250" cy="178" r="3" fill="#d6d3d1"/>',
            'mal_desbarbado' => '<polyline points="90,168 105,158 118,168 132,156 146,168 160,159 175,168 190,157 205,168 222,158 236,168 252,160 266,168 280,157 296,168" fill="#3b2a1e"/>',
            'mal_ajuste' => '<rect x="331" y="170" width="10" height="64" fill="#1d2126"/>',
            default => '',
        };

        $handle = sprintf(
            '<g%s><rect x="80" y="168" width="255" height="68" rx="22" fill="#2b1d14"/>%s%s</g>',
            $transform, $rivets, $extra,
        );

        if ($station->code === 'PC12') {
            $polleraFill = $code === 'pollera_tapada' ? '#0b0b0b' : '#3a2a1e';
            $handle .= sprintf('<rect x="322" y="158" width="28" height="110" rx="6" fill="%s"/>', $polleraFill);
        }

        return $handle;
    }

    private function blade(?string $code): string
    {
        $tip = 'Q1130,150 1150,190 Q1120,250 1040,262';

        $path = match ($code) {
            'ondulado_lomo' => $this->wavySpine().' L1050,150 '.$tip.' L340,262 Z',
            'torcido' => 'M340,150 Q695,116 1050,150 '.$tip.' Q695,228 340,262 Z',
            default => 'M340,150 L1050,150 '.$tip.' L340,262 Z',
        };

        $polish = $code === 'mal_pulido' ? '' : '<path d="M360,170 L1030,170" stroke="#ffffff" stroke-opacity="0.35" stroke-width="6"/>';

        return sprintf('<path d="%s" fill="url(#steel)" stroke="#6b7280" stroke-width="2"/>%s', $path, $polish);
    }

    private function wavySpine(): string
    {
        $points = ['M340,150'];
        for ($x = 360; $x <= 1040; $x += 20) {
            $points[] = sprintf('L%d,%.1f', $x, 150 + 7 * sin(($x - 340) / 40));
        }

        return implode(' ', $points);
    }

    /**
     * @param  array<string, mixed>  $meta
     */
    private function defectMark(DefectType $defect, array $meta): string
    {
        if (isset($meta['measured_mm'])) {
            return sprintf(
                '<text x="600" y="320" fill="#f87171" font-family="monospace" font-size="20" text-anchor="middle">%s: %.2f mm (tol. %.2f mm)</text>',
                e($defect->name), (float) $meta['measured_mm'], (float) ($meta['tolerance_mm'] ?? 0),
            );
        }

        if (! isset($meta['bbox']) || ! is_array($meta['bbox'])) {
            return '';
        }

        [$x, $y, $w, $h] = array_map('floatval', $meta['bbox']);
        $px = $x * self::WIDTH;
        $py = $y * self::HEIGHT;
        $pw = $w * self::WIDTH;
        $ph = $h * self::HEIGHT;
        $cx = $px + $pw / 2;
        $cy = $py + $ph / 2;

        return match ($defect->code) {
            'golpes' => sprintf('<ellipse cx="%.1f" cy="%.1f" rx="%.1f" ry="%.1f" fill="#4b5563" stroke="#f9fafb" stroke-opacity="0.6"/>', $cx, $cy, $pw / 3, $ph / 3),
            'poros' => $this->pores($px, $py, $pw, $ph),
            'huellas' => sprintf('<ellipse cx="%.1f" cy="%.1f" rx="%.1f" ry="%.1f" fill="#6b7280" fill-opacity="0.35"/>', $cx, $cy, $pw / 2, $ph / 2)
                .sprintf('<ellipse cx="%.1f" cy="%.1f" rx="%.1f" ry="%.1f" fill="none" stroke="#4b5563" stroke-opacity="0.5"/>', $cx, $cy, $pw / 3, $ph / 3),
            'mal_pulido', 'mal_acabado' => $this->streaks($px, $py, $pw, $ph),
            'hoja_ampollada_quemada' => sprintf('<ellipse cx="%.1f" cy="%.1f" rx="%.1f" ry="%.1f" fill="url(#burn)"/>', $cx, $cy, $pw / 1.6, $ph / 1.6),
            'oxido_hoja' => sprintf('<ellipse cx="%.1f" cy="%.1f" rx="%.1f" ry="%.1f" fill="#9a4a1c" fill-opacity="0.8"/>', $cx, $cy, $pw / 2.4, $ph / 2.6)
                .sprintf('<circle cx="%.1f" cy="%.1f" r="5" fill="#b45309"/>', $cx + $pw / 3, $cy - $ph / 4),
            default => '', // handle defects are drawn as part of the handle
        };
    }

    private function pores(float $x, float $y, float $w, float $h): string
    {
        $out = '';
        foreach ([[0.2, 0.3], [0.5, 0.2], [0.7, 0.6], [0.35, 0.7], [0.8, 0.35], [0.55, 0.5]] as [$fx, $fy]) {
            $out .= sprintf('<circle cx="%.1f" cy="%.1f" r="2.5" fill="#111827"/>', $x + $fx * $w, $y + $fy * $h);
        }

        return $out;
    }

    private function streaks(float $x, float $y, float $w, float $h): string
    {
        $out = '';
        for ($i = 0; $i < 5; $i++) {
            $out .= sprintf(
                '<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#6b7280" stroke-width="2" stroke-opacity="0.7"/>',
                $x + $i * $w / 5, $y + $h, $x + $i * $w / 5 + $w / 3, $y,
            );
        }

        return $out;
    }
}
