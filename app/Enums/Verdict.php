<?php

namespace App\Enums;

enum Verdict: string
{
    case Ok = 'ok';
    case Defect = 'defect';

    public function label(): string
    {
        return match ($this) {
            self::Ok => 'OK',
            self::Defect => 'Defecto',
        };
    }
}
