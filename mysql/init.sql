USE compose_lab_db;

CREATE TABLE IF NOT EXISTS tasks (

    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,

    title VARCHAR(150) NOT NULL,

    description VARCHAR(1000),

    priority ENUM('low', 'medium', 'high')
        NOT NULL DEFAULT 'medium',

    status ENUM('pending', 'processing', 'completed', 'failed')
        NOT NULL DEFAULT 'pending',

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,

    INDEX idx_task_status (status),
    INDEX idx_created_at (created_at)

);
