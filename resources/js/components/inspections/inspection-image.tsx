import { ImageOff } from 'lucide-react';
import { cn } from '@/lib/utils';
import type { InspectionCard } from '@/types/inspections';

/**
 * Inspection photo with the defect bounding box drawn on top (normalized
 * coordinates, so it scales with the image).
 */
export function InspectionImage({
    inspection,
    className,
    showBox = true,
}: {
    inspection: InspectionCard;
    className?: string;
    showBox?: boolean;
}) {
    if (!inspection.imageUrl) {
        return (
            <div
                className={cn(
                    'flex aspect-[3/1] items-center justify-center rounded-lg bg-muted text-sm text-muted-foreground',
                    className,
                )}
            >
                <ImageOff className="mr-2 size-4" /> Imagen depurada por
                retención
            </div>
        );
    }

    // Real service (mode b): several boxes, no class. Mock: one box with class.
    const boxes =
        inspection.meta?.detections?.map((d) => ({
            bbox: d.bbox,
            label: `Anomalía ${Math.round(d.score * 100)}%`,
        })) ??
        (inspection.meta?.bbox
            ? [
                  {
                      bbox: inspection.meta.bbox,
                      label: inspection.defectType?.name ?? 'Anomalía',
                  },
              ]
            : []);

    return (
        <div
            className={cn(
                'relative overflow-hidden rounded-lg bg-black',
                className,
            )}
        >
            <img
                src={inspection.imageUrl}
                alt={`Inspección ${inspection.station.code} ${inspection.capturedAt}`}
                className="block h-auto w-full"
                loading="lazy"
            />
            {showBox &&
                inspection.verdict === 'defect' &&
                boxes.map(({ bbox, label }, i) => (
                    <div
                        key={i}
                        className="pointer-events-none absolute rounded-sm border-2 border-red-500 shadow-[0_0_0_1px_rgba(0,0,0,0.6)]"
                        style={{
                            left: `${bbox[0] * 100}%`,
                            top: `${bbox[1] * 100}%`,
                            width: `${bbox[2] * 100}%`,
                            height: `${bbox[3] * 100}%`,
                        }}
                    >
                        <span className="absolute -top-5 left-0 rounded-sm bg-red-600 px-1 text-[10px] font-medium whitespace-nowrap text-white">
                            {label}
                        </span>
                    </div>
                ))}
        </div>
    );
}
