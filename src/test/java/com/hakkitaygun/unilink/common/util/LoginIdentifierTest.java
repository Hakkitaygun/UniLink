package com.hakkitaygun.unilink.common.util;

import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class LoginIdentifierTest {

    @Test
    void ayni_eposta_ayni_ozeti_uretir() {
        assertThat(LoginIdentifier.hash("ornek@test.edu.tr"))
                .isEqualTo(LoginIdentifier.hash("ornek@test.edu.tr"));
    }

    @Test
    void buyuk_kucuk_harf_ve_bosluk_ayni_kimlik_sayilir() {
        String temel = LoginIdentifier.hash("ornek@test.edu.tr");

        assertThat(LoginIdentifier.hash("  Ornek@Test.edu.tr  ")).isEqualTo(temel);
    }

    @Test
    void farkli_epostalar_farkli_ozet_uretir() {
        assertThat(LoginIdentifier.hash("a@test.edu.tr"))
                .isNotEqualTo(LoginIdentifier.hash("b@test.edu.tr"));
    }

    @Test
    void ozet_64_karakter_hex_olur() {
        assertThat(LoginIdentifier.hash("ornek@test.edu.tr"))
                .hasSize(64)
                .matches("[0-9a-f]{64}");
    }

    @Test
    void bos_girdi_null_doner() {
        assertThat(LoginIdentifier.hash(null)).isNull();
        assertThat(LoginIdentifier.hash("   ")).isNull();
    }
}