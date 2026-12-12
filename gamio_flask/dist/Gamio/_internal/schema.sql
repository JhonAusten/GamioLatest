-- Gamio database schema (MySQL / MariaDB, InnoDB, utf8mb4)
-- Run with:  python init_db.py   (or import this file in phpMyAdmin)

CREATE TABLE IF NOT EXISTS teachers (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    username      VARCHAR(150) NOT NULL UNIQUE,
    email         VARCHAR(254) NOT NULL DEFAULT '',
    password_hash VARCHAR(255) NOT NULL,
    first_name    VARCHAR(150) NOT NULL DEFAULT '',
    last_name     VARCHAR(150) NOT NULL DEFAULT '',
    class_name    VARCHAR(120) NOT NULL DEFAULT '',
    pref_questions INT NOT NULL DEFAULT 15,
    pref_seconds   INT NOT NULL DEFAULT 15,
    pref_per_turn  INT NOT NULL DEFAULT 1,
    created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_teachers_email (email)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- One-time codes for signup verification and password reset (stored hashed, with expiry)
CREATE TABLE IF NOT EXISTS otp_codes (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    purpose    VARCHAR(20)  NOT NULL,
    email      VARCHAR(254) NOT NULL,
    payload    TEXT NULL,
    code_hash  VARCHAR(64)  NOT NULL,
    attempts   INT NOT NULL DEFAULT 0,
    expires_at DATETIME NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS school_classes (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    teacher_id INT NOT NULL,
    grade      VARCHAR(20) NOT NULL,
    section    VARCHAR(80) NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_class (teacher_id, grade, section),
    CONSTRAINT fk_class_teacher FOREIGN KEY (teacher_id) REFERENCES teachers(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS students (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    teacher_id INT NOT NULL,
    class_id   INT NULL,
    name       VARCHAR(120) NOT NULL,
    grade      VARCHAR(20)  NOT NULL,
    gender     VARCHAR(10)  NOT NULL,
    face_image VARCHAR(50)  NOT NULL DEFAULT '',
    color_name VARCHAR(20)  NOT NULL,
    color_hex  VARCHAR(7)   NOT NULL,
    points     INT UNSIGNED NOT NULL DEFAULT 0,
    badges     INT UNSIGNED NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_students_teacher (teacher_id),
    CONSTRAINT fk_student_teacher FOREIGN KEY (teacher_id) REFERENCES teachers(id) ON DELETE CASCADE,
    CONSTRAINT fk_student_class   FOREIGN KEY (class_id)   REFERENCES school_classes(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS quizzes (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    teacher_id      INT NOT NULL,
    title           VARCHAR(150) NOT NULL,
    subject         VARCHAR(80)  NOT NULL DEFAULT 'New',
    level_group     VARCHAR(20)  NOT NULL,
    source_filename VARCHAR(255) NOT NULL DEFAULT '',
    source_file     VARCHAR(255) NULL,
    seconds_per_question INT NOT NULL DEFAULT 15,
    is_published    TINYINT(1)   NOT NULL DEFAULT 0,
    created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_quizzes_teacher (teacher_id),
    CONSTRAINT fk_quiz_teacher FOREIGN KEY (teacher_id) REFERENCES teachers(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS questions (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    quiz_id    INT NOT NULL,
    text       TEXT NOT NULL,
    sort_order INT NOT NULL DEFAULT 0,
    INDEX idx_questions_quiz (quiz_id),
    CONSTRAINT fk_question_quiz FOREIGN KEY (quiz_id) REFERENCES quizzes(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS answer_options (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    question_id INT NOT NULL,
    text        VARCHAR(255) NOT NULL,
    is_correct  TINYINT(1)   NOT NULL DEFAULT 0,
    sort_order  INT NOT NULL DEFAULT 0,
    INDEX idx_options_question (question_id),
    CONSTRAINT fk_option_question FOREIGN KEY (question_id) REFERENCES questions(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS quiz_attempts (
    id        INT AUTO_INCREMENT PRIMARY KEY,
    quiz_id   INT NOT NULL,
    student_id INT NOT NULL,
    score     INT UNSIGNED NOT NULL COMMENT 'Percentage score, 0-100',
    played_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_attempts_student (student_id),
    INDEX idx_attempts_quiz (quiz_id),
    CONSTRAINT fk_attempt_quiz    FOREIGN KEY (quiz_id)    REFERENCES quizzes(id)  ON DELETE CASCADE,
    CONSTRAINT fk_attempt_student FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS game_sessions (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    teacher_id INT NOT NULL,
    quiz_id    INT NOT NULL,
    code       VARCHAR(8) NOT NULL UNIQUE,
    is_active  TINYINT(1) NOT NULL DEFAULT 1,
    questions_per_turn INT NOT NULL DEFAULT 1,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ended_at   DATETIME NULL,
    CONSTRAINT fk_session_teacher FOREIGN KEY (teacher_id) REFERENCES teachers(id) ON DELETE CASCADE,
    CONSTRAINT fk_session_quiz    FOREIGN KEY (quiz_id)    REFERENCES quizzes(id)  ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS session_students (
    session_id INT NOT NULL,
    student_id INT NOT NULL,
    PRIMARY KEY (session_id, student_id),
    CONSTRAINT fk_ss_session FOREIGN KEY (session_id) REFERENCES game_sessions(id) ON DELETE CASCADE,
    CONSTRAINT fk_ss_student FOREIGN KEY (student_id) REFERENCES students(id)      ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
