-- =====================================================================
-- UniLink - Demo veri seti
-- Tum kullanicilarin parolasi: Demo1234!
-- Yeniden calistirilabilir: once demo satirlarini siler, sonra ekler.
-- =====================================================================

-- ---------------------------------------------------------------------
-- 0) Onceki demo verisini temizle (yabanci anahtar sirasina gore)
-- ---------------------------------------------------------------------
DELETE FROM saved_postings
WHERE user_id IN (SELECT id FROM users WHERE email LIKE '%@ogrenci.edu.tr');

DELETE FROM application_roles
WHERE application_id IN (
    SELECT a.id FROM applications a
                         JOIN users u ON u.id = a.applicant_id
    WHERE u.email LIKE '%@ogrenci.edu.tr');

DELETE FROM applications
WHERE applicant_id IN (SELECT id FROM users WHERE email LIKE '%@ogrenci.edu.tr');

DELETE FROM posting_technologies
WHERE posting_id IN (
    SELECT p.id FROM postings p
                         JOIN users u ON u.id = p.owner_id
    WHERE u.email LIKE '%@ogrenci.edu.tr');

DELETE FROM posting_roles
WHERE posting_id IN (
    SELECT p.id FROM postings p
                         JOIN users u ON u.id = p.owner_id
    WHERE u.email LIKE '%@ogrenci.edu.tr');

DELETE FROM postings
WHERE owner_id IN (SELECT id FROM users WHERE email LIKE '%@ogrenci.edu.tr');

DELETE FROM profile_technologies
WHERE profile_id IN (SELECT id FROM users WHERE email LIKE '%@ogrenci.edu.tr');

DELETE FROM users
WHERE email LIKE '%@ogrenci.edu.tr' OR email = 'admin@unilink.local';


-- ---------------------------------------------------------------------
-- 1) Kullanicilar  (parola: Demo1234!)
-- ---------------------------------------------------------------------
INSERT INTO users (id, email, password_hash, role, email_verified) VALUES
                                                                       ('a0000000-0000-4000-8000-000000000001', 'ayse@ogrenci.edu.tr',   '$2a$10$c1aLywAElEO0DNhaJPfGdeCOi74swtQB7DtKflSRpuc800GIFPXAC', 'USER',  true),
                                                                       ('a0000000-0000-4000-8000-000000000002', 'mehmet@ogrenci.edu.tr', '$2a$10$c1aLywAElEO0DNhaJPfGdeCOi74swtQB7DtKflSRpuc800GIFPXAC', 'USER',  true),
                                                                       ('a0000000-0000-4000-8000-000000000003', 'zeynep@ogrenci.edu.tr', '$2a$10$c1aLywAElEO0DNhaJPfGdeCOi74swtQB7DtKflSRpuc800GIFPXAC', 'USER',  true),
                                                                       ('a0000000-0000-4000-8000-000000000004', 'can@ogrenci.edu.tr',    '$2a$10$c1aLywAElEO0DNhaJPfGdeCOi74swtQB7DtKflSRpuc800GIFPXAC', 'USER',  true),
                                                                       ('a0000000-0000-4000-8000-000000000005', 'elif@ogrenci.edu.tr',   '$2a$10$c1aLywAElEO0DNhaJPfGdeCOi74swtQB7DtKflSRpuc800GIFPXAC', 'USER',  true),
                                                                       ('a0000000-0000-4000-8000-000000000006', 'burak@ogrenci.edu.tr',  '$2a$10$c1aLywAElEO0DNhaJPfGdeCOi74swtQB7DtKflSRpuc800GIFPXAC', 'USER',  true),
                                                                       ('a0000000-0000-4000-8000-00000000000a', 'admin@unilink.local',   '$2a$10$c1aLywAElEO0DNhaJPfGdeCOi74swtQB7DtKflSRpuc800GIFPXAC', 'ADMIN', true);


-- ---------------------------------------------------------------------
-- 2) Profiller  (universite / bolum cesitliligi filtreleme demosu icin)
-- ---------------------------------------------------------------------
INSERT INTO profiles (user_id, full_name, university, department, bio, github_url) VALUES
                                                                                       ('a0000000-0000-4000-8000-000000000001', 'Ayşe Yılmaz',  'İstanbul Teknik Üniversitesi',            'Bilgisayar Mühendisliği',
                                                                                        'Mobil ve backend tarafında çalışıyorum. Kampüs projelerinde ekip kurmayı seviyorum.', 'https://github.com/ayseyilmaz'),
                                                                                       ('a0000000-0000-4000-8000-000000000002', 'Mehmet Demir', 'Boğaziçi Üniversitesi',                   'Elektrik-Elektronik Mühendisliği',
                                                                                        'Gömülü sistemler ve insansız hava araçları üzerine çalışıyorum.', 'https://github.com/mehmetdemir'),
                                                                                       ('a0000000-0000-4000-8000-000000000003', 'Zeynep Kaya',  'Orta Doğu Teknik Üniversitesi',           'Endüstri Mühendisliği',
                                                                                        'Veri analizi ve süreç optimizasyonu ilgi alanım.', NULL),
                                                                                       ('a0000000-0000-4000-8000-000000000004', 'Can Öztürk',   'Fatih Sultan Mehmet Vakıf Üniversitesi',  'Bilgisayar Mühendisliği',
                                                                                        'Görüntü işleme ve yapay zekâ projeleri geliştiriyorum.', 'https://github.com/canozturk'),
                                                                                       ('a0000000-0000-4000-8000-000000000005', 'Elif Şahin',   'Yıldız Teknik Üniversitesi',              'Makine Mühendisliği',
                                                                                        'Elektrikli araç tasarımı ve CAD modelleme.', NULL),
                                                                                       ('a0000000-0000-4000-8000-000000000006', 'Burak Aydın',  'Marmara Üniversitesi',                    'İşletme',
                                                                                        'Girişimcilik ve ürün pazarlama tarafındayım.', NULL),
                                                                                       ('a0000000-0000-4000-8000-00000000000a', 'Sistem Yöneticisi', 'UniLink',                            'Yönetim',
                                                                                        NULL, NULL);


-- ---------------------------------------------------------------------
-- 3) Profil teknolojileri
--    Isimler V2 migration'indaki teknoloji listesine gore eslesir;
--    eslesmeyen isim sessizce atlanir (INSERT ... SELECT).
-- ---------------------------------------------------------------------
INSERT INTO profile_technologies (profile_id, technology_id)
SELECT 'a0000000-0000-4000-8000-000000000001', id FROM technologies
WHERE name IN ('Java', 'Spring Boot', 'PostgreSQL', 'Kotlin');

INSERT INTO profile_technologies (profile_id, technology_id)
SELECT 'a0000000-0000-4000-8000-000000000002', id FROM technologies
WHERE name IN ('C', 'C++', 'Python', 'Arduino');

INSERT INTO profile_technologies (profile_id, technology_id)
SELECT 'a0000000-0000-4000-8000-000000000003', id FROM technologies
WHERE name IN ('Python', 'R', 'SQL', 'Excel');

INSERT INTO profile_technologies (profile_id, technology_id)
SELECT 'a0000000-0000-4000-8000-000000000004', id FROM technologies
WHERE name IN ('Python', 'TensorFlow', 'OpenCV', 'Docker');

INSERT INTO profile_technologies (profile_id, technology_id)
SELECT 'a0000000-0000-4000-8000-000000000005', id FROM technologies
WHERE name IN ('MATLAB', 'SolidWorks', 'Python');

INSERT INTO profile_technologies (profile_id, technology_id)
SELECT 'a0000000-0000-4000-8000-000000000006', id FROM technologies
WHERE name IN ('Figma', 'SQL');


-- ---------------------------------------------------------------------
-- 4) Ilanlar  (5 proje, 3 yarisma, 3 girisim)
-- ---------------------------------------------------------------------
INSERT INTO postings (id, owner_id, type, title, description, organization_name, stage, benefits_note, status, deadline, created_at) VALUES

-- Ayse (ITU, Bilgisayar)
('b0000000-0000-4000-8000-000000000001', 'a0000000-0000-4000-8000-000000000001', 'PROJECT',
 'Kampüs içi yol bulma uygulaması',
 'Üniversite kampüsünde bina ve derslik bazında yol tarifi veren bir mobil uygulama geliştiriyoruz. Harita verisi ve kat planları hazır; mobil arayüz ve backend servisleri için ekip arkadaşı arıyoruz.',
 NULL, NULL, 'Portfolyo projesi, açık kaynak olarak yayınlanacak', 'OPEN', now() + interval '45 days', now() - interval '2 days'),

('b0000000-0000-4000-8000-000000000002', 'a0000000-0000-4000-8000-000000000001', 'PROJECT',
 'Açık kaynak ders programı oluşturucu',
 'Öğrencilerin ders seçimlerine göre çakışmasız program üreten bir web uygulaması. Algoritma tarafı bitti, arayüz ve kullanıcı deneyimi üzerine çalışacak arkadaşlar arıyoruz.',
 NULL, NULL, 'Açık kaynak katkı, GitHub profilinde görünür', 'OPEN', now() + interval '30 days', now() - interval '9 days'),

-- Mehmet (Bogazici, EEM)
('b0000000-0000-4000-8000-000000000003', 'a0000000-0000-4000-8000-000000000002', 'COMPETITION',
 'TEKNOFEST insansız hava aracı takımı',
 'TEKNOFEST sabit kanat kategorisi için takım kuruyoruz. Uçuş kontrol yazılımı ve güç elektroniği konularında çalışacak arkadaşlara ihtiyaç var. Atölye ve malzeme desteği üniversiteden sağlanıyor.',
 'TEKNOFEST', NULL, 'Yarışma masrafları karşılanıyor, dereceye girilirse ödül paylaşımı', 'OPEN', now() + interval '60 days', now() - interval '1 day'),

('b0000000-0000-4000-8000-000000000004', 'a0000000-0000-4000-8000-000000000002', 'PROJECT',
 'Akıllı sera otomasyon sistemi',
 'Sıcaklık, nem ve toprak nemi sensörlerinden veri toplayıp sulama ve havalandırmayı otomatik yöneten bir sistem. Donanım prototipi hazır, yazılım tarafında destek arıyoruz.',
 NULL, NULL, 'Bitirme projesi olarak da değerlendirilebilir', 'OPEN', now() + interval '50 days', now() - interval '14 days'),

-- Zeynep (ODTU, Endustri)
('b0000000-0000-4000-8000-000000000005', 'a0000000-0000-4000-8000-000000000003', 'COMPETITION',
 'Üretim optimizasyonu vaka yarışması',
 'Endüstri mühendisliği öğrencilerine yönelik vaka yarışmasına katılacak üç kişilik takım oluşturuyoruz. Veri analizi ve sunum tarafında güçlü arkadaşlar arıyoruz.',
 'Endüstri Zirvesi', NULL, 'Finalistlere staj görüşmesi hakkı', 'OPEN', now() + interval '21 days', now() - interval '4 days'),

('b0000000-0000-4000-8000-000000000006', 'a0000000-0000-4000-8000-000000000003', 'STARTUP',
 'Tedarik zinciri takip platformu',
 'Küçük üretici firmalar için sade bir tedarik takip platformu kuruyoruz. Prototip çalışıyor, ilk müşteri görüşmeleri başladı. Teknik tarafta kurucu ortak arıyoruz.',
 NULL, 'PROTOTYPE', 'Kurucu ortaklık, hisse görüşülecek', 'OPEN', now() + interval '90 days', now() - interval '20 days'),

-- Can (FSMVU, Bilgisayar)  --> kontenjan senaryosu bu ilanda
('b0000000-0000-4000-8000-000000000007', 'a0000000-0000-4000-8000-000000000004', 'STARTUP',
 'Öğrenciler için ikinci el kitap pazarı',
 'Kampüs içi ikinci el ders kitabı alışverişini kolaylaştıran bir platform fikri. Henüz fikir aşamasında, birlikte sıfırdan kuracak ekip arıyoruz.',
 NULL, 'IDEA', 'Eşit ortaklık', 'OPEN', now() + interval '75 days', now() - interval '6 days'),

('b0000000-0000-4000-8000-000000000008', 'a0000000-0000-4000-8000-000000000004', 'PROJECT',
 'Görüntü işleme ile plaka tanıma sistemi',
 'Otopark giriş çıkışlarında plaka tanıma yapan bir sistem geliştiriyoruz. Veri seti toplandı, model eğitimi için yapay zekâ tarafında çalışacak bir kişiye ve backend tarafında bir kişiye ihtiyaç var.',
 NULL, NULL, 'Bitirme projesi, makale çıkarma hedefi var', 'OPEN', now() + interval '40 days', now() - interval '3 days'),

-- Elif (YTU, Makine)
('b0000000-0000-4000-8000-000000000009', 'a0000000-0000-4000-8000-000000000005', 'PROJECT',
 'Elektrikli araç şasi tasarımı',
 'Hafif elektrikli araç için kompozit şasi tasarımı üzerine çalışıyoruz. CAD modelleme ve sonlu elemanlar analizi konusunda deneyimli arkadaşlar arıyoruz.',
 NULL, NULL, 'Laboratuvar erişimi ve danışman desteği', 'OPEN', now() + interval '55 days', now() - interval '11 days'),

('b0000000-0000-4000-8000-00000000000a', 'a0000000-0000-4000-8000-000000000005', 'COMPETITION',
 'Efficiency Challenge elektrikli araç yarışması',
 'TÜBİTAK Efficiency Challenge için takımımızı genişletiyoruz. Mekanik tasarım ve batarya yönetimi konularında çalışacak arkadaşlar arıyoruz.',
 'TÜBİTAK', NULL, 'Takım forması, seyahat ve konaklama karşılanıyor', 'OPEN', now() + interval '70 days', now() - interval '16 days'),

-- Burak (Marmara, Isletme)
('b0000000-0000-4000-8000-00000000000b', 'a0000000-0000-4000-8000-000000000006', 'STARTUP',
 'Üniversite etkinlik biletleme platformu',
 'Öğrenci kulüplerinin etkinliklerini tek yerden duyurduğu ve bilet sattığı bir platform. Ürün yayında, ilk kulüpler kullanmaya başladı. Büyüme tarafında destek arıyoruz.',
 NULL, 'PRODUCT', 'Gelir paylaşımı', 'OPEN', now() + interval '35 days', now() - interval '25 days');


-- ---------------------------------------------------------------------
-- 5) Roller
-- ---------------------------------------------------------------------
INSERT INTO posting_roles (id, posting_id, role, required_count) VALUES
-- P1 Kampus yol bulma
('c0000000-0000-4000-8000-000000000001', 'b0000000-0000-4000-8000-000000000001', 'Mobil Geliştirici',     2),
('c0000000-0000-4000-8000-000000000002', 'b0000000-0000-4000-8000-000000000001', 'Backend Geliştirici',   1),
-- P2 Ders programi
('c0000000-0000-4000-8000-000000000003', 'b0000000-0000-4000-8000-000000000002', 'Frontend Geliştirici',  2),
('c0000000-0000-4000-8000-000000000004', 'b0000000-0000-4000-8000-000000000002', 'UI/UX Tasarımcı',       1),
-- P3 TEKNOFEST IHA
('c0000000-0000-4000-8000-000000000005', 'b0000000-0000-4000-8000-000000000003', 'Gömülü Yazılım',        2),
('c0000000-0000-4000-8000-000000000006', 'b0000000-0000-4000-8000-000000000003', 'Elektronik Tasarım',    2),
('c0000000-0000-4000-8000-000000000007', 'b0000000-0000-4000-8000-000000000003', 'Mekanik Tasarım',       1),
-- P4 Akilli sera
('c0000000-0000-4000-8000-000000000008', 'b0000000-0000-4000-8000-000000000004', 'Gömülü Yazılım',        1),
('c0000000-0000-4000-8000-000000000009', 'b0000000-0000-4000-8000-000000000004', 'Backend Geliştirici',   1),
-- P5 Uretim optimizasyonu
('c0000000-0000-4000-8000-00000000000a', 'b0000000-0000-4000-8000-000000000005', 'Veri Analisti',         2),
('c0000000-0000-4000-8000-00000000000b', 'b0000000-0000-4000-8000-000000000005', 'Sunum Sorumlusu',       1),
-- P6 Tedarik zinciri
('c0000000-0000-4000-8000-00000000000c', 'b0000000-0000-4000-8000-000000000006', 'Backend Geliştirici',   1),
('c0000000-0000-4000-8000-00000000000d', 'b0000000-0000-4000-8000-000000000006', 'Veri Bilimci',          1),
-- P7 Ikinci el kitap
('c0000000-0000-4000-8000-00000000000e', 'b0000000-0000-4000-8000-000000000007', 'Frontend Geliştirici',  2),
('c0000000-0000-4000-8000-00000000000f', 'b0000000-0000-4000-8000-000000000007', 'Backend Geliştirici',   1),
('c0000000-0000-4000-8000-000000000010', 'b0000000-0000-4000-8000-000000000007', 'Pazarlama',             1),
-- P8 Plaka tanima  --> KONTENJAN SENARYOSU: 1 kisilik role 2 basvuru var
('c0000000-0000-4000-8000-000000000011', 'b0000000-0000-4000-8000-000000000008', 'Yapay Zekâ Geliştirici', 1),
('c0000000-0000-4000-8000-000000000012', 'b0000000-0000-4000-8000-000000000008', 'Backend Geliştirici',    1),
-- P9 Sasi tasarimi
('c0000000-0000-4000-8000-000000000013', 'b0000000-0000-4000-8000-000000000009', 'CAD Tasarımcı',         2),
('c0000000-0000-4000-8000-000000000014', 'b0000000-0000-4000-8000-000000000009', 'Simülasyon Uzmanı',     1),
-- P10 Efficiency Challenge
('c0000000-0000-4000-8000-000000000015', 'b0000000-0000-4000-8000-00000000000a', 'Mekanik Tasarım',       3),
('c0000000-0000-4000-8000-000000000016', 'b0000000-0000-4000-8000-00000000000a', 'Batarya Yönetimi',      1),
-- P11 Etkinlik biletleme
('c0000000-0000-4000-8000-000000000017', 'b0000000-0000-4000-8000-00000000000b', 'Mobil Geliştirici',     1),
('c0000000-0000-4000-8000-000000000018', 'b0000000-0000-4000-8000-00000000000b', 'Pazarlama',             2);


-- ---------------------------------------------------------------------
-- 6) Ilan teknolojileri  (eslesmeyen isim sessizce atlanir)
-- ---------------------------------------------------------------------
INSERT INTO posting_technologies (posting_id, technology_id)
SELECT 'b0000000-0000-4000-8000-000000000001', id FROM technologies WHERE name IN ('Kotlin', 'Java', 'Spring Boot');

INSERT INTO posting_technologies (posting_id, technology_id)
SELECT 'b0000000-0000-4000-8000-000000000002', id FROM technologies WHERE name IN ('React', 'TypeScript', 'Figma');

INSERT INTO posting_technologies (posting_id, technology_id)
SELECT 'b0000000-0000-4000-8000-000000000003', id FROM technologies WHERE name IN ('C', 'C++', 'Python');

INSERT INTO posting_technologies (posting_id, technology_id)
SELECT 'b0000000-0000-4000-8000-000000000004', id FROM technologies WHERE name IN ('Arduino', 'Python', 'Spring Boot');

INSERT INTO posting_technologies (posting_id, technology_id)
SELECT 'b0000000-0000-4000-8000-000000000005', id FROM technologies WHERE name IN ('Python', 'R', 'Excel');

INSERT INTO posting_technologies (posting_id, technology_id)
SELECT 'b0000000-0000-4000-8000-000000000006', id FROM technologies WHERE name IN ('Java', 'Spring Boot', 'PostgreSQL');

INSERT INTO posting_technologies (posting_id, technology_id)
SELECT 'b0000000-0000-4000-8000-000000000007', id FROM technologies WHERE name IN ('React', 'Node.js', 'TypeScript');

INSERT INTO posting_technologies (posting_id, technology_id)
SELECT 'b0000000-0000-4000-8000-000000000008', id FROM technologies WHERE name IN ('Python', 'TensorFlow', 'OpenCV');

INSERT INTO posting_technologies (posting_id, technology_id)
SELECT 'b0000000-0000-4000-8000-000000000009', id FROM technologies WHERE name IN ('SolidWorks', 'MATLAB');

INSERT INTO posting_technologies (posting_id, technology_id)
SELECT 'b0000000-0000-4000-8000-00000000000a', id FROM technologies WHERE name IN ('MATLAB', 'C');

INSERT INTO posting_technologies (posting_id, technology_id)
SELECT 'b0000000-0000-4000-8000-00000000000b', id FROM technologies WHERE name IN ('React Native', 'Node.js', 'Figma');


-- ---------------------------------------------------------------------
-- 7) Basvurular  (hepsi PENDING - kabul/red demoda canli yapilacak)
-- ---------------------------------------------------------------------
INSERT INTO applications (id, posting_id, applicant_id, status, message, created_at) VALUES
-- Ayse'nin P1 ilanina 3 basvuru  --> gelen kutusu rozeti
('d0000000-0000-4000-8000-000000000001', 'b0000000-0000-4000-8000-000000000001', 'a0000000-0000-4000-8000-000000000004', 'PENDING',
 'Merhaba, görüntü işleme projelerinde backend tarafında çalıştım. Bu projede de backend tarafında destek olabilirim.', now() - interval '1 day'),
('d0000000-0000-4000-8000-000000000002', 'b0000000-0000-4000-8000-000000000001', 'a0000000-0000-4000-8000-000000000003', 'PENDING',
 'Mobil tarafta deneyimim sınırlı ama öğrenmeye açığım, veri tarafında da yardımcı olabilirim.', now() - interval '20 hours'),
('d0000000-0000-4000-8000-000000000003', 'b0000000-0000-4000-8000-000000000001', 'a0000000-0000-4000-8000-000000000006', 'PENDING',
 'Projenin tanıtım ve kullanıcı kazanım tarafında destek olmak isterim.', now() - interval '5 hours'),

-- Mehmet'in P3 TEKNOFEST ilanina 2 basvuru
('d0000000-0000-4000-8000-000000000004', 'b0000000-0000-4000-8000-000000000003', 'a0000000-0000-4000-8000-000000000004', 'PENDING',
 'Gömülü sistemlerde Python ve C deneyimim var, uçuş kontrol yazılımında çalışmak isterim.', now() - interval '10 hours'),
('d0000000-0000-4000-8000-000000000005', 'b0000000-0000-4000-8000-000000000003', 'a0000000-0000-4000-8000-000000000005', 'PENDING',
 'Mekanik tasarım tarafında takımda yer almak isterim.', now() - interval '3 hours'),

-- Can'in P8 plaka tanima ilanina 2 basvuru --> IKISI DE AYNI 1 KISILIK ROLE
('d0000000-0000-4000-8000-000000000006', 'b0000000-0000-4000-8000-000000000008', 'a0000000-0000-4000-8000-000000000002', 'PENDING',
 'Model eğitimi konusunda deneyimim var, veri setini genişletme konusunda da fikirlerim var.', now() - interval '2 days'),
('d0000000-0000-4000-8000-000000000007', 'b0000000-0000-4000-8000-000000000008', 'a0000000-0000-4000-8000-000000000003', 'PENDING',
 'Yapay zekâ tarafında çalışmak istiyorum, veri analizi geçmişim var.', now() - interval '1 day'),

-- Zeynep'in P5 vaka yarismasina 1 basvuru
('d0000000-0000-4000-8000-000000000008', 'b0000000-0000-4000-8000-000000000005', 'a0000000-0000-4000-8000-000000000006', 'PENDING',
 'Sunum ve iş modeli tarafında takıma katkı sağlayabilirim.', now() - interval '8 hours'),

-- Elif'in P9 sasi ilanina 1 basvuru
('d0000000-0000-4000-8000-000000000009', 'b0000000-0000-4000-8000-000000000009', 'a0000000-0000-4000-8000-000000000002', 'PENDING',
 'CAD tarafında deneyimim var, simülasyon konusunda da yardımcı olabilirim.', now() - interval '6 hours');


-- ---------------------------------------------------------------------
-- 8) Basvurulan roller
-- ---------------------------------------------------------------------
INSERT INTO application_roles (application_id, posting_role_id) VALUES
                                                                    ('d0000000-0000-4000-8000-000000000001', 'c0000000-0000-4000-8000-000000000002'),  -- Can      -> Backend
                                                                    ('d0000000-0000-4000-8000-000000000002', 'c0000000-0000-4000-8000-000000000001'),  -- Zeynep   -> Mobil
                                                                    ('d0000000-0000-4000-8000-000000000003', 'c0000000-0000-4000-8000-000000000001'),  -- Burak    -> Mobil
                                                                    ('d0000000-0000-4000-8000-000000000004', 'c0000000-0000-4000-8000-000000000005'),  -- Can      -> Gomulu
                                                                    ('d0000000-0000-4000-8000-000000000005', 'c0000000-0000-4000-8000-000000000007'),  -- Elif     -> Mekanik
                                                                    ('d0000000-0000-4000-8000-000000000006', 'c0000000-0000-4000-8000-000000000011'),  -- Mehmet   -> Yapay Zeka  (kontenjan 1)
                                                                    ('d0000000-0000-4000-8000-000000000007', 'c0000000-0000-4000-8000-000000000011'),  -- Zeynep   -> Yapay Zeka  (kontenjan 1)
                                                                    ('d0000000-0000-4000-8000-000000000008', 'c0000000-0000-4000-8000-00000000000b'),  -- Burak    -> Sunum
                                                                    ('d0000000-0000-4000-8000-000000000009', 'c0000000-0000-4000-8000-000000000013');  -- Mehmet   -> CAD


-- ---------------------------------------------------------------------
-- 9) Kaydedilen ilanlar  ("Kaydedilenler" sekmesi bos kalmasin)
-- ---------------------------------------------------------------------
INSERT INTO saved_postings (user_id, posting_id) VALUES
                                                     ('a0000000-0000-4000-8000-000000000004', 'b0000000-0000-4000-8000-000000000003'),
                                                     ('a0000000-0000-4000-8000-000000000004', 'b0000000-0000-4000-8000-000000000005'),
                                                     ('a0000000-0000-4000-8000-000000000004', 'b0000000-0000-4000-8000-000000000009');


-- ---------------------------------------------------------------------
-- 10) Dogrulama
-- ---------------------------------------------------------------------
SELECT 'kullanici'           AS tablo, count(*) AS adet FROM users            WHERE email LIKE '%@ogrenci.edu.tr' OR email = 'admin@unilink.local'
UNION ALL SELECT 'profil',            count(*) FROM profiles             WHERE user_id::text LIKE 'a0000000%'
UNION ALL SELECT 'profil_teknoloji',  count(*) FROM profile_technologies WHERE profile_id::text LIKE 'a0000000%'
UNION ALL SELECT 'ilan',              count(*) FROM postings             WHERE id::text      LIKE 'b0000000%'
UNION ALL SELECT 'rol',               count(*) FROM posting_roles        WHERE id::text      LIKE 'c0000000%'
UNION ALL SELECT 'ilan_teknoloji',    count(*) FROM posting_technologies WHERE posting_id::text LIKE 'b0000000%'
UNION ALL SELECT 'basvuru',           count(*) FROM applications         WHERE id::text      LIKE 'd0000000%'
UNION ALL SELECT 'basvuru_rolu',      count(*) FROM application_roles    WHERE application_id::text LIKE 'd0000000%'
UNION ALL SELECT 'kaydedilen',        count(*) FROM saved_postings       WHERE user_id::text LIKE 'a0000000%'
ORDER BY tablo;