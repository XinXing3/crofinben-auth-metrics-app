CREATE DATABASE IF NOT EXISTS crofinben;
USE crofinben;
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) NOT NULL UNIQUE,
    password VARCHAR(255) NOT NULL,
    email VARCHAR(100) NOT NULL UNIQUE,
    phone VARCHAR(11) UNIQUE,
    role VARCHAR(20) NOT NULL DEFAULT 'user',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS leaderboards (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    description TEXT,
    creator_id INT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (creator_id) REFERENCES users (id) ON DELETE CASCADE,
    UNIQUE KEY uk_leaderboard_creator_name (creator_id, name)
);
CREATE TABLE IF NOT EXISTS task_types (
    id INT AUTO_INCREMENT PRIMARY KEY,
    task_name VARCHAR(100) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS tasks (
    id INT AUTO_INCREMENT PRIMARY KEY,
    task_type_id INT NOT NULL,
    task_name VARCHAR(100) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (task_type_id) REFERENCES task_types (id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS languages (
    id INT AUTO_INCREMENT PRIMARY KEY,
    language_name VARCHAR(50) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS datasets (
    id INT AUTO_INCREMENT PRIMARY KEY,
    dataset_name VARCHAR(100) NOT NULL,
    dataset_language_id INT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (dataset_language_id) REFERENCES languages (id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS metrics (
    id INT AUTO_INCREMENT PRIMARY KEY,
    metric_name VARCHAR(100) NOT NULL,
    metric_description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS task_dataset_configs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    task_id INT NOT NULL,
    dataset_id INT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_task_dataset (task_id, dataset_id),
    FOREIGN KEY (task_id) REFERENCES tasks (id) ON DELETE CASCADE,
    FOREIGN KEY (dataset_id) REFERENCES datasets (id) ON DELETE CASCADE
);
DROP TABLE IF EXISTS dataset_aggregation_configs;
DROP TABLE IF EXISTS dataset_metric_configs;
DROP TABLE IF EXISTS task_aggregation_configs;
CREATE TABLE IF NOT EXISTS task_dataset_metric_configs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    task_id INT NOT NULL,
    dataset_id INT NOT NULL,
    metric_id INT NOT NULL,
    metric_weight DECIMAL(10, 4),
    aggregation_method ENUM ('average', 'weighted_average', 'custom_formula') NOT NULL DEFAULT 'average',
    aggregation_formula TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_task_dataset_metric (task_id, dataset_id, metric_id),
    FOREIGN KEY (task_id) REFERENCES tasks (id) ON DELETE CASCADE,
    FOREIGN KEY (dataset_id) REFERENCES datasets (id) ON DELETE CASCADE,
    FOREIGN KEY (metric_id) REFERENCES metrics (id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS config_versions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    version_number VARCHAR(20) NOT NULL UNIQUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS llm_models (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    params VARCHAR(50) NOT NULL,
    release_date DATE,
    cost_description TEXT,
    object_oriented VARCHAR(100),
    is_open_source TINYINT(1),
    -- 不再持久化 logo_url，使用 organization 抓取并持久缓存头像地址
    organization VARCHAR(100),
    avatar_cached_url VARCHAR(512),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS import_batches (
    id INT AUTO_INCREMENT PRIMARY KEY,
    batch_no VARCHAR(50) NOT NULL UNIQUE,
    upload_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    uploader VARCHAR(50),
    file_name VARCHAR(255) NOT NULL,
    local_results_path VARCHAR(1024),
    local_json_path VARCHAR(1024),
    file_hash VARCHAR(64) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'success',
    error_msg TEXT,
    leaderboard_id INT,
    task_id INT,
    dataset_id INT,
    llm_model_id INT,
    import_mode ENUM ('json_only', 'text_only', 'combo') NOT NULL DEFAULT 'json_only',
    FOREIGN KEY (leaderboard_id) REFERENCES leaderboards (id) ON DELETE
    SET NULL,
        FOREIGN KEY (task_id) REFERENCES tasks (id) ON DELETE
    SET NULL,
        FOREIGN KEY (dataset_id) REFERENCES datasets (id) ON DELETE
    SET NULL,
        FOREIGN KEY (llm_model_id) REFERENCES llm_models (id) ON DELETE
    SET NULL
);
CREATE TABLE IF NOT EXISTS model_results (
    id INT AUTO_INCREMENT PRIMARY KEY,
    batch_id INT NOT NULL,
    model_id INT NOT NULL,
    task_id INT NOT NULL,
    dataset_id INT NOT NULL,
    metric_id INT NOT NULL,
    metric_value DOUBLE NOT NULL,
    is_aggregate BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (batch_id) REFERENCES import_batches (id) ON DELETE CASCADE,
    FOREIGN KEY (model_id) REFERENCES llm_models (id) ON DELETE CASCADE,
    FOREIGN KEY (task_id) REFERENCES tasks (id) ON DELETE CASCADE,
    FOREIGN KEY (dataset_id) REFERENCES datasets (id) ON DELETE CASCADE,
    FOREIGN KEY (metric_id) REFERENCES metrics (id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS samples (
    id INT AUTO_INCREMENT PRIMARY KEY,
    batch_id INT NOT NULL,
    doc_id VARCHAR(255) NOT NULL,
    prompt_0 TEXT,
    logit_0 TEXT,
    truth TEXT,
    raw_json JSON,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (batch_id) REFERENCES import_batches (id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS data_pool_entries (
    id INT AUTO_INCREMENT PRIMARY KEY,
    batch_id INT NOT NULL UNIQUE,
    owner_user_id INT NOT NULL,
    source_kind ENUM ('file', 'csv', 'manual') NOT NULL DEFAULT 'file',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (batch_id) REFERENCES import_batches (id) ON DELETE CASCADE,
    FOREIGN KEY (owner_user_id) REFERENCES users (id) ON DELETE CASCADE
);