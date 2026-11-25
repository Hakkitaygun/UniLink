package com.hakkitaygun.unilink;

import com.hakkitaygun.unilink.support.TestcontainersConfig;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;

import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@Import(TestcontainersConfig.class)
@ActiveProfiles("test")
class SchemaMigrationTest {

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void flyway_tum_migrationlari_basariyla_uygular() {
        Integer basarisiz = jdbc.queryForObject(
                "select count(*) from flyway_schema_history where success = false", Integer.class);
        assertThat(basarisiz).isZero();

        Integer uygulanan = jdbc.queryForObject(
                "select count(*) from flyway_schema_history where success = true", Integer.class);
        assertThat(uygulanan).isGreaterThanOrEqualTo(1);
    }

    @Test
    void cekirdek_tablolar_olusur() {
        List<String> tablolar = jdbc.queryForList(
                "select table_name from information_schema.tables where table_schema = 'public'",
                String.class);

        assertThat(tablolar).contains(
                "users", "profiles", "technologies", "postings", "posting_roles",
                "applications", "application_roles", "saved_postings",
                "refresh_tokens", "verification_tokens");
    }
}