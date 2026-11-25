package com.hakkitaygun.unilink.security.risk;

import org.junit.jupiter.api.Test;

import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.within;

class RiskScoreStoreTest {

    /** Sabit bir "simdi" ani: testler gercek saate bagli olmasin. */
    private static final long T = 1_700_000_000_000L;
    private static final long SANIYE = 1_000L;
    private static final long DAKIKA = 60 * SANIYE;

    /** Uretimdeki varsayilanlarla: yari omur 10 dk, tutma 60 sn, engel 15 dk. */
    private RiskScoreStore store() {
        return new RiskScoreStore(10, 60, 15);
    }

    @Test
    void bilinmeyen_istemcinin_skoru_ve_engeli_sifirdir() {
        RiskScoreStore store = store();

        assertThat(store.get("ip:1.2.3.4", T)).isZero();
        assertThat(store.blockedUntil("ip:1.2.3.4", T)).isZero();
        assertThat(store.secondsUntilBelow("ip:1.2.3.4", 30, T)).isZero();
    }

    @Test
    void puanlar_birikir_ve_100u_asmaz() {
        RiskScoreStore store = store();

        assertThat(store.add("ip:1", 50, T)).isCloseTo(50, within(0.0001));
        assertThat(store.add("ip:1", 60, T)).isCloseTo(100, within(0.0001));
    }

    @Test
    void tutma_suresi_icinde_skor_azalmaz() {
        RiskScoreStore store = store();
        store.add("ip:1", 40, T);

        assertThat(store.get("ip:1", T + 59 * SANIYE)).isCloseTo(40, within(0.0001));
    }

    @Test
    void tutma_suresi_sonrasi_yari_omurle_azalir() {
        RiskScoreStore store = store();
        store.add("ip:1", 40, T);

        // 60 sn tutma + 10 dk = bir yari omur -> yarisi
        assertThat(store.get("ip:1", T + 60 * SANIYE + 10 * DAKIKA)).isCloseTo(20, within(0.0001));
        // iki yari omur -> ceyregi
        assertThat(store.get("ip:1", T + 60 * SANIYE + 20 * DAKIKA)).isCloseTo(10, within(0.0001));
    }

    @Test
    void skor_80e_ulasinca_15_dakikalik_engel_konur() {
        RiskScoreStore store = store();
        store.add("ip:1", 80, T);

        assertThat(store.blockedUntil("ip:1", T)).isEqualTo(T + 15 * DAKIKA);
        assertThat(store.blockedUntil("ip:1", T + 15 * DAKIKA - 1)).isEqualTo(T + 15 * DAKIKA);
        assertThat(store.blockedUntil("ip:1", T + 15 * DAKIKA)).isZero();
    }

    @Test
    void esigin_bir_altinda_engel_konmaz() {
        RiskScoreStore store = store();
        store.add("ip:1", 79, T);

        assertThat(store.blockedUntil("ip:1", T)).isZero();
    }

    @Test
    void engel_skor_esigin_altina_dustukten_sonra_da_surer() {
        RiskScoreStore store = store();
        store.add("ip:1", 80, T);

        long sonra = T + 60 * SANIYE + 10 * DAKIKA; // skor 40'a duser
        assertThat(store.get("ip:1", sonra)).isCloseTo(40, within(0.0001));
        assertThat(store.blockedUntil("ip:1", sonra)).isEqualTo(T + 15 * DAKIKA);
    }

    @Test
    void engel_suresi_devam_eden_saldiriyla_uzamaz() {
        RiskScoreStore store = store();
        store.add("ip:1", 80, T);
        store.add("ip:1", 10, T + 1 * DAKIKA);

        assertThat(store.blockedUntil("ip:1", T + 1 * DAKIKA)).isEqualTo(T + 15 * DAKIKA);
    }

    @Test
    void retry_after_suresi_tutma_ve_azalmayi_birlikte_hesaplar() {
        RiskScoreStore store = store();
        store.add("ip:1", 60, T);

        // 60 sn tutma + 60'tan 30'a inmek icin 1 yari omur (10 dk) + 1 sn pay
        assertThat(store.secondsUntilBelow("ip:1", 30, T)).isEqualTo(661);
    }

    @Test
    void snapshot_sadece_anlamli_istemcileri_doner_ve_yuksekten_siralar() {
        RiskScoreStore store = store();
        store.add("ip:yuksek", 90, T);
        store.add("ip:dusuk", 5, T);
        store.add("ip:onemsiz", 0.5, T);

        List<RiskScoreStore.RiskSnapshot> anlik = store.snapshot(T);

        assertThat(anlik).hasSize(2); // 0.5 puanli istemci listelenmez
        assertThat(anlik.get(0).identity()).isEqualTo("ip:yuksek");
        assertThat(anlik.get(0).band()).isEqualTo("CRITICAL");
        assertThat(anlik.get(0).blockedUntilMs()).isEqualTo(T + 15 * DAKIKA);
        assertThat(anlik.get(1).identity()).isEqualTo("ip:dusuk");
        assertThat(anlik.get(1).band()).isEqualTo("LOW");
        assertThat(anlik.get(1).blockedUntilMs()).isZero();
    }
}