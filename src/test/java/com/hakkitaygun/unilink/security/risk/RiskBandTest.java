package com.hakkitaygun.unilink.security.risk;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.assertj.core.api.Assertions.assertThat;

class RiskBandTest {

    @ParameterizedTest(name = "skor {0} -> {1}")
    @CsvSource({
            "0, LOW",
            "29.99, LOW",
            "30, MEDIUM",
            "59.99, MEDIUM",
            "60, HIGH",
            "79.99, HIGH",
            "80, CRITICAL",
            "100, CRITICAL"
    })
    void sinir_degerleri_dogru_banda_duser(double skor, RiskBand beklenen) {
        assertThat(RiskBand.of(skor)).isEqualTo(beklenen);
    }
}