-- =============================================
-- SynBio Genetic Circuit Platform Database
-- =============================================

CREATE DATABASE IF NOT EXISTS synbio_db
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_unicode_ci;

USE synbio_db;

-- =============================================
-- Biological Parts Library
-- =============================================
DROP TABLE IF EXISTS parts;
CREATE TABLE parts (
  id              INT AUTO_INCREMENT PRIMARY KEY,
  name            VARCHAR(255)  NOT NULL UNIQUE,
  type            VARCHAR(50)   NOT NULL,
  category        VARCHAR(50)   NOT NULL,
  sequence        TEXT          NOT NULL,
  length          INT           NOT NULL,
  description     TEXT,
  gc_content      DECIMAL(5,2),
  melting_temp    DECIMAL(5,2),
  restriction_sites JSON,
  created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX idx_type (type),
  INDEX idx_category (category)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- =============================================
-- Genetic Circuit Designs
-- =============================================
DROP TABLE IF EXISTS circuit_designs;
CREATE TABLE circuit_designs (
  id              INT AUTO_INCREMENT PRIMARY KEY,
  name            VARCHAR(255)  NOT NULL,
  description     TEXT,
  author          VARCHAR(255),
  status          VARCHAR(20)   DEFAULT 'draft',
  sbml_content    LONGTEXT,
  parts_config    JSON,
  simulation_params JSON,
  created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX idx_status (status),
  INDEX idx_author (author)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- =============================================
-- Circuit Design Parts (many-to-many)
-- =============================================
DROP TABLE IF EXISTS circuit_parts;
CREATE TABLE circuit_parts (
  id              INT AUTO_INCREMENT PRIMARY KEY,
  circuit_id      INT           NOT NULL,
  part_id         INT           NOT NULL,
  position        INT           NOT NULL,
  orientation     VARCHAR(10)   DEFAULT 'forward',
  metadata        JSON,
  created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (circuit_id) REFERENCES circuit_designs(id) ON DELETE CASCADE,
  FOREIGN KEY (part_id)    REFERENCES parts(id)         ON DELETE CASCADE,
  INDEX idx_circuit (circuit_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- =============================================
-- Simulation Results
-- =============================================
DROP TABLE IF EXISTS simulation_results;
CREATE TABLE simulation_results (
  id              INT AUTO_INCREMENT PRIMARY KEY,
  circuit_id      INT           NOT NULL,
  status          VARCHAR(20)   DEFAULT 'pending',
  time_series     LONGTEXT,
  species_data    JSON,
  parameters      JSON,
  error_message   TEXT,
  started_at      TIMESTAMP NULL,
  completed_at    TIMESTAMP NULL,
  created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (circuit_id) REFERENCES circuit_designs(id) ON DELETE CASCADE,
  INDEX idx_circuit (circuit_id),
  INDEX idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- =============================================
-- Opentrons Job Queue
-- =============================================
DROP TABLE IF EXISTS opentrons_jobs;
CREATE TABLE opentrons_jobs (
  id              INT AUTO_INCREMENT PRIMARY KEY,
  circuit_id      INT           NOT NULL,
  job_name        VARCHAR(255)  NOT NULL,
  protocol_file   LONGTEXT,
  job_status      VARCHAR(20)   DEFAULT 'pending',
  robot_id        VARCHAR(255),
  submitted_at    TIMESTAMP NULL,
  completed_at    TIMESTAMP NULL,
  result_data     JSON,
  error_message   TEXT,
  created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (circuit_id) REFERENCES circuit_designs(id) ON DELETE CASCADE,
  INDEX idx_status (job_status),
  INDEX idx_robot (robot_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- =============================================
-- Enzyme Library
-- =============================================
DROP TABLE IF EXISTS enzymes;
CREATE TABLE enzymes (
  id              INT AUTO_INCREMENT PRIMARY KEY,
  name            VARCHAR(50)   NOT NULL UNIQUE,
  recognition_seq VARCHAR(20)   NOT NULL,
  cut_site        VARCHAR(20),
  methyl_sensitive BOOLEAN DEFAULT FALSE,
  heat_inactivation VARCHAR(50),
  buffer_optimal  VARCHAR(50),
  created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- =============================================
-- Sample Data: Common Biological Parts
-- =============================================
INSERT INTO parts (name, type, category, sequence, length, description, gc_content) VALUES
('BBa_J23100', 'promoter', 'constitutive',
 'TTGACAATTAATCATCGGCTCGTATAATGTGTGGAATTGTGAGCGGATAACAATTTCACACAGGAAACAGCTATGACCATGATTACGAATTC',
 91, 'Constitutive promoter, strong expression', 47.25),
('BBa_J23101', 'promoter', 'constitutive',
 'TTATGACAACTTGACGGCTACATCATTCACTTTTTCTTCACAATCGCTGTGACGGCTCTCGACGCTAACCTGGTGATGCGATTTGATTAAACTT',
 92, 'Constitutive promoter, medium expression', 48.91),
('BBa_B0034', 'rbs', 'ribosome_binding',
 'AAAGAGGAGAAA', 12, 'Strong RBS, high translation efficiency', 41.67),
('BBa_B0030', 'rbs', 'ribosome_binding',
 'AAAGGGAGGGGA', 12, 'Medium RBS', 58.33),
('BBa_E0040', 'cds', 'reporter',
 'ATGGCTAGCAAAGGAGAAGAACTTTTCACTGGAGTTGTCCCAATTCTTGTTGAATTAGATGGTGATGTTAATGGGCACAAATTTTCTGTCAGTGGAGAGGGTGAAGGTGATGCTACATACGGAAAGCTTACCCTTAAATTTATTTGCACTACTGGAAAACTACCTGTTCCATGGCCAACACTTGTCACTACTTTCTCTTATGGTGTTCAATGCTTTTCCCGTTATCCGGATCATATGAAACGGCATGACTTTTTCAAGAGTGCCATGCCCGAAGGTTATGTACAGGAAAGAACTATATTTTTCAAAGATGACGGGAACTACAAGACACGTGCTGAAGTCAAGTTTGAAGGTGATACCCTTGTTAATAGAATCGAGTTAAAAGGTATTGATTTTAAAGAAGATGGAAACATTCTCGGACACAAACTCGAGTACAACTATAACTCACACAATGTATACATCACGGCAGACAAACAAAAGAATGGAATCAAAGCTAACTTCAAAATTCGCCACAACATTGGAAGATGGTTCCGTTCAACTAGCAGACCATTATCAACAAAATACTCCAATTGGCGATGGCCCTGTCCTTTTACCAGACAACCATTACCTGTCGACACAATCTGTCCTTTCGAAAGATCCCAACGAAAAGCGTGACCACATGGTCCTTCTTGAGTTTGTAACTGCTGCTGGGATTACACATGGCATGGATGAGCTCTACAAATAA',
 720, 'EGFP fluorescent reporter protein', 36.67),
('BBa_B0015', 'terminator', 'transcriptional',
 'CCAGGCATCAAATAAAACGAAAGGCTCAGTCGAAAGACTGGGCCTTTCGTTTTATCTGTTGTTTGTCGGTGAACGCTCTCTACTAGAGTCACACTGGCTCACCTTCGGGTGGGCCTTTCTGCGTTTATA',
 129, 'Strong transcriptional terminator (double terminator)', 47.29),
('BBa_B0010', 'terminator', 'transcriptional',
 'CCAGGCATCAAATAAAACGAAAGGCTCAGTCGAAAGACTGGGCCTTTCGTTTTATCTG',
 53, 'Medium transcriptional terminator', 43.40);

-- =============================================
-- Sample Data: Common Restriction Enzymes
-- =============================================
INSERT INTO enzymes (name, recognition_seq, cut_site, methyl_sensitive, heat_inactivation, buffer_optimal) VALUES
('EcoRI',   'GAATTC',     'G^AATTC',     FALSE, '65°C 20min', 'CutSmart'),
('BamHI',   'GGATCC',     'G^GATCC',     FALSE, '80°C 20min', 'CutSmart'),
('HindIII', 'AAGCTT',     'A^AGCTT',     FALSE, '65°C 20min', 'CutSmart'),
('XhoI',    'CTCGAG',     'C^TCGAG',     FALSE, '65°C 20min', 'CutSmart'),
('NcoI',    'CCATGG',     'C^CATGG',     FALSE, '80°C 20min', 'CutSmart'),
('NotI',    'GCGGCCGC',   'GC^GGCCGC',   FALSE, '80°C 20min', 'CutSmart'),
('XbaI',    'TCTAGA',     'T^CTAGA',     TRUE,  '65°C 20min', 'CutSmart'),
('SpeI',    'ACTAGT',     'A^CTAGT',     TRUE,  '80°C 20min', 'CutSmart'),
('PstI',    'CTGCAG',     'CTGCA^G',     FALSE, '80°C 20min', 'CutSmart'),
('SacI',    'GAGCTC',     'GAGCT^C',     FALSE, '65°C 20min', 'CutSmart');
