export interface User {
    id: number;
    username: string;
    email: string;
    password: string; // This should be hashed in the database
    createdAt: Date;
    updatedAt: Date;
}

export interface TaskType {
    id: number;
    taskName: string;
    taskTypeId: string;
    metricList: string[];
    metricDirection: 'maximize' | 'minimize';
    aggregationFormula: string;
    metricWeight: number[];
}

export interface TaskConfig {
    id: number;
    taskId: number;
    taskTypeId: string;
    metricList: string[];
    metricDirection: 'maximize' | 'minimize';
    aggregationFormula: string;
    metricWeight: number[];
}

export interface MetricConfig {
    id: number;
    metricName: string;
    metricDirection: 'maximize' | 'minimize';
}

export interface ConfigVersion {
    id: number;
    version: string;
    createdAt: Date;
    updatedAt: Date;
}