package com.hakkitaygun.unilink.security.ml;

import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.annotation.PostConstruct;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

import java.time.Duration;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;

@Component
public class MlScoringClient {

    private static final Logger log = LoggerFactory.getLogger(MlScoringClient.class);

    private final boolean enabled;
    private final String baseUrl;
    private final RestClient client;
    private final AtomicLong lastWarn = new AtomicLong();
    /** Servis en son yanıt verdi mi? Yalnızca log için; skorlama kararı bundan etkilenmez. */
    private final AtomicBoolean up = new AtomicBoolean(false);

    public MlScoringClient(
            RestClient.Builder builder,
            @Value("${app.security.ml.enabled:false}") boolean enabled,
            @Value("${app.security.ml.base-url:http://127.0.0.1:8000}") String baseUrl,
            @Value("${app.security.ml.timeout-ms:800}") long timeoutMs) {
        this.enabled = enabled;
        this.baseUrl = baseUrl;
        SimpleClientHttpRequestFactory rf = new SimpleClientHttpRequestFactory();
        rf.setConnectTimeout(Duration.ofMillis(timeoutMs));
        rf.setReadTimeout(Duration.ofMillis(timeoutMs));
        this.client = builder.clone()
                .baseUrl(baseUrl)
                .requestFactory(rf)
                .defaultHeader(HttpHeaders.ACCEPT, MediaType.APPLICATION_JSON_VALUE)
                .build();
    }

    public boolean isEnabled() {
        return enabled;
    }

    /** Açılışta bir kez: servis ayakta mı, log'a tek satır yaz. Skorlamayı etkilemez. */
    @PostConstruct
    void logStartupHealth() {
        if (!enabled) {
            log.info("ML skorlama kapalı (app.security.ml.enabled=false) — yalnızca kural skoru çalışacak.");
            return;
        }
        try {
            Map<?, ?> body = client.get().uri("/health").retrieve().body(Map.class);
            if (body == null) {
                throw new IllegalStateException("boş yanıt");
            }
            up.set(true);
            log.info("ML servisi ayakta — {} (model: {}, eşik: {})",
                    baseUrl, body.get("model"), body.get("threshold"));
            if (body.get("axes") instanceof Map<?, ?> axes) {
                axes.forEach((axis, info) -> log.info("  ML ekseni {}: {}", axis,
                        info instanceof Map<?, ?> m ? m.get("status") + ", eşik " + m.get("threshold") : info));
            }
        } catch (Exception e) {
            up.set(false);
            log.warn("ML servisi KAPALI — {} erişilemiyor, yalnızca kural skoru çalışacak: {}",
                    baseUrl, e.toString());
        }
    }

    /** ml_score [0,1]; IP ekseni (geriye dönük uyumluluk için varsayılan). */
    public double score(MlFeatures f) {
        return score(f, "ip");
    }

    /**
     * ml_score [0,1]; servis kapalı veya erişilemezse 0.0 (yalnızca kural skoru = fallback).
     *
     * @param axis {@code "ip"} veya {@code "user"} — servis o eksene ait modeli ve eşiği kullanır.
     */
    public double score(MlFeatures f, String axis) {
        if (!enabled) return 0.0;
        try {
            Map<String, Object> body = Map.ofEntries(
                    Map.entry("req_count", f.reqCount()),
                    Map.entry("distinct_paths", f.distinctPaths()),
                    Map.entry("err_4xx_ratio", f.err4xxRatio()),
                    Map.entry("c401", f.c401()),
                    Map.entry("c403", f.c403()),
                    Map.entry("c404", f.c404()),
                    Map.entry("login_fail_count", f.loginFailCount()),
                    Map.entry("distinct_login_ids", f.distinctLoginIds()),
                    Map.entry("write_ratio", f.writeRatio()),
                    Map.entry("admin_path_hits", f.adminPathHits()));
            MlResponse r = client.post().uri("/score?axis={axis}", axis)
                    .contentType(MediaType.APPLICATION_JSON)
                    .body(body).retrieve().body(MlResponse.class);
            double value = r == null ? 0.0 : Math.max(0.0, Math.min(1.0, r.mlScore()));
            markUp();
            return value;
        } catch (Exception e) {
            markDown(e);
            return 0.0;   // servis yoksa sistem kural skoruyla çalışmaya devam eder
        }
    }

    private void markUp() {
        if (up.compareAndSet(false, true)) {
            log.info("ML servisi yanıt veriyor, hibrit skorlama devrede.");
        }
    }

    private void markDown(Exception e) {
        if (up.compareAndSet(true, false)) {
            log.warn("ML servisi düştü, yalnızca kural skoru kullanılacak: {}", e.toString());
        } else {
            warnThrottled(e);
        }
    }

    private void warnThrottled(Exception e) {
        long now = System.currentTimeMillis(), prev = lastWarn.get();
        if (now - prev > 30_000 && lastWarn.compareAndSet(prev, now)) {
            log.warn("ML servisi erişilemedi, yalnızca kural skoru kullanılacak: {}", e.toString());
        }
    }

    private record MlResponse(@JsonProperty("ml_score") double mlScore,
                              @JsonProperty("is_anomaly") boolean isAnomaly) {}
}