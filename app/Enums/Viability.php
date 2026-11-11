<?php

namespace App\Enums;

/**
 * Whether a defect can be resolved with computer vision, and how.
 */
enum Viability: string
{
    /** Resolvable from a single standard 2D photo. */
    case Cv2d = 'cv_2d';

    /** Resolvable with CV but needs a special capture (profile view, raking light, scale reference). */
    case CvSpecial = 'cv_special';

    /** Not resolvable with CV: stays with a physical instrument. */
    case Instrument = 'instrument';

    public function label(): string
    {
        return match ($this) {
            self::Cv2d => 'CV 2D',
            self::CvSpecial => 'CV con captura especial',
            self::Instrument => 'Instrumento',
        };
    }

    public function detectableByCamera(): bool
    {
        return $this !== self::Instrument;
    }
}
