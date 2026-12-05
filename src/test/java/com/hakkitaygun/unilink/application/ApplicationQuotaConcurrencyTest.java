package com.hakkitaygun.unilink.application;

import com.hakkitaygun.unilink.application.exception.RoleQuotaFullException;
import com.hakkitaygun.unilink.application.service.ApplicationService;
import com.hakkitaygun.unilink.support.TestcontainersConfig;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;

import java.sql.Timestamp;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import static org.assertj.core.api.Assertions.assertThat;

/**
 * Ayni role esszamanli gelen kabul isteklerinin kontenjani asamadigini dogrular.
 * Testin kendisi islem (transaction) icinde DEGIL: her is parcacigi kendi
 * islemini acip commit etmeli, yoksa yaris durumu olusmaz.
 */
@SpringBootTest
@Import(TestcontainersConfig.class)
@ActiveProfiles("test")
class ApplicationQuotaConcurrencyTest {

    @Autowired
    ApplicationService applicationService;

    @Autowired
    JdbcTemplate jdbc;

    private UUID ownerId;
    private UUID postingId;
    private UUID roleId;
    private final List<UUID> basvuruIdleri = new ArrayList<>();
    private final List<UUID> kullaniciIdleri = new ArrayList<>();

    @ParameterizedTest(name = "kontenjan {0}, 8 esszamanli kabul")
    @ValueSource(ints = {1, 3})
    void esszamanli_kabuller_kontenjani_asamaz(int kontenjan) throws Exception {
        int esszamanli = 8;
        kurulumYap(kontenjan, esszamanli);

        ExecutorService havuz = Executors.newFixedThreadPool(esszamanli);
        CountDownLatch basla = new CountDownLatch(1);
        List<Future<String>> isler = new ArrayList<>();

        for (UUID basvuruId : basvuruIdleri) {
            isler.add(havuz.submit(() -> {
                basla.await(); // hepsi ayni anda dalsin
                try {
                    applicationService.accept(basvuruId, ownerId, roleId);
                    return "KABUL";
                } catch (RoleQuotaFullException e) {
                    return "KONTENJAN_DOLU";
                } catch (Exception e) {
                    return "BEKLENMEYEN: " + e.getClass().getSimpleName() + " - " + e.getMessage();
                }
            }));
        }

        basla.countDown();
        havuz.shutdown();
        assertThat(havuz.awaitTermination(60, TimeUnit.SECONDS))
                .as("tum kabul istekleri 60 sn icinde bitmeli (kilitlenme yok)")
                .isTrue();

        List<String> sonuclar = new ArrayList<>();
        for (Future<String> is : isler) {
            sonuclar.add(is.get());
        }

        // Asil degismez: veritabaninda rol icin kontenjan kadar ACCEPTED olmali
        Integer veritabanindakiKabul = jdbc.queryForObject("""
                select count(*) from applications
                 where accepted_role_id = ? and status = 'ACCEPTED'
                """, Integer.class, roleId);

        assertThat(veritabanindakiKabul)
                .as("kontenjani %d olan rolde veritabanindaki kabul sayisi", kontenjan)
                .isEqualTo(kontenjan);

        assertThat(sonuclar)
                .as("beklenmeyen hata cikmamali, sonuclar: %s", sonuclar)
                .allMatch(s -> s.equals("KABUL") || s.equals("KONTENJAN_DOLU"));

        assertThat(sonuclar).filteredOn("KABUL"::equals)
                .as("basarili kabul sayisi")
                .hasSize(kontenjan);
    }

    // --- kurulum ve temizlik -------------------------------------------------

    private void kurulumYap(int kontenjan, int basvuruSayisi) {
        ownerId = kullaniciOlustur("sahip");

        postingId = UUID.randomUUID();
        jdbc.update("""
                insert into postings (id, owner_id, type, title, description, status, deadline)
                values (?, ?, 'PROJECT', 'Esszamanlilik testi ilani', 'Test ilani', 'OPEN', ?)
                """, postingId, ownerId,
                Timestamp.from(Instant.now().plus(30, ChronoUnit.DAYS)));

        roleId = UUID.randomUUID();
        jdbc.update("""
                insert into posting_roles (id, posting_id, role, required_count)
                values (?, ?, 'Backend Gelistirici', ?)
                """, roleId, postingId, kontenjan);

        for (int i = 0; i < basvuruSayisi; i++) {
            UUID basvuranId = kullaniciOlustur("basvuran" + i);
            UUID basvuruId = UUID.randomUUID();

            jdbc.update("""
                    insert into applications (id, posting_id, applicant_id, status)
                    values (?, ?, ?, 'PENDING')
                    """, basvuruId, postingId, basvuranId);
            jdbc.update("""
                    insert into application_roles (application_id, posting_role_id)
                    values (?, ?)
                    """, basvuruId, roleId);

            basvuruIdleri.add(basvuruId);
        }
    }

    private UUID kullaniciOlustur(String onEk) {
        UUID id = UUID.randomUUID();
        jdbc.update("""
                insert into users (id, email, password_hash, role, email_verified)
                values (?, ?, 'test-hash-degil-gercek-parola', 'USER', true)
                """, id, onEk + "-" + id + "@test.edu.tr");
        jdbc.update("""
                insert into profiles (user_id, full_name, university, department)
                values (?, ?, 'Test Universitesi', 'Bilgisayar Muhendisligi')
                """, id, "Test " + onEk);
        kullaniciIdleri.add(id);
        return id;
    }

    @AfterEach
    void temizle() {
        if (postingId != null) {
            // accepted_role_id'yi once bosalt: applications -> application_roles yabanci anahtari var
            jdbc.update("""
                    update applications set status = 'PENDING', accepted_role_id = null
                     where posting_id = ?
                    """, postingId);
            jdbc.update("""
                    delete from application_roles
                     where application_id in (select id from applications where posting_id = ?)
                    """, postingId);
            jdbc.update("delete from applications where posting_id = ?", postingId);
            jdbc.update("delete from posting_roles where posting_id = ?", postingId);
            jdbc.update("delete from postings where id = ?", postingId);
        }
        for (UUID kullaniciId : kullaniciIdleri) {
            jdbc.update("delete from users where id = ?", kullaniciId); // profil cascade ile gider
        }
        basvuruIdleri.clear();
        kullaniciIdleri.clear();
        postingId = null;
    }
}