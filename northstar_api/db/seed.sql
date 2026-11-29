-- Northstar Renewal MVP: synthetic seed data. Run after schema.sql.
-- Dates are relative to CURRENT_DATE so the "due renewals" demo always works.
-- Every seeded user's password is:  Northstar@123

SET search_path TO northstar;

INSERT INTO users (id, email, full_name, role, password_hash) VALUES
 (1, 'farah.khan@northstar.test',   'Farah Khan',   'ADMIN',       'pbkdf2_sha256$200000$i64o3gO6zIXaNFI3Hk2kzw==$H/NLFjfQbAr3WNm2HlWP62ojRFlslUnY7r222r7U178='),
 (2, 'kavya.rao@northstar.test',    'Kavya Rao',    'PROCUREMENT', 'pbkdf2_sha256$200000$nkJjukOsYF6nEuvPKwxqAA==$ULAzzkmMzdJ1TyXTO/IaOHi23SZTNQjBeVQqbvXvg7U='),
 (3, 'priya.nair@northstar.test',   'Priya Nair',   'FINANCE',     'pbkdf2_sha256$200000$B0Uj2nx0YsFme0enD6Q8pw==$wzikjOTlRRWbyO0bJ3Ixq4PfBZZwNDG6AmBmpueFbnU='),
 (4, 'sanjay.mehta@northstar.test', 'Sanjay Mehta', 'LEGAL',       'pbkdf2_sha256$200000$u628u3v2Ur3ObB4QhE7DhA==$UMbvk6QW6JSLTs7myrG8alOIdNnyIenFxNsLt1QDqHk='),
 (5, 'anita.desai@northstar.test',  'Anita Desai',  'APPROVER',    'pbkdf2_sha256$200000$sN76KxsqNp9N2RdLQqmUuw==$35x12vZJ30kRUealxGhawQTBC9zfqiqX5LIAWArnFWs='),
 (6, 'rahul.verma@northstar.test',  'Rahul Verma',  'PROCUREMENT', 'pbkdf2_sha256$200000$o9jkhS17h2/KatFrPTHGZA==$dfHiTC1fg9YVYdLKXIFn7aVSu9mfQp5CMRagM1Lx37A=');

INSERT INTO suppliers (id, supplier_code, name, category) VALUES
 (1, 'SUP-001', 'Orion Security Ltd',     'Facilities'),
 (2, 'SUP-002', 'BrightClean Facilities', 'Facilities'),
 (3, 'SUP-003', 'Swift Logistics',        'Logistics'),
 (4, 'SUP-004', 'Apex IT Services',       'IT Services'),
 (5, 'SUP-005', 'Nimbus Cloud',           'IT Services');

-- approved_version_id is filled in below (deferred FK checks it at commit).
INSERT INTO contracts (id, contract_code, supplier_id, owner_id, title, category, status,
                       effective_date, expiry_date, notice_deadline) VALUES
 (1, 'CLM-101', 4, 2, 'Managed IT support',       'IT Services', 'ACTIVE', CURRENT_DATE - 1048, CURRENT_DATE + 47,  CURRENT_DATE + 17),   -- DUE
 (2, 'CLM-102', 2, 2, 'Office cleaning services', 'Facilities',  'ACTIVE', CURRENT_DATE - 340,  CURRENT_DATE + 25,  CURRENT_DATE - 5),    -- OVERDUE
 (3, 'CLM-103', 3, 6, 'Freight and warehousing',  'Logistics',   'ACTIVE', CURRENT_DATE - 280,  CURRENT_DATE + 85,  CURRENT_DATE + 25),   -- DUE (Rahul)
 (4, 'CLM-104', 5, 2, 'Cloud hosting',            'IT Services', 'ACTIVE', CURRENT_DATE - 215,  CURRENT_DATE + 150, CURRENT_DATE + 120),  -- not due yet
 (5, 'CLM-105', 1, 6, 'Site security guarding',   'Facilities',  'ACTIVE', CURRENT_DATE - 325,  CURRENT_DATE + 40,  CURRENT_DATE + 10);   -- DUE (Rahul)

-- sha256 is filled in by scripts/init_db.py after it writes the PDF files.
INSERT INTO contract_versions (id, contract_id, version_no, file_name, file_key, status) VALUES
 (10, 1, 1, 'Apex_MSA_v1.pdf',          'CLM-101/v1/Apex_MSA_v1.pdf',          'ARCHIVED'),
 (11, 1, 2, 'Apex_MSA_v2.pdf',          'CLM-101/v2/Apex_MSA_v2.pdf',          'ARCHIVED'),
 (12, 1, 3, 'Apex_MSA_v3.pdf',          'CLM-101/v3/Apex_MSA_v3.pdf',          'APPROVED'),
 (20, 2, 1, 'BrightClean_SOW_v1.pdf',   'CLM-102/v1/BrightClean_SOW_v1.pdf',   'APPROVED'),
 (30, 3, 1, 'Swift_Logistics_v1.pdf',   'CLM-103/v1/Swift_Logistics_v1.pdf',   'APPROVED'),
 (40, 4, 1, 'Nimbus_Cloud_v1.pdf',      'CLM-104/v1/Nimbus_Cloud_v1.pdf',      'APPROVED'),
 (50, 5, 1, 'Orion_Security_v1.pdf',    'CLM-105/v1/Orion_Security_v1.pdf',    'APPROVED');

UPDATE contracts SET approved_version_id = v.id
  FROM contract_versions v
 WHERE v.contract_id = contracts.id AND v.status = 'APPROVED';

-- Scope: Kavya sees 101, 102, 104. Rahul sees 103, 105.
-- Reviewers (Priya, Sanjay, Anita) see all five. Farah (ADMIN) sees none.
INSERT INTO contract_access (user_id, contract_id) VALUES
 (2, 1), (2, 2), (2, 4),
 (6, 3), (6, 5),
 (3, 1), (3, 2), (3, 3), (3, 4), (3, 5),
 (4, 1), (4, 2), (4, 3), (4, 4), (4, 5),
 (5, 1), (5, 2), (5, 3), (5, 4), (5, 5);

-- Keep serial sequences ahead of the explicit ids above.
SELECT setval('users_id_seq', (SELECT max(id) FROM users));
SELECT setval('suppliers_id_seq', (SELECT max(id) FROM suppliers));
SELECT setval('contracts_id_seq', (SELECT max(id) FROM contracts));
SELECT setval('contract_versions_id_seq', (SELECT max(id) FROM contract_versions));
