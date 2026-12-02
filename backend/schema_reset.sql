-- RESET: menghapus pasarda_db lama lalu membuat ulang semuanya
DROP DATABASE IF EXISTS pasarda_db;

CREATE DATABASE IF NOT EXISTS pasarda_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE pasarda_db;

CREATE TABLE IF NOT EXISTS users (
  id INT AUTO_INCREMENT PRIMARY KEY,
  username VARCHAR(50) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  nama VARCHAR(100) NOT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS commodities (
  id INT AUTO_INCREMENT PRIMARY KEY,
  nama VARCHAR(100) NOT NULL UNIQUE,
  satuan VARCHAR(20) NOT NULL DEFAULT 'kg',
  kategori VARCHAR(50),
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS markets (
  id INT AUTO_INCREMENT PRIMARY KEY,
  nama VARCHAR(100) NOT NULL UNIQUE,
  kecamatan VARCHAR(100),
  alamat VARCHAR(255),
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS price_data (
  id INT AUTO_INCREMENT PRIMARY KEY,
  market_id INT NOT NULL,
  commodity_id INT NOT NULL,
  tahun SMALLINT NOT NULL,
  bulan TINYINT NOT NULL,
  minggu TINYINT NOT NULL,
  harga DECIMAL(12,2) NOT NULL CHECK (harga > 0),
  status ENUM('Naik','Turun','Stabil') NOT NULL DEFAULT 'Stabil',
  created_by INT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uq_pasar_komoditas_periode (market_id, commodity_id, tahun, bulan, minggu),
  KEY idx_periode (tahun, bulan, minggu),
  CHECK (bulan BETWEEN 1 AND 12),
  CHECK (minggu BETWEEN 1 AND 5),
  CONSTRAINT fk_pd_market FOREIGN KEY (market_id) REFERENCES markets(id) ON DELETE RESTRICT,
  CONSTRAINT fk_pd_commodity FOREIGN KEY (commodity_id) REFERENCES commodities(id) ON DELETE RESTRICT,
  CONSTRAINT fk_pd_user FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS sync_logs (
  id INT AUTO_INCREMENT PRIMARY KEY,
  sumber VARCHAR(50) NOT NULL,
  status VARCHAR(20) NOT NULL,
  pesan VARCHAR(255),
  jumlah_data INT DEFAULT 0,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

INSERT IGNORE INTO markets (nama, kecamatan) VALUES
 ('Pasar Sidoresmi', 'Lamongan'), ('Pasar Sidoharjo', 'Lamongan'),
 ('Pasar Agrobis Babat', 'Babat'), ('Pasar Sekaran', 'Sekaran');

INSERT IGNORE INTO commodities (nama, satuan, kategori) VALUES
 ('Beras Medium', 'kg', 'Beras'), ('Beras Premium', 'kg', 'Beras'),
 ('Gula Pasir', 'kg', 'Bahan Pokok'), ('Minyak Goreng Curah', 'liter', 'Bahan Pokok'),
 ('Daging Ayam Ras', 'kg', 'Protein'), ('Telur Ayam Ras', 'kg', 'Protein'),
 ('Cabai Merah Besar', 'kg', 'Bumbu'), ('Cabai Rawit Merah', 'kg', 'Bumbu'),
 ('Bawang Merah', 'kg', 'Bumbu'), ('Bawang Putih', 'kg', 'Bumbu');
