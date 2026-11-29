export type Verdict = 'ok' | 'defect';

export type Viability = 'cv_2d' | 'cv_special' | 'instrument';

export type StationSummary = {
    id: number;
    code: string;
    name: string;
    implemented: boolean;
};

export type DefectTypeSummary = {
    id: number;
    code: string;
    name: string;
    viability: Viability;
    viabilityLabel: string;
    mlTask: string | null;
    capture: string | null;
    stations?: string[];
};

export type StationInfo = StationSummary & {
    description: string | null;
    defectTypes: DefectTypeSummary[];
};

export type InspectionMeta = {
    bbox?: [number, number, number, number];
    measured_mm?: number;
    tolerance_mm?: number;
    anomaly_score?: number;
    // Real inference service (mode b)
    mode?: 'a' | 'b' | 'c';
    detections?: {
        bbox: [number, number, number, number]; // normalised 0..1
        bbox_px: [number, number, number, number];
        score: number;
    }[];
    threshold?: number;
    data_version?: string;
    image_size?: [number, number];
};

export type InspectionCard = {
    id: number;
    uuid: string;
    station: StationSummary;
    verdict: Verdict;
    verdictLabel: string;
    defectType: DefectTypeSummary | null;
    confidence: number;
    imageUrl: string | null;
    modelName: string | null;
    modelVersion: string | null;
    latencyMs: number | null;
    source: 'camera' | 'manual' | 'simulator';
    deviceId: string | null;
    meta: InspectionMeta | null;
    capturedAt: string;
};

export type StationDaySummary = {
    station: StationSummary;
    today: {
        total: number;
        defects: number;
        defectRate: number;
        topDefect: string | null;
    };
    latest: InspectionCard | null;
};

export type Paginated<T> = {
    data: T[];
    current_page: number;
    last_page: number;
    total: number;
    from: number | null;
    to: number | null;
    prev_page_url: string | null;
    next_page_url: string | null;
};
