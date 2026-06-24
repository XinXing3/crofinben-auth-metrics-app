INSERT IGNORE INTO users (username, password, email, phone)
VALUES
    (
        'user1',
        'scrypt:32768:8:1$ZZvPI9VgfyJqKufp$09dec5b677a0fe4add37ab097603193d9a6b57f50d41bf37846ecf13948cae80b906940a435a0b7ffe2edea2c76922311fe7a85a803083100843399ddf76c4c9',
        'user1@example.com',
        '13800000001'
    ),
    (
        'user2',
        'scrypt:32768:8:1$PycAc6FuZGFDUwEI$c5fdf8ab3e2b579306a72c786b0e5635ebb44ea3dcf0a32a73e2917fa31c753943ea9eb051095c2a6dcf6776b3d835ad2b9b2b4eed2d41194e5c9f2bb5c10241',
        'user2@example.com',
        '13800000002'
    ),
    (
        'user3',
        'scrypt:32768:8:1$hEQrgkcIQxlUH7j1$c4f827e24f132f684bc0326485ccc5e9a8ab3d366e3de2f5bf97fcc5cce7690c87f428c4bf866c6775e4a7a465cb27ac31bb0c115fea8d8405b2121ca54c590f',
        'user3@example.com',
        '13800000003'
    );

INSERT IGNORE INTO task_types (id, task_name)
VALUES
    (1, 'Classification'),
    (2, 'Generation'),
    (3, 'Reasoning');

INSERT IGNORE INTO tasks (id, task_type_id, task_name)
VALUES
    (1, 1, 'FinSA'),
    (2, 2, 'FinTS'),
    (3, 3, 'FinSP');

INSERT IGNORE INTO llm_models (id, name, params, release_date, cost_description)
VALUES
    (1, 'Baichuan-7B', '7B', NULL, NULL);

INSERT IGNORE INTO languages (id, language_name)
VALUES
    (1, 'English'),
    (2, 'Chinese'),
    (3, 'Indonesian'),
    (4, 'Malay'),
    (5, 'Filipino');

INSERT IGNORE INTO datasets (id, dataset_name, dataset_language_id)
VALUES
    (1, 'FPB', 1),
    (2, 'FE', 2),
    (3, 'Fsent', 3),
    (4, 'MayFPB', 4),
    (7, 'FilACL18', 5);

INSERT IGNORE INTO metrics (id, metric_name, metric_description)
VALUES
    (1, 'Accuracy', 'Common classification metric'),
    (
        2,
        'F1 Score',
        'Harmonic mean of precision and recall'
    ),
    (3, 'ROUGE', 'Generation quality overlap metric'),
    (4, 'BLEU', 'N-gram precision for generated text'),
    (5, 'Exact Match', 'Exact match ratio for QA'),
    (6, 'acc', 'Accuracy (short name)'),
    (7, 'f1', 'F1 score (short name)'),
    (8, 'macro_f1', 'Macro F1 score'),
    (9, 'mcc', 'Matthews correlation coefficient');

INSERT IGNORE INTO task_dataset_configs (task_id, dataset_id)
VALUES
    (1, 1),
    (1, 2),
    (1, 3),
    (1, 4),
    (3, 7);

INSERT IGNORE INTO task_dataset_metric_configs (
    task_id,
    dataset_id,
    metric_id,
    metric_weight,
    aggregation_method,
    aggregation_formula
)
VALUES
    -- FinSA + FPB (weighted_average)
    (1, 1, 1, 0.6000, 'weighted_average', NULL),
    (1, 1, 2, 0.4000, 'weighted_average', NULL),
    -- FinSA + FE (weighted_average)
    (1, 2, 1, 0.7000, 'weighted_average', NULL),
    (1, 2, 2, 0.3000, 'weighted_average', NULL),
    -- FinSA + Fsent (weighted_average)
    (1, 3, 1, 0.5000, 'weighted_average', NULL),
    (1, 3, 2, 0.5000, 'weighted_average', NULL),
    -- FinSA + MayFPB (weighted_average)
    (1, 4, 1, 0.8000, 'weighted_average', NULL),
    (1, 4, 2, 0.2000, 'weighted_average', NULL),
    -- FinSP + FilACL18 (average: 权重由系统按等权自动初始化)
    (3, 7, 6, NULL, 'average', NULL),
    (3, 7, 7, NULL, 'average', NULL),
    (3, 7, 8, NULL, 'average', NULL),
    (3, 7, 9, NULL, 'average', NULL);

INSERT IGNORE INTO config_versions (id, version_number, created_at)
VALUES
    (1, '1.0', CURRENT_TIMESTAMP),
    (2, '1.1', CURRENT_TIMESTAMP),
    (3, '1.2', CURRENT_TIMESTAMP);
