-- ServiceHub CRM Database Schema
-- Database: servicehub

CREATE DATABASE IF NOT EXISTS servicehub;
USE servicehub;

-- Users Table
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(100) NOT NULL UNIQUE,
    phone VARCHAR(20) NOT NULL,
    password VARCHAR(255) NOT NULL,
    role ENUM('user', 'admin') DEFAULT 'user',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Admins Table
CREATE TABLE IF NOT EXISTS admins (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(100) NOT NULL UNIQUE,
    password VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Complaint Categories Table
CREATE TABLE IF NOT EXISTS complaint_categories (
    id INT AUTO_INCREMENT PRIMARY KEY,
    category_name VARCHAR(100) NOT NULL UNIQUE,
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Complaints Table
CREATE TABLE IF NOT EXISTS complaints (
    id INT AUTO_INCREMENT PRIMARY KEY,
    ticket_number VARCHAR(20) NOT NULL UNIQUE,
    user_id INT NOT NULL,
    company VARCHAR(100) DEFAULT 'LearnSphere',
    category_id INT DEFAULT NULL,
    complaint_category VARCHAR(100) DEFAULT NULL,
    subject VARCHAR(255) NOT NULL,
    description TEXT NOT NULL,
    attachment VARCHAR(255) DEFAULT NULL,
    status ENUM('Pending', 'In Progress', 'Resolved', 'Rejected') DEFAULT 'Pending',
    priority VARCHAR(20) DEFAULT 'Medium',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Contact Messages Table
CREATE TABLE IF NOT EXISTS contact_messages (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(100) NOT NULL,
    subject VARCHAR(255) DEFAULT NULL,
    message TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Complaint Status History Table
CREATE TABLE IF NOT EXISTS complaint_status_history (
    id INT AUTO_INCREMENT PRIMARY KEY,
    complaint_id INT NOT NULL,
    status VARCHAR(50) NOT NULL,
    remarks TEXT,
    updated_by INT DEFAULT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (complaint_id) REFERENCES complaints(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Insert Default Complaint Categories (5 LearnSphere + 5 Maison Fleur)
INSERT IGNORE INTO complaint_categories (id, category_name, description) VALUES
(1, 'Login & Account Issue', 'LearnSphere: Problems with login, password, or account access.'),
(2, 'Course Access Issue', 'LearnSphere: An enrolled course is not appearing or cannot be accessed.'),
(3, 'Quiz & Assignment Issue', 'LearnSphere: Problems with quizzes, assignments, submission, or results.'),
(4, 'Certificate Issue', 'LearnSphere: Certificate is not generating, downloading, or displaying correctly.'),
(5, 'Technical Issue', 'LearnSphere: General technical problems with the platform.'),
(6, 'Order Issue', 'Maison Fleur: Problems placing an order or incorrect order details.'),
(7, 'Delivery Delay', 'Maison Fleur: The flower order has not been delivered within the expected time.'),
(8, 'Damaged/Wilted Flowers', 'Maison Fleur: Flowers were delivered damaged, wilted, or in poor condition.'),
(9, 'Payment Issue', 'Maison Fleur: Payment failed or payment status was not updated correctly.'),
(10, 'Refund/Replacement Request', 'Maison Fleur: Customer wants a refund or replacement for their order.');

-- Insert Initial Admin Account in admins table (username: admin, password: admin123 hashed)
INSERT IGNORE INTO admins (username, password) VALUES
('admin', 'scrypt:32768:8:1$17BfWf8hS5cO6E1p$7201c13d789069d31ecf042e61df3e0473a2ce0839f28f090c2fb75a13ae8b0e77d07945d8aa7e30d70314488344e458ef183cfaecae7cf6ebca380e2eb426e8');

-- Insert Initial Admin Account in users table (email: areebahsange28@gmail.com, password: admin123 hashed)
INSERT IGNORE INTO users (id, name, email, phone, password, role) VALUES
(1, 'Administrator', 'areebahsange28@gmail.com', '+1 800 555 0199', 'scrypt:32768:8:1$17BfWf8hS5cO6E1p$7201c13d789069d31ecf042e61df3e0473a2ce0839f28f090c2fb75a13ae8b0e77d07945d8aa7e30d70314488344e458ef183cfaecae7cf6ebca380e2eb426e8', 'admin');
